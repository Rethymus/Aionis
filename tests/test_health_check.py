"""Health check probe compliance tests (TDD).

Asserts that only approved data sources are probed, per CLAUDE.md constraints.
Tests are hermetic — no network calls (all requests mocked).
"""
from __future__ import annotations

import socket
from pathlib import Path
from unittest.mock import patch

import pytest

from aionis.ingest import _url_guard

# Blocked sources that must NOT appear in health_check probe list
BLOCKED_SOURCES = [
    "akshare",  # blocked: not in approved sources list
    "EastMoney",  # blocked: not in approved sources list
    "yfinance",  # blocked: IP-blocked per CLAUDE.md
    "Yahoo",  # blocked: IP-blocked per CLAUDE.md
    "Stooq",  # blocked: per CLAUDE.md
    "BLS",  # blocked: per CLAUDE.md
]

# Approved sources that MUST remain
APPROVED_HTTP_SOURCES = [
    "EDGAR",  # approved
    "FRED",  # approved
    "GitHub",  # approved (raw-redirect)
    "Tiingo",  # approved (prices)
    "Alpaca",  # approved (prices backup)
]


class TestHealthCheckProbes:
    def test_script_contains_no_blocked_source_references(self) -> None:
        """The executable health-check surface must not reference blocked sources."""
        script = (Path(__file__).parents[1] / "scripts" / "health_check.py").read_text()
        for blocked in BLOCKED_SOURCES:
            assert blocked.lower() not in script.lower(), (
                f"Blocked source '{blocked}' referenced in scripts/health_check.py"
            )

    def test_data_sources_contains_no_blocked_entries(self) -> None:
        """DATA_SOURCES list must not contain blocked sources like akshare/EastMoney."""
        from scripts.health_check import DATA_SOURCES

        source_names = [name for name, _, _ in DATA_SOURCES]

        for blocked in BLOCKED_SOURCES:
            assert not any(
                blocked.lower() in name.lower() for name in source_names
            ), f"Blocked source '{blocked}' found in DATA_SOURCES: {source_names}"

    def test_approved_sources_present(self) -> None:
        """All approved sources must be present in health check."""
        from scripts.health_check import DATA_SOURCES

        source_names = [name for name, _, _ in DATA_SOURCES]

        # Must have EDGAR, FRED, and GitHub raw
        assert any("EDGAR" in name for name in source_names), \
            "EDGAR missing from DATA_SOURCES"
        assert any("FRED" in name for name in source_names), \
            "FRED missing from DATA_SOURCES"
        assert any("GitHub" in name for name in source_names), \
            "GitHub raw-redirect missing from DATA_SOURCES"

    def test_no_http_policy_import(self) -> None:
        """health_check must stay standalone (no http_policy integration)."""
        import scripts.health_check as hc_module

        # Verify the module does not import http_policy
        assert "http_policy" not in dir(hc_module), \
            "health_check should NOT import http_policy (must stay standalone)"

    @patch("scripts.health_check.requests.get")
    def test_gap_enforcement(self, mock_get: patch) -> None:
        """Verify polite gap enforcement exists (MIN_GAP_S + _gap function)."""
        from scripts.health_check import MIN_GAP_S, _gap

        # Must have at least 2.0s polite floor
        assert MIN_GAP_S >= 2.0, f"MIN_GAP_S={MIN_GAP_S} < 2.0s politeness floor"

        # _gap function must be defined
        assert callable(_gap), "_gap() function must exist for rate limiting"

    def test_wheel_repos_no_blocked_sources(self) -> None:
        """WHEEL_REPOS must not reference blocked data source repos."""
        from scripts.health_check import WHEEL_REPOS

        for repo in WHEEL_REPOS:
            # akfamily/akshare is blocked but was in WHEEL_REPOS
            assert repo != "akfamily/akshare", \
                "Blocked repo 'akfamily/akshare' found in WHEEL_REPOS"

    def test_health_check_standalone_design(self) -> None:
        """Verify health_check has its own timing/retry (standalone from http_policy)."""
        from scripts.health_check import (
            DATA_SOURCES,
            WHEEL_REPOS,
            probe_alpaca,
            probe_http,
            probe_tiingo,
        )

        # Must have its own probe functions (not delegating to shared policy)
        assert callable(probe_http), "probe_http() must exist"
        assert callable(probe_tiingo), "probe_tiingo() must exist"
        assert callable(probe_alpaca), "probe_alpaca() must exist"

        # Must have data sources and wheel repos defined
        assert len(DATA_SOURCES) >= 3, "Must have at least 3 approved data sources"
        assert len(WHEEL_REPOS) >= 10, "Must have wheel repos defined"


class _FakeResponse:
    """The minimal requests.Response surface the probes touch."""

    def __init__(self, status_code: int, content: bytes = b"") -> None:
        self.status_code = status_code
        self.content = content


