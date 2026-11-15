"""Report storage: the local folder, and the real R2 bucket through the deployed site Worker."""
from __future__ import annotations

import pytest

from desk.config.settings import settings
from desk.infra.storage.base import new_code, new_rid, public_url, report_prefix, report_storage
from desk.infra.storage.local import LocalStorage
from desk.infra.storage.site import SiteStorage
from desk.shared.clock import today
from desk.shared.errors import ExternalAPIError


async def _round_trip(storage) -> None:
    prefix = report_prefix(new_code(), today(), new_rid())
    try:
        assert not await storage.exists(f"{prefix}/index.html")
        await storage.put(f"{prefix}/index.html", "<p>Kirke şğı</p>".encode("utf-8"), "text/html; charset=utf-8")
        await storage.put(f"{prefix}/c1.png", b"\x89PNG\r\n\x1a\n", "image/png")
        assert await storage.exists(f"{prefix}/index.html")
        assert (await storage.get(f"{prefix}/index.html")).decode("utf-8") == "<p>Kirke şğı</p>"
        assert await storage.get(f"{prefix}/c1.png") == b"\x89PNG\r\n\x1a\n"
    finally:
        assert await storage.delete_prefix(prefix) == 2
    assert not await storage.exists(f"{prefix}/index.html")


def test_keys_follow_the_bucket_layout():
    code, rid = new_code(), new_rid()
    assert len(code) == 8 and len(rid) == 6
    assert report_prefix("p7m2x9kd", today().replace(year=2026, month=11, day=14), "k7f3q9") == "u/p7m2x9kd/261114-k7f3q9"
    assert public_url("https://kirkeai.org/", "p7m2x9kd", today().replace(year=2026, month=11, day=14), "k7f3q9") \
        == "https://kirkeai.org/r/p7m2x9kd/261114-k7f3q9"


async def test_local_folder(tmp_path):
    storage = LocalStorage(tmp_path)
    await _round_trip(storage)
    with pytest.raises(ValueError):
        await storage.put("../outside.txt", b"x", "text/plain")


async def test_r2_through_the_site_worker():
    url = settings.report_store_url or "https://kirkeai.org"
    if not settings.kirke_api_key:
        pytest.skip("KIRKE_API_KEY is not set")
    await _round_trip(SiteStorage(url))
    with pytest.raises(ExternalAPIError):                         # a key outside the layout is refused
        await SiteStorage(url).put("somewhere/else.txt", b"x", "text/plain")
    with pytest.raises(ExternalAPIError):                         # and so is a wrong desk key
        await SiteStorage(url, key="wrong").put(f"{report_prefix(new_code(), today(), new_rid())}/index.html", b"x", "text/html")


def test_the_factory_follows_the_setting(monkeypatch):
    monkeypatch.setattr(settings, "report_store_url", "")
    assert isinstance(report_storage(), LocalStorage)
    monkeypatch.setattr(settings, "report_store_url", "https://kirkeai.org")
    assert isinstance(report_storage(), SiteStorage)
