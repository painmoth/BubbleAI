from __future__ import annotations

from types import SimpleNamespace

from app.services.llm import ChatModel


class FakeCompletions:
    def __init__(self) -> None:
        self.kwargs: dict[str, object] = {}

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))]
        )


def test_chat_model_uses_model_defaults() -> None:
    completions = FakeCompletions()
    model = ChatModel("", "", "gpt-test")
    model.client = SimpleNamespace(chat=SimpleNamespace(completions=completions))

    assert model.complete([{"role": "user", "content": "test"}]) == "ok"
    assert completions.kwargs["model"] == "gpt-test"
    assert "temperature" not in completions.kwargs