class TestSsrfGuardWiring:
    """The round-25 SSRF-guard wiring paradigm applied to the ops probes
    (Mimosa finding #9 + the audit's sister sites): ``assert_safe_url`` runs
    BEFORE ``requests.get`` in all three HTTP probes — fail-closed on any
    non-allowlisted / rebound URL, and semantics zero-change for the pinned
    literal probe URLs. Hermetic: the guard's DNS seam is faked (no real
    resolver in the suite) and ``_gap`` is no-op'd (politeness spacing is
    covered by ``test_gap_enforcement``, not here)."""

    @staticmethod
    def _dns(monkeypatch: pytest.MonkeyPatch, *ips: str) -> None:
        """Fake the guard's resolver seam (test_url_guard.py paradigm)."""

        def fake(host, port, family=0, type=0):  # getaddrinfo shape
            records = []
            for ip in ips:
                if ":" in ip:
                    records.append(
                        (socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, port, 0, 0))
                    )
                else:
                    records.append((socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)))
            return records

        monkeypatch.setattr(_url_guard, "_getaddrinfo", fake)

    # --- refusal (fail-closed) -------------------------------------------

    def test_probe_http_refuses_non_allowlisted_host_before_request(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from scripts.health_check import probe_http

        dns_calls: list = []
        monkeypatch.setattr(
            _url_guard, "_getaddrinfo", lambda *a, **k: dns_calls.append(a)
        )
        get_calls: list = []
        monkeypatch.setattr(
            "scripts.health_check.requests.get",
            lambda url, **kwargs: get_calls.append(url),
        )
        with pytest.raises(_url_guard.UrlGuardError, match="allowlist"):
            probe_http("evil", "https://attacker.example.com/exfil")
        assert get_calls == []  # refused BEFORE any request
        assert dns_calls == []  # pass-1 refusal: no DNS work either

    def test_probe_tiingo_refuses_private_resolution_before_request(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The probe URL is a pinned literal, so the injectable adversarial
        vector is DNS: a resolution inside 10/8 is refused pass-2, fail-closed,
        before requests.get is reached (guard provably on the fetch path)."""
        from scripts.health_check import probe_tiingo

        monkeypatch.setenv("TIINGO_API_KEY", "test-key")
        self._dns(monkeypatch, "10.1.2.3")
        get_calls: list = []
        monkeypatch.setattr(
            "scripts.health_check.requests.get",
            lambda url, **kwargs: get_calls.append(url),
        )
        with pytest.raises(_url_guard.UrlGuardError, match="10.0.0.0/8"):
            probe_tiingo()
        assert get_calls == []

    def test_probe_alpaca_refuses_metadata_resolution_before_request(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from scripts.health_check import probe_alpaca

        monkeypatch.setenv("ALPACA_KEY_ID", "test-kid")
        monkeypatch.setenv("ALPACA_SECRET_KEY", "test-sec")
        self._dns(monkeypatch, "169.254.169.254")
        get_calls: list = []
        monkeypatch.setattr(
            "scripts.health_check.requests.get",
            lambda url, **kwargs: get_calls.append(url),
        )
        with pytest.raises(_url_guard.UrlGuardError, match="169.254.0.0/16"):
            probe_alpaca()
        assert get_calls == []

    # --- legitimate URLs pass with zero observable change -----------------

    def test_probe_http_allowlisted_literal_url_passes_unchanged(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import scripts.health_check as hc

        self._dns(monkeypatch, "93.184.216.34")
        get_calls: list = []

        def fake_get(url, **kwargs):
            get_calls.append((url, kwargs))
            return _FakeResponse(200, b"ok")

        monkeypatch.setattr(hc.requests, "get", fake_get)
        monkeypatch.setattr(hc, "_gap", lambda: None)
        name, url, expect = hc.DATA_SOURCES[0]
        result = hc.probe_http(name, url, expect)
        assert result["ok"] is True and result["status"] == 200
        # same URL, same headers/timeout — the wiring added no request delta
        assert get_calls == [(url, {"headers": hc.UA, "timeout": 20})]

    def test_probe_tiingo_allowlisted_host_passes_unchanged(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import scripts.health_check as hc

        monkeypatch.setenv("TIINGO_API_KEY", "test-key")
        self._dns(monkeypatch, "93.184.216.34")
        get_calls: list = []

        def fake_get(url, **kwargs):
            get_calls.append((url, kwargs))
            return _FakeResponse(200, b"[{}]")

        monkeypatch.setattr(hc.requests, "get", fake_get)
        monkeypatch.setattr(hc, "_gap", lambda: None)
        result = hc.probe_tiingo()
        assert result["ok"] is True and result["status"] == 200
        assert len(get_calls) == 1
        assert get_calls[0][0] == hc._TIINGO_PROBE_URL  # pinned literal, unchanged
        assert get_calls[0][1]["headers"] == {"Authorization": "Token test-key"}

    def test_probe_alpaca_allowlisted_host_passes_unchanged(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import scripts.health_check as hc

        monkeypatch.setenv("ALPACA_KEY_ID", "test-kid")
        monkeypatch.setenv("ALPACA_SECRET_KEY", "test-sec")
        self._dns(monkeypatch, "93.184.216.34")
        get_calls: list = []

        def fake_get(url, **kwargs):
            get_calls.append((url, kwargs))
            return _FakeResponse(200, b"{}")

        monkeypatch.setattr(hc.requests, "get", fake_get)
        monkeypatch.setattr(hc, "_gap", lambda: None)
        result = hc.probe_alpaca()
        assert result["ok"] is True and result["status"] == 200
        assert len(get_calls) == 1
        assert get_calls[0][0] == hc._ALPACA_PROBE_URL  # pinned literal, unchanged

    # --- offline allowlist-close smoke -------------------------------------

    def test_all_probe_urls_pass_allowlist_offline(self) -> None:
        """Semantics zero-change proof: every probe URL the script can request
        today passes pass 1 (scheme + host allowlist) — offline, no DNS."""
        import scripts.health_check as hc

        ok = _url_guard.assert_scheme_host_allowed
        for _name, url, _expect in hc.DATA_SOURCES:
            ok(url, hc.ALLOWED_HOSTS)
        ok(hc._TIINGO_PROBE_URL, hc.ALLOWED_HOSTS)
        ok(hc._ALPACA_PROBE_URL, hc.ALLOWED_HOSTS)
