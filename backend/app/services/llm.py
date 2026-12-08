from __future__ import annotations

from openai import OpenAI


class LLMNotConfigured(RuntimeError):
    pass


class ChatModel:
    def __init__(self, api_key: str, base_url: str, model: str):
        self.model = model
        self.client = OpenAI(api_key=api_key, base_url=base_url) if api_key and model else None

    @property
    def configured(self) -> bool:
        return self.client is not None

    def complete(self, messages: list[dict[str, str]]) -> str:
        if not self.client:
            raise LLMNotConfigured(
                "未配置模型。请设置 BUBBLEAI_LLM_API_KEY 和 BUBBLEAI_CHAT_MODEL。"
            )
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
        )
        return response.choices[0].message.content or ""

