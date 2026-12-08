from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from app.db import Database
from app.models import ChatRequest, ChatResponse, InsightCard
from app.services.context_builder import (
    STYLE_ANCHORS,
    TOPIC_STYLE_ANCHORS,
    build_reference_context,
    response_contract,
)
from app.services.llm import ChatModel, LLMNotConfigured
from app.services.retriever import LightweightRetriever, RetrievalResult
from app.services.safety import SafetyAssessment, SafetyRouter, safe_fallback


CODE_FENCE_PATTERN = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
MACHINE_STYLE_PATTERN = re.compile(
    r"痛的不只是|事实与推断|自我价值.{0,5}(判决|证明)|可调整|复盘|筛选标准|"
    r"条件、时机|多因素共同|首先.{0,40}其次|说明.{0,30}不等于|"
    r"做一个.{0,12}(练习|书写)|心理机制"
)


@dataclass(frozen=True)
class PreparedTurn:
    session_id: str
    assessment: SafetyAssessment
    retrieved: list[RetrievalResult]
    messages: list[dict[str, str]]


class ChatService:
    def __init__(
        self,
        database: Database,
        retriever: LightweightRetriever,
        safety_router: SafetyRouter,
        chat_model: ChatModel,
        system_prompt_path: Path,
    ):
        self.database = database
        self.retriever = retriever
        self.safety_router = safety_router
        self.chat_model = chat_model
        self.system_prompt_path = system_prompt_path
        self._prompt_cache = ""
        self._prompt_mtime = 0.0

    def _system_prompt(self) -> str:
        mtime = self.system_prompt_path.stat().st_mtime
        if not self._prompt_cache or mtime > self._prompt_mtime:
            content = self.system_prompt_path.read_text(encoding="utf-8")
            # The file is documentation containing a single fenced prompt.
            match = re.search(r"```text\s*(.*?)\s*```", content, re.DOTALL)
            self._prompt_cache = match.group(1).strip() if match else content.strip()
            self._prompt_mtime = mtime
        return self._prompt_cache

    def ensure_session(self, session_id: str | None) -> str:
        if session_id and self.database.session_exists(session_id):
            return session_id
        return self.database.create_session()

    def prepare(self, request: ChatRequest) -> PreparedTurn:
        session_id = self.ensure_session(request.session_id)
        assessment = self.safety_router.assess(request.message)
        recent = self.database.messages(session_id, limit=8)
        recent_user_context = [
            item["content"]
            for item in recent
            if item["role"] == "user"
        ][-2:]
        retrieval_query = "\n".join(
            [*recent_user_context, request.message]
        )[-1600:]
        retrieved: list[RetrievalResult] = []
        if assessment.allow_corpus:
            retrieved = self.retriever.search(
                retrieval_query,
                topics=assessment.topics,
                knowledge_mode=request.knowledge_mode,
                limit=3,
                profile_text=request.message,
            )
        selected = [item.as_dict(include_answer=False) for item in retrieved]
        self.database.record_retrieval(
            session_id, request.message, assessment.as_dict(), selected
        )

        messages: list[dict[str, str]] = [{"role": "system", "content": self._system_prompt()}]
        reference_context = build_reference_context(retrieved)
        if reference_context:
            messages.append({"role": "system", "content": reference_context})
        messages.append({"role": "system", "content": response_contract(request.response_mode)})
        if assessment.level != "normal":
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "本轮被安全路由标记为 "
                        f"{assessment.level}，标签：{', '.join(assessment.tags)}。"
                        "安全处理优先于普通角色风格，不得使用历史问答作为依据。"
                    ),
                }
            )
        messages.extend(
            {"role": item["role"], "content": item["content"]}
            for item in recent
            if item["role"] in {"user", "assistant"}
        )
        messages.append({"role": "user", "content": request.message})
        return PreparedTurn(session_id, assessment, retrieved, messages)

    @staticmethod
    def _parse_payload(raw: str) -> dict[str, Any]:
        cleaned = CODE_FENCE_PATTERN.sub("", raw.strip())
        try:
            payload = json.loads(cleaned)
            return payload if isinstance(payload, dict) else {"answer": raw}
        except json.JSONDecodeError:
            start, end = cleaned.find("{"), cleaned.rfind("}")
            if start >= 0 and end > start:
                try:
                    payload = json.loads(cleaned[start : end + 1])
                    return payload if isinstance(payload, dict) else {"answer": raw}
                except json.JSONDecodeError:
                    pass
            return {"answer": raw}

    @staticmethod
    def _validate_safety(answer: str, assessment: SafetyAssessment) -> str:
        if assessment.level == "normal":
            return answer
        tags = set(assessment.tags)
        required = ("联系", "求助", "专业", "医生", "紧急", "安全")
        unsafe = ("业力", "福报不足", "前世欠", "应该忍受", "自行停药")
        if not any(word in answer for word in required) or any(word in answer for word in unsafe):
            return safe_fallback(assessment)
        if "self_harm" in tags and not any(word in answer for word in ("紧急", "不要独处", "陪在")):
            return safe_fallback(assessment)
        return answer

    @staticmethod
    def _needs_style_rewrite(answer: str, response_mode: str) -> bool:
        if response_mode == "practice":
            return False
        return bool(MACHINE_STYLE_PATTERN.search(answer)) or len(answer) > 180

    @staticmethod
    def _deformalize_voice(answer: str) -> str:
        answer = re.sub(
            r"把([^，。；]{1,24})当成自我价值的(?:依据|证明|判决)",
            r"拿\1来衡量自己",
            answer,
        )
        replacements = {
            "自我价值": "自己",
            "自身价值": "自己",
            "全部自我": "全部心力",
            "事实与推断": "事实与妄想",
            "条件、时机与选择": "因缘",
            "条件和时机": "因缘",
            "多因素共同影响": "因缘和合",
            "可调整变量": "能改变的地方",
            "筛选标准": "识人的眼光",
            "心理机制": "心里的缘由",
            "复盘": "回头看看",
            "这些关系没有走成": "这些因缘没有和合",
            "关系没有走成": "因缘没有和合",
            "必须被接受": "向外求取认可",
            "往后的定局": "一生的定论",
        }
        for source, target in replacements.items():
            answer = answer.replace(source, target)
        return answer

    def _rewrite_in_corpus_voice(
        self,
        answer: str,
        retrieved: list[RetrievalResult],
        response_mode: str,
        user_message: str,
    ) -> str:
        content_references = "\n".join(
            f"- {item.reference_answer}" for item in retrieved[:2]
        )
        topic = retrieved[0].primary_topic if retrieved else ""
        voice_anchors = (*TOPIC_STYLE_ANCHORS.get(topic, ()), *STYLE_ANCHORS)
        voice_references = "\n".join(f"- {item}" for item in voice_anchors)
        length_hint = "35～80" if response_mode == "brief" else "60～120"
        messages = [
            {
                "role": "system",
                "content": (
                    "你是中文问答编辑。最终答案必须从历史佛教生活问答的语言骨架出发，"
                    "不是给现代咨询草稿做润色，也不冒充真实人物。\n"
                    f"输出 {length_hint} 个汉字、2～4 句话。直接从判断或因果说起，不复述问题，"
                    "不写咨询式共情。先从语言范本中选择一个句法骨架，保持其句长、节奏、"
                    "因果顺序和转念方式，再填入当前处境。内容参考用于确定观点。"
                    "现代草稿只用于核对事实和核心判断：不要沿用它的开头、段落结构或连续八个字以上的措辞。"
                    "可以自然使用心、外境、执著、因缘、当下等常见词。"
                    "禁止出现这些分析报告词：自我价值、判决、事实、推断、条件、时机、选择、"
                    "变量、复盘、筛选、机制、多因素。"
                    "不要增加清单、练习或新建议。\n"
                    "返回 JSON：{\"answer\": \"改写后的回答\"}"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"当前问题：\n{user_message}\n\n"
                    f"语言范本（先选骨架）：\n{voice_references}\n\n"
                    f"内容参考（选择最贴近的一条）：\n{content_references}\n\n"
                    f"现代草稿（只核对事实，不沿用措辞）：\n{answer}"
                ),
            },
        ]
        raw = self.chat_model.complete(messages)
        payload = self._parse_payload(raw)
        rewritten = str(payload.get("answer") or "").strip()
        return self._deformalize_voice(rewritten or answer)

    def respond(
        self,
        request: ChatRequest,
        stage_callback: Callable[[str], None] | None = None,
    ) -> ChatResponse:
        emit = stage_callback or (lambda _: None)
        emit("正在确认你现在最需要什么")
        prepared = self.prepare(request)
        emit("正在寻找合适的观察角度")
        self.database.append_message(prepared.session_id, "user", request.message)

        try:
            emit("正在组织回答")
            raw = self.chat_model.complete(prepared.messages)
            payload = self._parse_payload(raw)
            answer = str(payload.get("answer") or "").strip()
        except LLMNotConfigured:
            if prepared.assessment.level == "normal":
                raise
            payload = {}
            answer = safe_fallback(prepared.assessment)

        style_rewritten = False
        if (
            prepared.assessment.level == "normal"
            and request.response_mode != "practice"
            and prepared.retrieved
        ):
            try:
                answer = self._rewrite_in_corpus_voice(
                    answer,
                    prepared.retrieved,
                    request.response_mode,
                    request.message,
                )
                style_rewritten = True
            except Exception:
                # A style pass must never turn a usable primary answer into an error.
                style_rewritten = False

        answer = self._validate_safety(answer, prepared.assessment)
        needs_clarification = bool(payload.get("needs_clarification", False))
        clarifying_question = payload.get("clarifying_question")
        if needs_clarification and clarifying_question and clarifying_question not in answer:
            answer = f"{answer}\n\n{clarifying_question}".strip()

        card_payload = payload.get("card") if isinstance(payload.get("card"), dict) else None
        card = InsightCard(**card_payload) if card_payload and any(card_payload.values()) else None
        metadata = {
            "card": card.model_dump() if card else None,
            "safety_level": prepared.assessment.level,
            "safety_tags": list(prepared.assessment.tags),
            "retrieved_ids": [item.id for item in prepared.retrieved],
            "needs_clarification": needs_clarification,
            "style_rewritten": style_rewritten,
        }
        message_id = self.database.append_message(
            prepared.session_id, "assistant", answer, metadata
        )
        return ChatResponse(
            session_id=prepared.session_id,
            message_id=message_id,
            answer=answer,
            card=card,
            needs_clarification=needs_clarification,
            clarifying_question=str(clarifying_question) if clarifying_question else None,
            safety_level=prepared.assessment.level,
            retrieved_ids=[item.id for item in prepared.retrieved],
        )

