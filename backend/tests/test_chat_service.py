from __future__ import annotations

import json
from pathlib import Path

from app.db import Database
from app.models import ChatRequest
from app.services.chat import ChatService
from app.services.corpus import CorpusRepository
from app.services.retriever import LightweightRetriever
from app.services.safety import SafetyRouter


class FakeModel:
    configured = True

    def complete(self, messages: list[dict[str, str]]) -> str:
        assert any("输出要求" in item["content"] for item in messages)
        return json.dumps(
            {
                "answer": "你难受的不只是结果，更是把一次结果当成了自我判决。先把事实和评价分开，今天只完成一个能推进事情的小动作。",
                "needs_clarification": False,
                "card": {
                    "difficulty": "把结果等同于自我价值",
                    "attachment": "必须一次成功",
                    "controllable": "今天的准备",
                    "next_step": "列出下一步并做十分钟",
                    "reminder": "一次结果不是整个人生",
                },
            },
            ensure_ascii=False,
        )


def test_chat_persists_answer_and_card(tmp_path: Path) -> None:
    database = Database(tmp_path / "chat.db")
    prompt = tmp_path / "prompt.md"
    prompt.write_text("```text\n你是测试助手。\n```", encoding="utf-8")
    service = ChatService(
        database,
        LightweightRetriever(CorpusRepository(database)),
        SafetyRouter(),
        FakeModel(),  # type: ignore[arg-type]
        prompt,
    )
    result = service.respond(ChatRequest(message="我考试失败了，觉得自己很差"))
    messages = database.messages(result.session_id)
    assert len(messages) == 2
    assert result.card is not None
    assert result.card.next_step == "列出下一步并做十分钟"
    assert messages[-1]["metadata"]["card"]["reminder"] == "一次结果不是整个人生"
