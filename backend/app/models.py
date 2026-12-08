from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


ResponseMode = Literal["brief", "deep", "practice"]
KnowledgeMode = Literal["life", "buddhist"]


class CreateSessionResponse(BaseModel):
    session_id: str


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=60)


class SessionSummary(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    session_id: str | None = None
    response_mode: ResponseMode = "deep"
    knowledge_mode: KnowledgeMode = "life"


class InsightCard(BaseModel):
    difficulty: str = ""
    attachment: str = ""
    controllable: str = ""
    next_step: str = ""
    reminder: str = ""


class ChatResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    card: InsightCard | None = None
    needs_clarification: bool = False
    clarifying_question: str | None = None
    safety_level: str = "normal"
    retrieved_ids: list[str] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    message_id: str
    label: Literal[
        "helpful",
        "missed_me",
        "too_vague",
        "too_preachy",
        "not_specific",
        "too_buddhist",
        "not_buddhist_enough",
        "safety_concern",
    ]
    note: str = Field(default="", max_length=2000)


class RetrievalPreviewRequest(BaseModel):
    query: str = Field(min_length=1, max_length=8000)
    knowledge_mode: KnowledgeMode = "life"
    limit: int = Field(default=3, ge=1, le=8)


class RetrievalPreviewResponse(BaseModel):
    safety: dict[str, Any]
    items: list[dict[str, Any]]

