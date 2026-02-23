"""BrightData YouTube Dataset Scraper service.

Two operations (both async):
  - get_transcript(url)        – give a YouTube video URL, get transcript back
  - scrape_profile(channel_url) – give a channel URL, get channel profile back

Transcript structure:
    The API returns transcript/formatted_transcript as a list of timed segments:
    [{"start_time": 0.0, "end_time": 1.0, "duration": 1.0, "text": "..."}]
    Use YouTubeTranscriptResult.best_transcript_text for a plain joined string.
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
    transcript: str | None                         # raw plain-text transcript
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
class YouTubeChannelVideoItem:
    """One video entry returned by the channel-videos discovery endpoint."""

    url: str
    video_id: str
    title: str
    date_posted: str | None
    video_length: int | None    # seconds
    views: int | None
    likes: int | None
    num_comments: int | None
    preview_image: str | None
    description: str | None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class YouTubeProfileResult:
    """Channel profile scraped via BrightData."""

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
    raw: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class BrightDataYouTubeService:
    """Async YouTube scraper via BrightData Datasets v3 API.

    Methods:
        get_transcript(url, language="English")                   -> YouTubeTranscriptResult
        scrape_profile(channel_url)                               -> YouTubeProfileResult
        get_channel_videos(channel_url, num_of_posts, order_by)   -> list[YouTubeChannelVideoItem]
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

    def _endpoint(self, dataset_id: str, discover_by: str | None = None) -> str:
        url = f"{self.BASE_URL}?dataset_id={dataset_id}&notify=false&include_errors=true"
        if discover_by:
            url += f"&discover_by={discover_by}"
        return url

    async def _post(
        self,
        dataset_id: str,
        payload: dict[str, Any],
        poll_timeout: float = 180.0,
        discover_by: str | None = None,
    ) -> list[dict[str, Any]]:
        """POST to the scrape endpoint. Handles async snapshot responses automatically."""
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                self._endpoint(dataset_id, discover_by=discover_by),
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
        self, snapshot_id: str, timeout: float = 180.0, interval: float = 5.0
    ) -> list[dict[str, Any]]:
        """Poll the BrightData snapshot endpoint until results are ready."""
        snapshot_url = (
            f"https://api.brightdata.com/datasets/v3/snapshot/{snapshot_id}?format=json"
        )
        loop = asyncio.get_event_loop()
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
        available = [entry.get("language", "") for entry in lang_list if entry.get("language")]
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

    async def get_channel_videos(
        self,
        channel_url: str,
        num_of_posts: int | None = None,
        order_by: str = "date",
    ) -> list[YouTubeChannelVideoItem]:
        """Fetch videos from a channel, sorted client-side by date (newest first).

        Uses the Posts API "Discover by Channel URL" endpoint.
        The API does not support server-side ordering or limiting, so results
        are sorted by date_posted and optionally sliced here.

        Args:
            channel_url:  YouTube channel URL (e.g. https://www.youtube.com/@MrBeast)
            num_of_posts: Max number of videos to return after sorting (None = all).
            order_by:     Sort field — "date" (newest first) or "views" (most first).

        Returns:
            List of YouTubeChannelVideoItem sorted as requested.
        """
        results = await self._post(
            _DATASET_VIDEOS, {"input": [{"url": channel_url}]}, discover_by="channel_url"
        )
        # Filter out BrightData crawler error items (no video_id means it's an error row)
        valid = [r for r in results if r.get("video_id") or r.get("url")]
        errors = len(results) - len(valid)
        if errors:
            self._logger.warning(
                "brightdata_channel_crawl_errors channel=%r errors=%d/%d",
                channel_url,
                errors,
                len(results),
            )

        videos = [_parse_channel_video(r) for r in valid]

        # Sort client-side (BrightData Discover endpoint does not support server-side ordering)
        if order_by == "views":
            videos.sort(key=lambda v: v.views or 0, reverse=True)
        else:
            # Default: newest first by date_posted
            videos.sort(key=lambda v: v.date_posted or "", reverse=True)

        if num_of_posts is not None:
            videos = videos[:num_of_posts]

        self._logger.info(
            "youtube_channel_videos channel=%r order_by=%s total=%d returned=%d",
            channel_url,
            order_by,
            len(valid),
            len(videos),
        )
        return videos

    async def scrape_profile(self, channel_url: str) -> YouTubeProfileResult:
        """Fetch channel profile for a YouTube channel URL.

        Uses snapshot polling internally if BrightData needs extra time.

        Args:
            channel_url: YouTube channel URL (e.g. https://www.youtube.com/@MrBeast)

        Returns:
            YouTubeProfileResult with handle, name, subscribers, etc.
        """
        results = await self._post(_DATASET_PROFILES, {"input": [{"url": channel_url}]})
        raw = results[0]
        self._logger.info(
            "youtube_scrape_profile handle=%s subscribers=%s",
            raw.get("handle"),
            raw.get("subscribers"),
        )
        return YouTubeProfileResult(
            url=raw.get("url", ""),
            handle=raw.get("handle"),
            name=raw.get("name"),
            description=raw.get("description"),
            created_date=raw.get("created_date"),
            subscribers=raw.get("subscribers"),
            videos_count=raw.get("videos_count"),
            views=raw.get("views"),
            profile_image=raw.get("profile_image"),
            banner_img=raw.get("banner_img"),
            raw=raw,
        )


def _parse_channel_video(raw: dict[str, Any]) -> YouTubeChannelVideoItem:
    return YouTubeChannelVideoItem(
        url=raw.get("url", ""),
        video_id=raw.get("video_id", ""),
        title=raw.get("title", ""),
        date_posted=raw.get("date_posted"),
        video_length=raw.get("video_length"),
        views=raw.get("views"),
        likes=raw.get("likes"),
        num_comments=raw.get("num_comments"),
        preview_image=raw.get("preview_image"),
        description=raw.get("description"),
        raw=raw,
    )


# Module-level singleton
BRIGHTDATA_YOUTUBE_SERVICE = BrightDataYouTubeService()
