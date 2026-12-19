"""The live-exchange stub must refuse everything in v1."""

from __future__ import annotations

import pytest

import bot.live as live_module
from bot.live import LiveExchange


def test_construction_raises():
    with pytest.raises(NotImplementedError, match="v2 milestone"):
        LiveExchange()


def test_place_order_raises():
    # Even without an instance, the method itself refuses.
    with pytest.raises(NotImplementedError, match="v2 milestone - not implemented in v1"):
        LiveExchange.place_order(None, side="buy", amount_aud=100.0)


def test_docstring_records_v2_requirements():
    doc = live_module.__doc__ or ""
    for requirement in ("HMAC-SHA256", "nonce", "apiKey", "clientId", "IP-whitelisted"):
        assert requirement.lower() in doc.lower(), f"v2 requirement {requirement!r} missing from docstring"


def test_no_credentials_read_anywhere_in_v1():
    # v1 must never read API-key style environment variables or config.
    from pathlib import Path

    repo = Path(__file__).resolve().parent.parent
    suspects = ("api_key", "apikey", "secret", "private_key", "password")
    for path in sorted((repo / "bot").rglob("*.py")):
        text = path.read_text(encoding="utf-8").lower()
        # live.py documents them; nothing else may even mention reading them.
        if path.name == "live.py":
            continue
        for word in suspects:
            assert word not in text, f"{path.name} mentions {word!r} — v1 must not touch credentials"