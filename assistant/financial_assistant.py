"""
Financial Assistant - Chat interface for Bitcoin market analysis.
"""
from services.openai_service import OpenAIService
from models.schemas import DailyFeatures, PredictionResult


class FinancialAssistant:
    """
    Chat interface for Bitcoin market analysis.
    Combines ML predictions with LLM explanations.
    """

    def __init__(self):
        self.openai = OpenAIService()
        self.context_data: list[DailyFeatures] = []
        self.prediction: PredictionResult | None = None

    def set_context(self, features: list[DailyFeatures], prediction: PredictionResult = None):
        """
        Set context data for the assistant.

        Args:
            features: List of DailyFeatures for context
            prediction: Optional prediction result
        """
        self.context_data = features
        self.prediction = prediction

    def _build_context_string(self) -> str:
        """Build context string from data."""
        if not self.context_data:
            return "No data available."

        latest = self.context_data[-1]
        context = f"""
Latest Bitcoin Market Data:
- Date: {latest.date}
- Price: ${latest.close:,.2f}
- 24h Change: {latest.price_change_pct:+.2f}%
- Volume: ${latest.volume:,.0f}
- Buy/Sell Ratio: {latest.buy_sell_ratio:.2f}

Sentiment Analysis:
- Overall: {latest.overall_sentiment:+.2f}
- Politics: {latest.politics_sentiment:+.2f}
- Federal Reserve: {latest.fed_sentiment:+.2f}
- Crypto Traders: {latest.trader_sentiment:+.2f}
- Bitcoin News: {latest.bitcoin_sentiment:+.2f}
"""

        if self.prediction:
            context += f"""
ML Prediction:
- Direction: {self.prediction.predicted_direction.value}
- Confidence: {self.prediction.confidence:.1%}
- Key Factors: {self.prediction.explanation}
"""

        return context

    def chat(self, message: str) -> str:
        """
        Process user message and return response.

        Args:
            message: User's question or message

        Returns:
            Assistant's response
        """
        context = self._build_context_string()
        messages = []
        if context:
            messages.append({
                "role": "system",
                "content": f"You are a Bitcoin market analyst. Use this context:\n{context}"
            })
        messages.append({"role": "user", "content": message})
        return self.openai.chat(messages, temperature=0.7)

    def get_market_summary(self) -> str:
        """Get a summary of current market conditions."""
        if not self.context_data:
            return "No data available for summary."

        prompt = """Based on the current market data and sentiment analysis,
provide a brief market summary including:
1. Current price trend
2. Sentiment analysis summary
3. Key observations
4. Risk factors

Keep it concise (150 words max)."""

        return self.chat(prompt)

    def explain_prediction(self) -> str:
        """Get detailed explanation of the prediction."""
        if not self.prediction:
            return "No prediction available."

        prompt = f"""The ML model predicts Bitcoin will go {self.prediction.predicted_direction.value}
with {self.prediction.confidence:.1%} confidence.

The key factors were: {self.prediction.explanation}

Please explain:
1. Why these factors matter for Bitcoin price
2. What market conditions support this prediction
3. Any risks or caveats to consider"""

        return self.chat(prompt)
