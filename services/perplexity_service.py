"""
Perplexity API Service using official perplexityai library.
"""
from perplexity import Perplexity
from config.settings import settings


class PerplexityService:
    """Low-level wrapper for Perplexity chat/search APIs."""

    def __init__(self):
        self.client = Perplexity(api_key=settings.perplexity_api_key)
        self.model = settings.perplexity_model

    def chat(self, messages: list[dict], model: str | None = None) -> str:
        response = self.client.chat.completions.create(
            messages=messages,
            model=model or self.model
        )
        return response.choices[0].message.content

    def search_news(self, query: str, max_results: int = 5):
        search = self.client.search.create(
            query=query,
            max_results=max_results
        )
        return search.results
