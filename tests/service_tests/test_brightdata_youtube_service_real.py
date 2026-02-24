"""Real-data tests for BrightDataYouTubeService — no mocks.

Two public methods tested against the live BrightData API:
  1. get_transcript(url)         – video URL in, transcript out
  2. scrape_profile(channel_url) – channel URL in, profile + top_videos out

Test video : davincij15 channel video
             https://www.youtube.com/watch?v=IhDdN7kTnVE
Test channel: https://www.youtube.com/@davincij15

Real transcript API schema (confirmed):
  transcript / formatted_transcript:
      list of timed segment dicts
      [{"start_time": float, "end_time": float, "duration": float, "text": str}]
  transcript_language: list of {"language": str, "auto_translate": bool}

Profile top_videos schema (confirmed):
  list of dicts: {"Image_url": str, "title": str, "video_url": str,
                  "views": int|str, "posted_time": str}
"""

from __future__ import annotations

import os
from typing import Any

import pytest
import pytest_asyncio

from core.config.settings import settings
from infra.services.brightdata_youtube_service import (
    BRIGHTDATA_YOUTUBE_SERVICE,
    BrightDataYouTubeService,
    YouTubeProfileResult,
    YouTubeTranscriptResult,
)

TEST_VIDEO_URL = "https://www.youtube.com/watch?v=IhDdN7kTnVE"
TEST_CHANNEL_URL = "https://www.youtube.com/@davincij15"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _require_key() -> None:
    val = os.getenv("WEB_UNLOCKER_BRIGHTDATA_API_KEY", "").strip() or settings.web_unlocker_brightdata_api_key.strip()
    if not val:
        pytest.skip("WEB_UNLOCKER_BRIGHTDATA_API_KEY required for real-data tests.")


def _safe(text: str, n: int = 300) -> str:
    """Truncate and strip non-ASCII so Windows cp1252 terminal never raises."""
    if len(text) > n:
        text = text[:n] + "..."
    return text.encode("ascii", errors="replace").decode("ascii")


def _print_raw(label: str, raw: dict[str, Any]) -> None:
    print(f"\n{'=' * 65}")
    print(f"  {label}")
    print(f"{'=' * 65}")
    for key, val in raw.items():
        if isinstance(val, str) and len(val) > 100:
            row = f"  {key!r:<35} str({len(val)} chars)"
        elif isinstance(val, list):
            first = _safe(repr(val[0]), 80) if val else "None"
            row = f"  {key!r:<35} list[{len(val)}]  first={first}"
        elif isinstance(val, dict):
            row = f"  {key!r:<35} dict  keys={list(val.keys())}"
        else:
            row = f"  {key!r:<35} {type(val).__name__:<8} = {val!r}"
        print(_safe(row, 120))
    print(f"{'=' * 65}\n")


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def yt() -> BrightDataYouTubeService:
    _require_key()
    return BrightDataYouTubeService()


# ---------------------------------------------------------------------------
# Config (no network)
# ---------------------------------------------------------------------------


def test_service_reads_api_key_from_settings():
    _require_key()
    svc = BrightDataYouTubeService()
    print(f"\n[config] api_key present={bool(svc.api_key)}  base_url={svc.BASE_URL!r}")
    assert svc.api_key
    assert svc.BASE_URL == "https://api.brightdata.com/datasets/v3/scrape"


def test_singleton_ready():
    _require_key()
    print(f"\n[singleton] api_key present={bool(BRIGHTDATA_YOUTUBE_SERVICE.api_key)}")
    assert BRIGHTDATA_YOUTUBE_SERVICE.api_key


