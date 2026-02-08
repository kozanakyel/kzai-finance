"""
Crypto News API Service using https://cryptocurrency.cv.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable, Optional

import requests

from config.settings import settings


@dataclass(frozen=True)
class CryptoNewsArticle:
    """Lightweight representation of a crypto news article."""
    title: str
    url: str
    source: str
    published_at: Optional[date]
    summary: Optional[str] = None
    raw: Optional[dict] = None


class CryptoNewsService:
    """Client for the free cryptocurrency.cv news API."""

    def __init__(self, base_url: Optional[str] = None, session: Optional[requests.Session] = None):
        self.base_url = base_url or settings.crypto_news_base_url
        self.session = session or requests.Session()

    def fetch_latest(self, limit: int = 10, ticker: Optional[str] = None) -> list[CryptoNewsArticle]:
        params = {"limit": limit}
        if ticker:
            params["ticker"] = ticker.upper()
        payload = self._get_json("/api/news", params=params)
        return self._parse_articles(payload)

    def fetch_archive_month(
        self,
        year_month: str,
        ticker: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[CryptoNewsArticle]:
        params: dict[str, Any] = {"date": year_month}
        if ticker:
            params["ticker"] = ticker.upper()
        if limit:
            params["limit"] = limit
        payload = self._get_json("/api/archive", params=params)
        return self._parse_articles(payload)

    def fetch_daily_news(
        self,
        target_date: date,
        ticker: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> list[CryptoNewsArticle]:
        year_month = target_date.strftime("%Y-%m")
        articles = self.fetch_archive_month(year_month, ticker=ticker, limit=limit)
        return [
            article for article in articles
            if article.published_at == target_date
        ]

    def _get_json(self, path: str, params: Optional[dict[str, Any]] = None) -> Any:
        url = f"{self.base_url}{path}"
        response = self.session.get(url, params=params, timeout=30)
        response.raise_for_status()
        return response.json()

    def _parse_articles(self, payload: Any) -> list[CryptoNewsArticle]:
        articles_data = self._extract_article_list(payload)
        articles: list[CryptoNewsArticle] = []
        for item in articles_data:
            published_at = self._parse_article_date(item)
            articles.append(CryptoNewsArticle(
                title=item.get("title", "").strip(),
                url=item.get("url", ""),
                source=item.get("source", ""),
                published_at=published_at,
                summary=item.get("summary") or item.get("description"),
                raw=item,
            ))
        return articles

    @staticmethod
    def _extract_article_list(payload: Any) -> Iterable[dict]:
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for key in ("articles", "data", "results"):
                if key in payload and isinstance(payload[key], list):
                    return payload[key]
        return []

    @staticmethod
    def _parse_article_date(item: dict) -> Optional[date]:
        for key in ("date", "published_at", "publishedAt", "time", "timestamp"):
            value = item.get(key)
            if value is None:
                continue
            parsed = CryptoNewsService._parse_date_value(value)
            if parsed:
                return parsed
        return None

    @staticmethod
    def _parse_date_value(value: Any) -> Optional[date]:
        if isinstance(value, (int, float)):
            try:
                return datetime.utcfromtimestamp(value / 1000).date()
            except (ValueError, OSError):
                return None
        if isinstance(value, str):
            cleaned = value.replace("Z", "+00:00")
            try:
                return datetime.fromisoformat(cleaned).date()
            except ValueError:
                return None
        return None
