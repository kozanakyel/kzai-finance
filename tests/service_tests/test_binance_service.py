import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from infra.services.binance_service import BinanceService


def test_diagnostics_reports_proxy_env(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example.com:8080")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example.com:8443")
    service = BinanceService()

    diagnostics = service.get_connection_diagnostics()

    assert diagnostics["proxy_environment"]["HTTP_PROXY"] == "http://proxy.example.com:8080"
    assert diagnostics["proxy_environment"]["HTTPS_PROXY"] == "http://proxy.example.com:8443"
    assert diagnostics["reason"] == "BinanceService uses a direct requests session and ignores proxy environment variables."


def test_disable_proxy_from_env(monkeypatch):
    monkeypatch.delenv("HTTP_PROXY", raising=False)
    monkeypatch.delenv("HTTPS_PROXY", raising=False)
    monkeypatch.delenv("http_proxy", raising=False)
    monkeypatch.delenv("https_proxy", raising=False)
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)

    service = BinanceService()

    assert service.disable_proxy is False
    assert service.get_connection_diagnostics()["reason"] == "BinanceService uses a direct requests session and ignores proxy environment variables."
    assert service.client.session.trust_env is False
    assert service.client.session.proxies == {}
