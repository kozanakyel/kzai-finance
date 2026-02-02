"""
OpenAI API Service for sentiment analysis.
"""
from openai import OpenAI
import json
from config.settings import settings


class OpenAIService:
    """Wrapper for OpenAI API."""

    def __init__(self):
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def analyze_sentiment(self, news_text: str) -> dict:
        """
        Analyze news text and return sentiment scores by category.

        Args:
            news_text: Raw news text to analyze

        Returns:
            Dict with sentiment scores:
            - politics_score: -1.0 to 1.0
            - fed_score: -1.0 to 1.0
            - trader_score: -1.0 to 1.0
            - bitcoin_score: -1.0 to 1.0
            - overall_score: -1.0 to 1.0
            - explanation: brief explanation
        """
        system_prompt = """You are a financial sentiment analyst specializing in cryptocurrency markets.

Analyze the provided news text and return a JSON object with sentiment scores.
Each score should be between -1.0 (very bearish/negative) and 1.0 (very bullish/positive).

Return exactly this JSON structure:
{
    "politics_score": <float between -1.0 and 1.0>,
    "fed_score": <float between -1.0 and 1.0>,
    "trader_score": <float between -1.0 and 1.0>,
    "bitcoin_score": <float between -1.0 and 1.0>,
    "overall_score": <float between -1.0 and 1.0>,
    "explanation": "<brief 1-2 sentence explanation of the overall sentiment>"
}

Scoring guide:
- -1.0 to -0.5: Very bearish (bad news for Bitcoin)
- -0.5 to -0.1: Somewhat bearish
- -0.1 to 0.1: Neutral
- 0.1 to 0.5: Somewhat bullish
- 0.5 to 1.0: Very bullish (good news for Bitcoin)

Focus on how each category of news would impact Bitcoin price."""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": news_text}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )

        return json.loads(response.choices[0].message.content)

    def chat(self, message: str, context: str = None) -> str:
        """
        General chat interface for the financial assistant.

        Args:
            message: User message
            context: Optional context to include

        Returns:
            Assistant response
        """
        messages = []
        if context:
            messages.append({
                "role": "system",
                "content": f"You are a Bitcoin market analyst. Use this context:\n{context}"
            })
        messages.append({"role": "user", "content": message})

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.7
        )

        return response.choices[0].message.content
