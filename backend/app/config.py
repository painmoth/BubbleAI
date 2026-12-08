from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _path_from_env(name: str, default: str) -> Path:
    value = Path(os.getenv(name, default)).expanduser()
    return value if value.is_absolute() else PROJECT_ROOT / value


@dataclass(frozen=True)
class Settings:
    database_path: Path
    embedding_index_path: Path
    corpus_csv_path: Path
    system_prompt_path: Path
    llm_api_key: str
    llm_base_url: str
    chat_model: str
    embedding_model: str
    cors_origins: tuple[str, ...]
    debug: bool

    @classmethod
    def from_env(cls) -> "Settings":
        origins = tuple(
            origin.strip()
            for origin in os.getenv("BUBBLEAI_CORS_ORIGINS", "http://localhost:3000").split(",")
            if origin.strip()
        )
        return cls(
            database_path=_path_from_env("BUBBLEAI_DATABASE_PATH", "runtime/bubbleai.db"),
            embedding_index_path=_path_from_env(
                "BUBBLEAI_EMBEDDING_INDEX_PATH", "runtime/corpus_embeddings.npz"
            ),
            corpus_csv_path=_path_from_env(
                "BUBBLEAI_CORPUS_CSV_PATH", "data/round2/qa_pairs_clean_labeled.csv"
            ),
            system_prompt_path=_path_from_env(
                "BUBBLEAI_SYSTEM_PROMPT_PATH", "prompts/mingzhao_system_v0.4.md"
            ),
            llm_api_key=os.getenv("BUBBLEAI_LLM_API_KEY", "").strip()
            or os.getenv("OPENAI_API_KEY", "").strip(),
            llm_base_url=os.getenv(
                "BUBBLEAI_LLM_BASE_URL", os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
            ).strip(),
            chat_model=os.getenv("BUBBLEAI_CHAT_MODEL", "").strip(),
            embedding_model=os.getenv("BUBBLEAI_EMBEDDING_MODEL", "").strip(),
            cors_origins=origins,
            debug=os.getenv("BUBBLEAI_DEBUG", "false").lower() in {"1", "true", "yes"},
        )