# ---------------------------------------------------------------------------
# TEST 1 — URL -> Transcript
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_transcript_from_video_url(yt: BrightDataYouTubeService):
    """Give a YouTube URL, get a YouTubeTranscriptResult with transcript segments."""
    result = await yt.get_transcript(TEST_VIDEO_URL, language="English")

    # Show full raw API schema
    _print_raw("get_transcript RAW API RESPONSE SCHEMA", result.raw)

    # Show parsed fields
    print(f"\n[YouTubeTranscriptResult]")
    print(f"  url                  : {_safe(result.url)}")
    print(f"  video_id             : {result.video_id!r}")
    print(f"  title                : {_safe(result.title)}")
    print(f"  youtuber             : {_safe(result.youtuber)}")
    print(f"  date_posted          : {result.date_posted!r}")
    print(f"  duration_seconds     : {result.duration_seconds}")
    print(f"  transcription_language: {result.transcription_language!r}")
    print(f"  has_transcript       : {result.has_transcript}")

    # transcript = plain string; formatted_transcript = list of timed dicts
    tr = result.transcript
    fmt = result.formatted_transcript
    print(f"  transcript           : {f'str({len(tr)} chars)' if tr else 'None'}")
    print(f"  formatted_transcript : {f'list[{len(fmt)} segments]' if fmt else 'None'}")

    if fmt:
        print(f"\n  [formatted_transcript segment schema - first 2 segments]")
        for i, seg in enumerate(fmt[:2]):
            print(f"    [{i}] start_time={seg.get('start_time')}  "
                  f"end_time={seg.get('end_time')}  "
                  f"duration={seg.get('duration')}  "
                  f"text={_safe(seg.get('text', ''), 80)!r}")

    if tr:
        print(f"\n  [transcript (raw string)] {len(tr)} chars")
        print(f"  preview: {_safe(tr, 300)}")

    plain = result.best_transcript_text
    if plain:
        print(f"\n  [best_transcript_text]  {len(plain)} chars")
        print(f"  preview: {_safe(plain, 500)}")
    else:
        print(f"\n  [best_transcript_text]  None")

    print(f"\n  [available_languages ({len(result.available_languages)})]")
    for lang in result.available_languages:
        print(f"    {_safe(lang)}")

    # Assertions
    assert isinstance(result, YouTubeTranscriptResult)
    assert result.video_id == "IhDdN7kTnVE"
    assert result.title
    assert result.youtuber
    assert result.duration_seconds == 1045

    # transcript is a plain string
    if result.transcript is not None:
        assert isinstance(result.transcript, str)

    # formatted_transcript is a list of segment dicts
    if result.formatted_transcript is not None:
        assert isinstance(result.formatted_transcript, list)
        if result.formatted_transcript:
            seg0 = result.formatted_transcript[0]
            assert "text" in seg0
            assert "start_time" in seg0
            assert "end_time" in seg0

    if result.has_transcript:
        txt = result.best_transcript_text
        assert isinstance(txt, str) and len(txt) > 0


@pytest.mark.asyncio
async def test_transcript_best_transcript_text_is_joined_plain_text(yt: BrightDataYouTubeService):
    """best_transcript_text joins all segment .text values into one string."""
    result = await yt.get_transcript(TEST_VIDEO_URL, language="English")

    if not result.has_transcript:
        print("\n[skip check] no transcript returned for this video")
        return

    text = result.best_transcript_text
    assert isinstance(text, str)
    assert len(text) > 50

    # formatted_transcript is the primary source of segments
    fmt = result.formatted_transcript
    if fmt:
        segment_texts = [s.get("text", "") for s in fmt if s.get("text")]
        assert len(segment_texts) > 0
        for seg_text in segment_texts[:3]:
            clean = seg_text.strip()
            if clean:
                assert clean in text, f"Segment {clean!r} not found in joined transcript"
        print(f"\n[formatted_transcript] segments={len(segment_texts)}  total_chars={len(text)}")
    else:
        # raw transcript is just the plain string itself
        assert result.transcript is not None
        print(f"\n[transcript (raw)] chars={len(result.transcript)}")

    print(f"  preview: {_safe(text, 400)}")


# ---------------------------------------------------------------------------
# TEST 2 — Channel URL -> Profile (includes top_videos)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_scrape_channel_profile(yt: BrightDataYouTubeService):
    """Give a YouTube channel URL, get a YouTubeProfileResult with top_videos."""
    profile = await yt.scrape_profile(TEST_CHANNEL_URL)

    # Show full raw API schema
    _print_raw("scrape_profile RAW API RESPONSE SCHEMA", profile.raw)

    # Show parsed fields
    print(f"\n[YouTubeProfileResult]")
    print(f"  url           : {_safe(profile.url)}")
    print(f"  handle        : {_safe(profile.handle or '')!r}")
    print(f"  name          : {_safe(profile.name or '')!r}")
    print(f"  subscribers   : {profile.subscribers}")
    print(f"  videos_count  : {profile.videos_count}")
    print(f"  views         : {profile.views}")
    print(f"  created_date  : {profile.created_date!r}")
    print(f"  profile_image : {_safe(profile.profile_image or '')}")
    print(f"  banner_img    : {_safe(profile.banner_img or '')}")
    if profile.description:
        print(f"  description   : {_safe(profile.description, 200)}")

    # Show top_videos
    print(f"\n[top_videos] count={len(profile.top_videos)}")
    for i, v in enumerate(profile.top_videos[:5]):
        title = _safe(v.get("title") or "", 80)
        video_url = _safe(v.get("video_url") or "", 60)
        views = v.get("views", "")
        posted = v.get("posted_time", "")
        print(f"  [{i}] title={title!r}  views={views}  posted={posted!r}  url={video_url}")

    assert isinstance(profile, YouTubeProfileResult)
    assert profile.url
    assert profile.raw

    # top_videos assertions
    assert isinstance(profile.top_videos, list)
    if profile.top_videos:
        v0 = profile.top_videos[0]
        assert isinstance(v0, dict)
        assert "title" in v0 or "video_url" in v0, (
            f"Expected 'title' or 'video_url' in top_video item, got keys: {list(v0.keys())}"
        )
        print(f"\n  [top_videos[0] keys] {list(v0.keys())}")
        
