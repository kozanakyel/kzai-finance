"""BrightData Web Unlocker service for fetching pages as structured JSON / Markdown."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

import httpx

from core.config.settings import settings


class BrightDataWebUnlockerClient:
    """Async client for BrightData's Web Unlocker API.

    Requests pages with ``format=json`` so the response is a parsed JSON object,
    and ``data_format=markdown`` so the page body is returned as Markdown text.
    """

    BASE_URL = "https://api.brightdata.com/request"

    def __init__(self, zone: str | None = None, country: str = "us"):
        self.api_key = settings.web_unlocker_brightdata_api_key
        self.zone = zone or settings.brightdata_zone
        self.country = country

    async def fetch(self, url: str, method: str = "GET") -> dict[str, Any]:
        """Fetch *url* via Web Unlocker with ``format=json`` + ``data_format=markdown``.

        Returns a dict with at minimum:
        - ``body``        – page content converted to Markdown
        - ``status_code`` – HTTP status code from the target site
        - ``headers``     – response headers from the target site
        """
        payload = {
            "zone": self.zone,
            "url": url,
            "format": "json",
            "method": method,
            "country": self.country,
            "data_format": "markdown",
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        async with httpx.AsyncClient(timeout=50.0) as client:
            response = await client.post(self.BASE_URL, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()

    async def fetch_raw(self, url: str, method: str = "GET") -> str:
        """Fetch *url* via Web Unlocker with ``format=raw``.

        Returns the raw HTML/text response as a plain string.
        """
        payload = {
            "zone": self.zone,
            "url": url,
            "format": "raw",
            "method": method,
            "country": self.country,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        async with httpx.AsyncClient(timeout=50.0) as client:
            response = await client.post(self.BASE_URL, json=payload, headers=headers)
            response.raise_for_status()
            return response.text


BRIGHTDATA_WEB_UNLOCKER_CLIENT = BrightDataWebUnlockerClient()


class BrightDataSerpClient:
    """Async client for BrightData's SERP API zone.

    Constructs a Google search URL from a keyword and fetches raw HTML
    results via the dedicated SERP zone.
    """

    BASE_URL = "https://api.brightdata.com/request"
    GOOGLE_SEARCH_URL = "https://www.google.com/search"

    def __init__(self, country: str = "us"):
        self.api_key = settings.web_unlocker_brightdata_api_key
        self.zone = settings.brightdata_serp_zone
        self.country = country

    async def search(self, keyword: str, country: str | None = None) -> dict[str, Any]:
        """Search Google for *keyword* and return a JSON response.

        Args:
            keyword: Search query string.
            country: Two-letter country code (defaults to instance country, "us").

        Returns:
            dict with SERP results from BrightData.
        """
        country = country or self.country
        url = f"{self.GOOGLE_SEARCH_URL}?{urlencode({'q': keyword, 'gl': country, 'hl': 'en'})}"

        payload = {
            "zone": self.zone,
            "url": url,
            "format": "json",
            "method": "GET",
            "country": country,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        async with httpx.AsyncClient(timeout=50.0) as client:
            response = await client.post(self.BASE_URL, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()


BRIGHTDATA_SERP_CLIENT = BrightDataSerpClient()
