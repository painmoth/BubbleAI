from __future__ import annotations

from app.services.chat import ChatService


def test_machine_style_triggers_rewrite() -> None:
    answer = (
        "拒绝说明这次关系没有形成，不等于自我价值的判决。"
        "可以复盘对象选择、条件、时机和筛选标准。"
    )
    assert ChatService._needs_style_rewrite(answer, "deep") is True


def test_practice_mode_keeps_explicit_exercise() -> None:
    answer = "做一个五分钟书写练习，区分事实与推断。"
    assert ChatService._needs_style_rewrite(answer, "practice") is False


def test_deformalize_replaces_analysis_language() -> None:
    answer = (
        "把恋爱的结果当成自我价值的依据，需要复盘条件、时机与选择，"
        "并调整筛选标准。"
    )
    rewritten = ChatService._deformalize_voice(answer)
    assert "拿恋爱的结果来衡量自己" in rewritten
    assert "回头看看因缘" in rewritten
    assert "识人的眼光" in rewritten
    assert "自我价值" not in rewritten
