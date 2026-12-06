"""File storage: the R2 bucket, written by the desk over the S3 API. There is no local folder.

The unit tests answer for R2 with botocore's Stubber; the last test makes a round trip through the
real bucket and runs only where the R2 key is set.
"""
from __future__ import annotations

import io

import boto3
import pytest
from botocore.response import StreamingBody
from botocore.stub import Stubber

from app.config.settings import settings
from app.infra.storage.base import new_code, new_rid, public_url, report_prefix, report_storage
from app.infra.storage.r2 import ATTEMPTS, R2Storage, check_key, check_prefix
from app.shared.clock import today
from app.shared.errors import ExternalAPIError

BUCKET = "kirke-reports"


def _stubbed() -> tuple[R2Storage, Stubber]:
    client = boto3.client("s3", endpoint_url="https://example.r2.cloudflarestorage.com", region_name="auto",
                          aws_access_key_id="id", aws_secret_access_key="secret")
    return R2Storage(BUCKET, client), Stubber(client)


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


@pytest.mark.parametrize("key", ["weekly/index.json", "weekly/4/report.pdf", "weekly/drafts/abc/index.html",
                                 "answers/p7m2x9kd/abc/index.html", "runs/12/charts/c1.svg", "u/p7m2x9kd/261114-k7f3q9/c1.png"])
def test_the_desk_writes_the_layout(key):
    assert check_key(key) == key


@pytest.mark.parametrize("key", ["somewhere/else.txt", "weekly", "/weekly/4/index.html", "weekly/../runs/1/x",
                                 "weekly//index.html", "runs/1/a b.txt", "weekly/1/2/3/4/5/6.txt"])
def test_a_key_outside_the_layout_is_refused(key):
    with pytest.raises(ExternalAPIError):
        check_key(key)


def test_a_delete_takes_one_folder():
    assert check_prefix("runs/12") == "runs/12/"
    assert check_prefix("weekly/drafts/abc/") == "weekly/drafts/abc/"
    for prefix in ("weekly/", "runs", "", "/", "weekly/../x/"):
        with pytest.raises(ExternalAPIError):
            check_prefix(prefix)


async def test_put_sends_the_file_with_its_type():
    store, stub = _stubbed()
    stub.add_response("put_object", {}, {"Bucket": BUCKET, "Key": "weekly/4/report.pdf", "Body": b"%PDF",
                                         "ContentType": "application/pdf"})
    with stub:
        assert await store.put("weekly/4/report.pdf", b"%PDF", "application/pdf") == "weekly/4/report.pdf"
    stub.assert_no_pending_responses()


async def test_a_refused_put_is_an_external_error():
    store, stub = _stubbed()
    stub.add_client_error("put_object", service_error_code="AccessDenied", http_status_code=403)
    with stub, pytest.raises(ExternalAPIError, match="HTTP 403"):
        await store.put("weekly/4/report.pdf", b"%PDF", "application/pdf")


async def test_get_and_exists():
    store, stub = _stubbed()
    stub.add_response("get_object", {"Body": StreamingBody(io.BytesIO(b"{}"), 2)}, {"Bucket": BUCKET, "Key": "weekly/index.json"})
    stub.add_response("head_object", {}, {"Bucket": BUCKET, "Key": "weekly/index.json"})
    stub.add_client_error("head_object", service_error_code="404", http_status_code=404)
    stub.add_client_error("head_object", service_error_code="403", http_status_code=403)
    with stub:
        assert await store.get("weekly/index.json") == b"{}"
        assert await store.exists("weekly/index.json")
        assert not await store.exists("weekly/9/index.html")
        with pytest.raises(ExternalAPIError, match="HTTP 403"):      # a refusal is not "missing"
            await store.exists("weekly/9/index.html")


async def test_delete_prefix_pages_through_the_folder():
    store, stub = _stubbed()
    stub.add_response("list_objects_v2", {"Contents": [{"Key": "runs/12/a.json"}, {"Key": "runs/12/b.json"}],
                                          "IsTruncated": True, "NextContinuationToken": "t1"},
                      {"Bucket": BUCKET, "Prefix": "runs/12/"})
    stub.add_response("delete_objects", {}, {"Bucket": BUCKET, "Delete": {"Objects": [{"Key": "runs/12/a.json"},
                                                                                     {"Key": "runs/12/b.json"}], "Quiet": True}})
    stub.add_response("list_objects_v2", {"Contents": [{"Key": "runs/12/charts/c1.svg"}], "IsTruncated": False},
                      {"Bucket": BUCKET, "Prefix": "runs/12/", "ContinuationToken": "t1"})
    stub.add_response("delete_objects", {}, {"Bucket": BUCKET, "Delete": {"Objects": [{"Key": "runs/12/charts/c1.svg"}],
                                                                         "Quiet": True}})
    with stub:
        assert await store.delete_prefix("runs/12") == 3
    stub.assert_no_pending_responses()


def test_transient_failures_are_retried_by_botocore(monkeypatch):
    monkeypatch.setattr(settings, "r2_endpoint", "https://example.r2.cloudflarestorage.com")
    monkeypatch.setattr(settings, "r2_access_key_id", "id")
    monkeypatch.setattr(settings, "r2_secret_access_key", "secret")
    retries = R2Storage().s3.meta.config.retries
    assert retries["mode"] == "standard" and retries["total_max_attempts"] == ATTEMPTS >= 3


async def test_a_missing_key_is_said_plainly(monkeypatch):
    monkeypatch.setattr(settings, "r2_access_key_id", "")
    with pytest.raises(ExternalAPIError, match="R2 is not configured"):
        await R2Storage().put("weekly/index.json", b"{}", "application/json")


def test_the_only_store_is_r2():
    assert isinstance(report_storage(), R2Storage)


async def test_r2_round_trip():
    if not (settings.r2_endpoint and settings.r2_access_key_id and settings.r2_secret_access_key):
        pytest.skip("the R2 key is not set")
    await _round_trip(R2Storage())
