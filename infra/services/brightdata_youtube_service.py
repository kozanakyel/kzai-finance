"""BrightData YouTube Dataset Scraper service.

Two operations (both async):
  - get_transcript(url)         – give a YouTube video URL, get transcript back
  - scrape_profile(channel_url) – give a channel URL, get channel profile + top_videos back

Transcript structure:
    The API returns transcript/formatted_transcript as a list of timed segments:
    [{"start_time": 0.0, "end_time": 1.0, "duration": 1.0, "text": "..."}]
    Use YouTubeTranscriptResult.best_transcript_text for a plain joined string.

Profile top_videos structure:
    Each item: {"Image_url": "...", "title": "...", "video_url": "...", "views": ..., "posted_time": "..."}
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import httpx

from core.config.settings import settings
from utils.logger import get_logger

_DATASET_VIDEOS = "gd_lk56epmy2i5g7lzu0k"
_DATASET_PROFILES = "gd_lk538t2k2p1k3oos71"


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class YouTubeTranscriptResult:
    """Transcript + metadata for a YouTube video scraped via BrightData.

    transcript:
        Plain text string (the raw concatenated transcript), or None.

    formatted_transcript:
        List of timed segment dicts, or None.
        [{"start_time": 0.0, "end_time": 1.0, "duration": 1.0, "text": "..."}]

    Properties:
        has_transcript            - True if at least one field is non-empty.
        formatted_transcript_text - segments joined as plain text.
        best_transcript_text      - formatted text if available, else raw transcript.
    """

    url: str
    video_id: str
    title: str
    youtuber: str
    date_posted: str | None
    duration_seconds: int | None
    transcript: str | None  # raw plain-text transcript
    formatted_transcript: list[dict[str, Any]] | None  # timed segment dicts
    transcription_language: str | None
    available_languages: list[str]
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def has_transcript(self) -> bool:
        return bool(self.transcript or self.formatted_transcript)

    @property
    def formatted_transcript_text(self) -> str | None:
        """Join formatted_transcript segment texts into a single plain string."""
        if not self.formatted_transcript:
            return None
        return " ".join(
            s.get("text", "") for s in self.formatted_transcript if s.get("text")
        )

    @property
    def best_transcript_text(self) -> str | None:
        """Formatted transcript text if available, else raw transcript string."""
        return self.formatted_transcript_text or self.transcript


@dataclass(slots=True)
class YouTubeProfileResult:
    """Channel profile scraped via BrightData.

    top_videos:
        List of the channel's top/featured videos returned directly by the profile API.
        Each item: {"Image_url": "...", "title": "...", "video_url": "...",
                    "views": ..., "posted_time": "..."}
    """

    url: str
    handle: str | None
    name: str | None
    description: str | None
    created_date: str | None
    subscribers: int | None
    videos_count: int | None
    views: int | None
    profile_image: str | None
    banner_img: str | None
    top_videos: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class BrightDataYouTubeService:
    """Async YouTube scraper via BrightData Datasets v3 API.

    Methods:
        get_transcript(url, language="English")  -> YouTubeTranscriptResult
        scrape_profile(channel_url)              -> YouTubeProfileResult
    """

    BASE_URL = "https://api.brightdata.com/datasets/v3/scrape"

    def __init__(self) -> None:
        self.api_key = settings.web_unlocker_brightdata_api_key
        self._logger = get_logger("infra.services.brightdata_youtube")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _endpoint(self, dataset_id: str) -> str:
        return (
            f"{self.BASE_URL}?dataset_id={dataset_id}&notify=false&include_errors=true"
        )

    async def _post(
        self,
        dataset_id: str,
        payload: dict[str, Any],
        poll_timeout: float = 600.0,
    ) -> list[dict[str, Any]]:
        """POST to the scrape endpoint. Handles async snapshot responses automatically."""
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                self._endpoint(dataset_id),
                json=payload,
                headers=self._headers(),
            )
            if not response.is_success:
                self._logger.error(
                    "brightdata_api_error status=%s body=%s",
                    response.status_code,
                    response.text[:500],
                )
            response.raise_for_status()
            data = response.json()

        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "snapshot_id" not in data:
            return [data]

        snapshot_id = data.get("snapshot_id")
        if not snapshot_id:
            return [data]

        self._logger.info("brightdata_snapshot_wait snapshot_id=%s", snapshot_id)
        return await self._poll_snapshot(snapshot_id, poll_timeout)

    async def _poll_snapshot(
        self, snapshot_id: str, timeout: float = 600.0, interval: float = 5.0
    ) -> list[dict[str, Any]]:
        """Poll the BrightData snapshot endpoint until results are ready."""
        snapshot_url = (
            f"https://api.brightdata.com/datasets/v3/snapshot/{snapshot_id}?format=json"
        )
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout

        async with httpx.AsyncClient(timeout=60.0) as client:
            while True:
                resp = await client.get(snapshot_url, headers=self._headers())
                if resp.status_code == 200:
                    result = resp.json()
                    if isinstance(result, list) and result:
                        self._logger.info(
                            "brightdata_snapshot_ready snapshot_id=%s count=%d",
                            snapshot_id,
                            len(result),
                        )
                        return result
                    if isinstance(result, dict) and "snapshot_id" not in result:
                        return [result]

                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise TimeoutError(
                        f"BrightData snapshot {snapshot_id!r} not ready after {timeout}s"
                    )
                wait = min(interval, remaining)
                self._logger.info(
                    "brightdata_snapshot_pending snapshot_id=%s retry_in=%.1fs",
                    snapshot_id,
                    wait,
                )
                await asyncio.sleep(wait)

    async def get_transcript(
        self,
        url: str,
        language: str = "English",
        country: str = "",
    ) -> YouTubeTranscriptResult:
        """Fetch transcript and metadata for a YouTube video URL.

        Args:
            url:      Full YouTube video URL (e.g. https://www.youtube.com/watch?v=...)
            language: Transcript language (default: "English").
            country:  Optional two-letter country code for geo-targeting.

        Returns:
            YouTubeTranscriptResult. Use best_transcript_text for plain text.
            Check has_transcript — some videos have no transcript available.
        """
        payload = {
            "input": [
                {
                    "url": url,
                    "country": country,
                    "transcription_language": language,
                }
            ]
        }
        results = await self._post(_DATASET_VIDEOS, payload)
        raw = results[0]
        lang_list = raw.get("transcript_language") or []
        available = [
            entry.get("language", "") for entry in lang_list if entry.get("language")
        ]
        self._logger.info(
            "youtube_transcript video_id=%s has_transcript=%s language=%s",
            raw.get("video_id"),
            bool(raw.get("transcript") or raw.get("formatted_transcript")),
            language,
        )
        return YouTubeTranscriptResult(
            url=raw.get("url", ""),
            video_id=raw.get("video_id", ""),
            title=raw.get("title", ""),
            youtuber=raw.get("youtuber", ""),
            date_posted=raw.get("date_posted"),
            duration_seconds=raw.get("video_length"),
            transcript=raw.get("transcript"),
            formatted_transcript=raw.get("formatted_transcript"),
            transcription_language=raw.get("transcription_language") or language,
            available_languages=available,
            raw=raw,
        )

    async def scrape_profile(self, channel_url: str) -> YouTubeProfileResult:
        """Fetch channel profile for a YouTube channel URL.

        The response includes a top_videos list with the channel's featured/top videos.
        Each top_video item: {Image_url, title, video_url, views, posted_time}

        Uses snapshot polling internally if BrightData needs extra time.

        Args:
            channel_url: YouTube channel URL (e.g. https://www.youtube.com/@MrBeast)

        Returns:
            YouTubeProfileResult with handle, name, subscribers, top_videos, etc.
        """
        results = await self._post(_DATASET_PROFILES, {"input": [{"url": channel_url}]})
        raw = results[0]
        self._logger.info(
            "youtube_scrape_profile handle=%s subscribers=%s top_videos=%d",
            raw.get("handle"),
            raw.get("subscribers"),
            len(raw.get("top_videos") or []),
        )
        return YouTubeProfileResult(
            url=raw.get("url", ""),
            handle=raw.get("handle"),
            name=raw.get("name"),
            description=raw.get("Description") or raw.get("description"),
            created_date=raw.get("created_date"),
            subscribers=raw.get("subscribers"),
            videos_count=raw.get("videos_count"),
            views=raw.get("views"),
            profile_image=raw.get("profile_image"),
            banner_img=raw.get("banner_img"),
            top_videos=raw.get("top_videos") or [],
            raw=raw,
        )


# Module-level singleton
BRIGHTDATA_YOUTUBE_SERVICE = BrightDataYouTubeService()
