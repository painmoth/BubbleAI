from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass

import numpy as np

from app.services.corpus import CorpusItem, CorpusRepository
from app.services.embeddings import EmbeddingIndex, OpenAIEmbeddingProvider
from app.services.profiling import profile_corpus_item, profile_query


VOCATIVE_PATTERN = re.compile(r"师父|法师|大师|弟子|顶礼|请开示|恳请|您好")
NON_TEXT_PATTERN = re.compile(r"[^0-9A-Za-z\u4e00-\u9fff]+")


def normalize(text: str) -> str:
    return NON_TEXT_PATTERN.sub("", VOCATIVE_PATTERN.sub("", text)).lower()


def char_ngrams(text: str, sizes: tuple[int, ...] = (2, 3)) -> Counter[str]:
    text = normalize(text)
    grams: Counter[str] = Counter()
    for size in sizes:
        grams.update(text[index : index + size] for index in range(max(0, len(text) - size + 1)))
    return grams


def counter_cosine(left: Counter[str], right: Counter[str]) -> float:
    if not left or not right:
        return 0.0
    common = left.keys() & right.keys()
    numerator = sum(left[key] * right[key] for key in common)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    return numerator / (left_norm * right_norm) if left_norm and right_norm else 0.0


@dataclass(frozen=True)
class RetrievalResult:
    id: str
    question: str
    reference_answer: str
    primary_topic: str
    reasoning_moves: tuple[str, ...]
    psychological_dilemma: str
    reasoning_pivot: str
    tier: str
    score: float
    semantic_score: float
    lexical_score: float
    topic_score: float
    mechanism_score: float
    surface_score: float

    def as_dict(self, include_answer: bool = True) -> dict[str, object]:
        result = asdict(self)
        result["reasoning_moves"] = list(self.reasoning_moves)
        if not include_answer:
            result.pop("reference_answer", None)
        return result


class LightweightRetriever:
    def __init__(
        self,
        repository: CorpusRepository,
        embedding_index: EmbeddingIndex | None = None,
        embedding_provider: OpenAIEmbeddingProvider | None = None,
    ):
        self.repository = repository
        self.items = repository.all_items()
        self.item_by_id = {item.id: item for item in self.items}
        self.lexical = {item.id: char_ngrams(item.question) for item in self.items}
        self.profiles = {
            item.id: profile_corpus_item(
                question=item.question,
                answer=item.reference_answer,
                primary_topic=item.primary_topic,
                reasoning_moves=item.reasoning_moves,
            )
            for item in self.items
        }
        self.embedding_index = embedding_index
        self.embedding_provider = embedding_provider
        self.embedding_row = (
            {item_id: index for index, item_id in enumerate(embedding_index.ids)}
            if embedding_index
            else {}
        )

    def search(
        self,
        query: str,
        *,
        topics: tuple[str, ...] = (),
        knowledge_mode: str = "life",
        limit: int = 3,
        profile_text: str | None = None,
    ) -> list[RetrievalResult]:
        allowed = [
            item
            for item in self.items
            if (knowledge_mode == "buddhist" or not item.religious_only)
        ]
        query_grams = char_ngrams(query)
        # Conversation history enriches semantic recall, while the current turn
        # determines the primary dilemma so older topics do not dominate scoring.
        query_profile = profile_query(profile_text or query, topics)
        query_vector: np.ndarray | None = None
        if self.embedding_index and self.embedding_provider:
            query_vector = self.embedding_provider.embed(
                [query_profile.embedding_text(query)]
            )[0]
            query_vector = query_vector / max(float(np.linalg.norm(query_vector)), 1e-12)

        ranked: list[tuple[float, RetrievalResult, Counter[str]]] = []
        topic_set = set(topics)
        query_dilemmas = set(query_profile.dilemmas)
        query_situations = set(query_profile.situations)
        for item in allowed:
            lexical_score = counter_cosine(query_grams, self.lexical[item.id])
            topic_score = 1.0 if item.primary_topic in topic_set or topic_set.intersection(item.topics) else 0.0
            item_dilemmas = set(self.profiles[item.id].dilemmas)
            mechanism_score = (
                len(query_dilemmas & item_dilemmas) / len(query_dilemmas)
                if query_dilemmas
                else 0.0
            )
            item_situations = set(self.profiles[item.id].situations)
            surface_score = (
                len(query_situations & item_situations) / len(query_situations)
                if query_situations
                else 0.0
            )
            semantic_score = 0.0
            if query_vector is not None and item.id in self.embedding_row:
                semantic_score = max(
                    0.0,
                    float(self.embedding_index.vectors[self.embedding_row[item.id]] @ query_vector),
                )
                score = (
                    0.68 * semantic_score
                    + 0.05 * lexical_score
                    + 0.12 * mechanism_score
                    + 0.10 * surface_score
                    + 0.05 * topic_score
                )
            else:
                score = (
                    0.45 * lexical_score
                    + 0.25 * mechanism_score
                    + 0.20 * surface_score
                    + 0.10 * topic_score
                )
            ranked.append(
                (
                    score,
                    RetrievalResult(
                        id=item.id,
                        question=item.question,
                        reference_answer=item.reference_answer,
                        primary_topic=item.primary_topic,
                        reasoning_moves=item.reasoning_moves,
                        psychological_dilemma=item.psychological_dilemma,
                        reasoning_pivot=item.reasoning_pivot,
                        tier=item.tier,
                        score=round(score, 6),
                        semantic_score=round(semantic_score, 6),
                        lexical_score=round(lexical_score, 6),
                        topic_score=round(topic_score, 6),
                        mechanism_score=round(mechanism_score, 6),
                        surface_score=round(surface_score, 6),
                    ),
                    self.lexical[item.id],
                )
            )

        selected: list[tuple[RetrievalResult, Counter[str], str]] = []
        for _, result, grams in sorted(ranked, key=lambda value: value[0], reverse=True)[:30]:
            if result.score <= 0:
                continue
            normalized_question = normalize(result.question)
            if any(
                counter_cosine(grams, existing_grams) >= 0.82
                or (
                    min(len(normalized_question), len(existing_question)) >= 6
                    and (
                        normalized_question in existing_question
                        or existing_question in normalized_question
                    )
                )
                for _, existing_grams, existing_question in selected
            ):
                continue
            selected.append((result, grams, normalized_question))
            if len(selected) >= limit:
                break
        return [result for result, _, _ in selected]

