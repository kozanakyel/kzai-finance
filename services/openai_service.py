"""
OpenAI API Service for chat completions.
"""
from openai import OpenAI
from config.settings import settings


class OpenAIService:
    """Low-level wrapper for OpenAI chat completions."""

    def __init__(self):
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def chat(
        self,
        messages: list[dict],
        response_format: dict | None = None,
        temperature: float = 0.7,
    ) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            response_format=response_format,
            temperature=temperature,
        )
        return response.choices[0].message.content
