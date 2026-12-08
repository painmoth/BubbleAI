from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np


BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.services.corpus import CorpusRepository  # noqa: E402
from app.services.embeddings import EmbeddingIndex, OpenAIEmbeddingProvider  # noqa: E402
from app.services.profiling import PROFILE_VERSION  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="为已审核语料建立轻量 embedding 索引")
    parser.add_argument("--batch-size", type=int, default=96)
    args = parser.parse_args()

    settings = Settings.from_env()
    if not settings.llm_api_key or not settings.embedding_model:
        raise SystemExit(
            "请先设置 BUBBLEAI_LLM_API_KEY 和 BUBBLEAI_EMBEDDING_MODEL。"
        )

    database = Database(settings.database_path)
    repository = CorpusRepository(database)
    result = repository.replace_from_csv(settings.corpus_csv_path)
    print(f"已刷新 {result['accepted']} 条语料的困局签名")

    items = repository.all_items()
    provider = OpenAIEmbeddingProvider(
        settings.llm_api_key, settings.llm_base_url, settings.embedding_model
    )
    batches: list[np.ndarray] = []
    for start in range(0, len(items), args.batch_size):
        batch = items[start : start + args.batch_size]
        texts = [item.retrieval_text for item in batch]
        batches.append(provider.embed(texts))
        print(f"已处理 {min(start + len(batch), len(items))}/{len(items)}")

    vectors = np.vstack(batches)
    source_hash = hashlib.sha256(settings.corpus_csv_path.read_bytes()).hexdigest()
    index = EmbeddingIndex(
        ids=tuple(item.id for item in items),
        vectors=vectors,
        model=settings.embedding_model,
        source_hash=source_hash,
        profile_version=PROFILE_VERSION,
    )
    index.save(settings.embedding_index_path)
    print(f"索引已保存到 {settings.embedding_index_path}")


if __name__ == "__main__":
    main()
