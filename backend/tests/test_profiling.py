from __future__ import annotations

from app.services.profiling import profile_corpus_item, profile_query


def test_query_profile_finds_dilemma_not_just_topic() -> None:
    profile = profile_query(
        "我已经试过很多次了，我连谈个恋爱都要被人拒绝很多次",
        ("爱情婚姻",),
    )
    assert {"外部认可", "比较羞耻", "习惯循环"}.issubset(profile.dilemmas)
    assert "求偶或关系建立受挫" in profile.situations
    assert "依赖他人的接受" in profile.dilemma_text
    assert "比较制造的判决" in profile.pivot_text


def test_corpus_profile_uses_answer_insight() -> None:
    profile = profile_corpus_item(
        question="为什么我的感情总是坎坷？",
        answer="把幸福依附于他人，把自我价值的实现投射于感情，是痛苦的开端。",
        primary_topic="爱情婚姻",
        reasoning_moves=("外境转内心",),
    )
    assert "外部认可" in profile.dilemmas
    assert "把幸福、自我价值或安全感寄托于他人" in profile.dilemma_text
