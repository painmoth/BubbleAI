from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from app.db import Database
from app.services.profiling import profile_corpus_item


@dataclass(frozen=True)
class CorpusItem:
    id: str
    source_line: int
    question: str
    reference_answer: str
    primary_topic: str
    topics: tuple[str, ...]
    reasoning_moves: tuple[str, ...]
    surface_situation: str
    psychological_dilemma: str
    reasoning_pivot: str
    core_insight: str
    retrieval_text: str
    tier: str
    religious_only: bool


class CorpusRepository:
    def __init__(self, database: Database):
        self.database = database

    def count(self) -> int:
        with self.database.connect() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM corpus_items").fetchone()[0])

    def profiled_count(self) -> int:
        with self.database.connect() as connection:
            return int(
                connection.execute(
                    "SELECT COUNT(*) FROM corpus_items WHERE retrieval_text != ''"
                ).fetchone()[0]
            )

    def replace_from_csv(self, source: Path) -> dict[str, int | str]:
        source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        accepted: list[tuple[object, ...]] = []
        skipped = 0
        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                tier = row.get("corpus_tier_auto", "")
                risk = row.get("risk_tags_auto", "").strip()
                unsafe = row.get("unsafe_attribution_auto", "") == "是"
                modern_answer = row.get("modern_answer_human", "").strip()

                # C never enters this database. B requires a human modern answer.
                if risk or unsafe or tier == "C":
                    skipped += 1
                    continue
                if tier == "B" and not modern_answer:
                    skipped += 1
                    continue
                if tier not in {"A", "B", "D"}:
                    skipped += 1
                    continue

                reference_answer = modern_answer if tier == "B" else row.get("answer", "").strip()
                if not reference_answer:
                    skipped += 1
                    continue
                reasoning_moves = tuple(
                    filter(None, row.get("reasoning_moves_auto", "").split("|"))
                )
                profile = profile_corpus_item(
                    question=row["question"].strip(),
                    answer=reference_answer,
                    primary_topic=row.get("primary_topic", "其他"),
                    reasoning_moves=reasoning_moves,
                )
                accepted.append(
                    (
                        row["id"],
                        int(row["source_line"]),
                        row["question"].strip(),
                        reference_answer,
                        row.get("primary_topic", "其他"),
                        row.get("topics_auto", ""),
                        "|".join(reasoning_moves),
                        profile.surface_situation,
                        profile.dilemma_text,
                        profile.pivot_text,
                        profile.core_insight,
                        profile.embedding_text(row["question"].strip()),
                        tier,
                        1 if tier == "D" else 0,
                        source_hash,
                    )
                )

        with self.database._write_lock, self.database.connect() as connection:
            connection.execute("DELETE FROM corpus_items")
            connection.executemany(
                """
                INSERT INTO corpus_items(
                    id, source_line, question, reference_answer, primary_topic,
                    topics, reasoning_moves, surface_situation, psychological_dilemma,
                    reasoning_pivot, core_insight, retrieval_text, tier, religious_only, source_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                accepted,
            )
            connection.commit()
        return {"accepted": len(accepted), "skipped": skipped, "source_hash": source_hash}

    def all_items(self) -> list[CorpusItem]:
        with self.database.connect() as connection:
            rows = connection.execute("SELECT * FROM corpus_items ORDER BY source_line").fetchall()
        return [self._from_row(row) for row in rows]

    def items_by_ids(self, ids: Iterable[str]) -> list[CorpusItem]:
        ids = list(ids)
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        with self.database.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM corpus_items WHERE id IN ({placeholders})", ids
            ).fetchall()
        mapping = {row["id"]: self._from_row(row) for row in rows}
        return [mapping[item_id] for item_id in ids if item_id in mapping]

    @staticmethod
    def _from_row(row) -> CorpusItem:
        return CorpusItem(
            id=row["id"],
            source_line=int(row["source_line"]),
            question=row["question"],
            reference_answer=row["reference_answer"],
            primary_topic=row["primary_topic"],
            topics=tuple(filter(None, row["topics"].split("|"))),
            reasoning_moves=tuple(filter(None, row["reasoning_moves"].split("|"))),
            surface_situation=row["surface_situation"],
            psychological_dilemma=row["psychological_dilemma"],
            reasoning_pivot=row["reasoning_pivot"],
            core_insight=row["core_insight"],
            retrieval_text=row["retrieval_text"],
            tier=row["tier"],
            religious_only=bool(row["religious_only"]),
        )

