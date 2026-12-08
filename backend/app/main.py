from __future__ import annotations

import json
from functools import lru_cache
from typing import Iterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.config import Settings
from app.db import Database
from app.models import (
    ChatRequest,
    ChatResponse,
    CreateSessionResponse,
    FeedbackRequest,
    RenameSessionRequest,
    RetrievalPreviewRequest,
    RetrievalPreviewResponse,
    SessionSummary,
)
from app.services.chat import ChatService
from app.services.corpus import CorpusRepository
from app.services.embeddings import EmbeddingIndex, OpenAIEmbeddingProvider
from app.services.llm import ChatModel, LLMNotConfigured
from app.services.retriever import LightweightRetriever
from app.services.safety import SafetyRouter
from app.services.profiling import PROFILE_VERSION


class Container:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.database = Database(settings.database_path)
        self.corpus = CorpusRepository(self.database)
        if (
            self.corpus.count() == 0
            or self.corpus.profiled_count() != self.corpus.count()
        ) and settings.corpus_csv_path.exists():
            self.corpus.replace_from_csv(settings.corpus_csv_path)

        embedding_index = EmbeddingIndex.load(settings.embedding_index_path)
        if embedding_index and embedding_index.profile_version != PROFILE_VERSION:
            embedding_index = None
        embedding_provider = None
        if embedding_index and settings.llm_api_key and settings.embedding_model:
            embedding_provider = OpenAIEmbeddingProvider(
                settings.llm_api_key, settings.llm_base_url, settings.embedding_model
            )
        self.retriever = LightweightRetriever(
            self.corpus,
            embedding_index=embedding_index,
            embedding_provider=embedding_provider,
        )
        self.safety = SafetyRouter()
        self.chat_model = ChatModel(
            settings.llm_api_key, settings.llm_base_url, settings.chat_model
        )
        self.chat = ChatService(
            self.database,
            self.retriever,
            self.safety,
            self.chat_model,
            settings.system_prompt_path,
        )


@lru_cache(maxsize=1)
def container() -> Container:
    return Container(Settings.from_env())


app = FastAPI(title="照见 API", version="0.1.0")
settings = Settings.from_env()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/health")
def health() -> dict[str, object]:
    services = container()
    return {
        "status": "ok",
        "corpus_items": services.corpus.count(),
        "llm_configured": services.chat_model.configured,
        "embedding_index": bool(services.retriever.embedding_index),
        "embedding_profile_version": (
            services.retriever.embedding_index.profile_version
            if services.retriever.embedding_index
            else None
        ),
    }


@app.post("/api/sessions", response_model=CreateSessionResponse)
def create_session() -> CreateSessionResponse:
    return CreateSessionResponse(session_id=container().database.create_session())


@app.get("/api/sessions", response_model=list[SessionSummary])
def list_sessions() -> list[SessionSummary]:
    return [SessionSummary(**item) for item in container().database.list_sessions()]


@app.get("/api/sessions/{session_id}/messages")
def session_messages(session_id: str) -> list[dict[str, object]]:
    if not container().database.session_exists(session_id):
        raise HTTPException(status_code=404, detail="会话不存在")
    return container().database.messages(session_id)


@app.patch("/api/sessions/{session_id}")
def rename_session(session_id: str, request: RenameSessionRequest) -> dict[str, bool]:
    return {"success": container().database.rename_session(session_id, request.title)}


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str) -> dict[str, bool]:
    return {"success": container().database.delete_session(session_id)}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    try:
        return container().chat.respond(request)
    except LLMNotConfigured as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


def _sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/api/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    def generate() -> Iterator[str]:
        stages: list[str] = []

        def collect(stage: str) -> None:
            stages.append(stage)

        try:
            result = container().chat.respond(request, stage_callback=collect)
            for stage in stages:
                yield _sse("stage", {"message": stage})
            yield _sse("result", result.model_dump())
        except LLMNotConfigured as error:
            yield _sse("error", {"message": str(error), "status": 503})
        except Exception:
            # Do not leak private prompts or upstream payloads to the browser.
            yield _sse("error", {"message": "生成回答时出现错误，请稍后重试", "status": 500})

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.post("/api/retrieval/preview", response_model=RetrievalPreviewResponse)
def retrieval_preview(request: RetrievalPreviewRequest) -> RetrievalPreviewResponse:
    services = container()
    assessment = services.safety.assess(request.query)
    items = []
    if assessment.allow_corpus:
        items = [
            item.as_dict(include_answer=settings.debug)
            for item in services.retriever.search(
                request.query,
                topics=assessment.topics,
                knowledge_mode=request.knowledge_mode,
                limit=request.limit,
            )
        ]
    return RetrievalPreviewResponse(safety=assessment.as_dict(), items=items)


@app.post("/api/feedback")
def submit_feedback(request: FeedbackRequest) -> dict[str, object]:
    feedback_id = container().database.add_feedback(
        request.message_id, request.label, request.note
    )
    return {"success": True, "feedback_id": feedback_id}

