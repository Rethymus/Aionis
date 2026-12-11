"""Guard-twin unification pin (deletion plan 2026-12-11 §B-1, round 2).

History: ``scripts/probe_provider_cutoff.py`` carried an inline SSRF guard
twin (``_guard`` — INV-07 structural note B, reports/audits/2026-12-10-
hidden-invariants-ops.md) whose deny criterion (``is_global`` + an explicit
198.18/15 fake-IP exemption) only approximated the canonical
``aionis.ingest._url_guard`` deny table, with no consistency test. Round 2
of the deletion plan unified the probe onto the canonical guard and deleted
the twin. This file pins the unified semantics so the twin cannot silently
resurface and the verdict flips are explicit:

* the probe module binds the canonical ``assert_safe_url`` (no local twin);
* the probe's pinned endpoint really is the pinned https vendor host;
* verdict matrix for the probe's exact call shape, DNS faked at the seam:
  public pass / loopback + link-local metadata + CGNAT deny /
  198.18.0.1 fake-IP pass (local proxy DNS mode preserved — the role the
  twin's explicit exemption played, now via deny-table omission) /
  224.0.0.1 multicast deny and 192.0.2.1 TEST-NET pass (the two known
  behavioral flips vs the deleted twin, pinned on purpose);
* non-vendor host refused before any DNS work.

Hermetic: every resolution is faked at ``_url_guard._getaddrinfo`` — no
network in this suite.
"""
from __future__ import annotations

import socket
import sys
import urllib.parse
from pathlib import Path

import pytest

from aionis.ingest import _url_guard as guard

sys.path.insert(0, "scripts")
import probe_provider_cutoff as probe


def _fake_records(ips: tuple[str, ...], port: int | None) -> list[tuple]:
    out = []
    for ip in ips:
        if ":" in ip:
            out.append((socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, port, 0, 0)))
        else:
            out.append((socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)))
    return out


def _dns(monkeypatch: pytest.MonkeyPatch, *ips: str) -> list[list]:
    """Fake the guard's resolver seam; record every resolution attempt."""

    calls: list[list] = []

    def fake(host, port, family=0, type=0):  # getaddrinfo shape
        calls.append([host, port])
        return _fake_records(ips, port)

    monkeypatch.setattr(guard, "_getaddrinfo", fake)
    return calls


# --- twin regression: the probe binds the canonical guard, no local twin ------


def test_probe_binds_canonical_guard_and_twin_is_gone() -> None:
    assert probe.assert_safe_url is guard.assert_safe_url
    assert not hasattr(probe, "_guard")


def test_probe_call_site_wires_the_canonical_guard() -> None:
    src = Path(probe.__file__).resolve().read_text(encoding="utf-8")
    assert "from aionis.ingest._url_guard import assert_safe_url" in src
    assert "assert_safe_url(_ENDPOINT" in src


# --- the pinned endpoint is the pinned https vendor host ----------------------


def test_pinned_endpoint_is_https_vendor_host() -> None:
    parts = urllib.parse.urlsplit(probe._ENDPOINT)
    assert parts.scheme == "https"
    assert parts.hostname == probe._VENDOR_HOST


# --- verdict matrix for the probe's exact call shape --------------------------


def _probe_guard(url: str) -> list[str]:
    return guard.assert_safe_url(url, (probe._VENDOR_HOST,))


def test_public_resolution_passes(monkeypatch) -> None:
    _dns(monkeypatch, "93.184.216.34")
    assert _probe_guard(probe._ENDPOINT) == ["93.184.216.34"]


def test_fake_ip_proxy_range_passes(monkeypatch) -> None:
    # 198.18/15 (local proxy fake-IP DNS mode): the deleted twin allowed it
    # via an explicit exemption; the canonical guard allows it by deny-table
    # omission. Same verdict — pinned so neither path silently regresses.
    _dns(monkeypatch, "198.18.0.1")
    assert _probe_guard(probe._ENDPOINT) == ["198.18.0.1"]


def test_testnet_documentation_range_passes(monkeypatch) -> None:
    # Behavioral flip vs the deleted twin (which denied via is_global):
    # TEST-NET-1 is outside the canonical deny table. Pinned deliberately.
    _dns(monkeypatch, "192.0.2.1")
    assert _probe_guard(probe._ENDPOINT) == ["192.0.2.1"]


@pytest.mark.parametrize(
    ("ip", "why"),
    [
        ("127.0.0.1", "loopback"),
        ("169.254.169.254", "cloud metadata"),
        ("100.64.0.1", "CGNAT — is_private is False, deny table still catches it"),
        ("224.0.0.1", "multicast — flip vs the deleted twin (is_global was True)"),
        ("10.0.0.1", "RFC1918"),
    ],
)
def test_denied_resolutions_refused(monkeypatch, ip: str, why: str) -> None:
    _dns(monkeypatch, ip)
    with pytest.raises(guard.UrlGuardError):
        _probe_guard(probe._ENDPOINT)


def test_non_vendor_host_refused_before_dns(monkeypatch) -> None:
    calls = _dns(monkeypatch, "93.184.216.34")
    evil = "https://evil.example.com/api/paas/v4/chat/completions"
    with pytest.raises(guard.UrlGuardError):
        _probe_guard(evil)
    assert calls == []  # allowlist close happens before any DNS work
