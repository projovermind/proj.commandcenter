"""Shared fixtures for CommandCenter smoke tests — mock all external dependencies."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# ── Path setup ──────────────────────────────────────────────────────────────
# CommandCenter/src must be FIRST on sys.path so its `addons` package
# is found before Overmind's `addons` (added later by utils/__init__.py).
_CC_SRC = str(Path(__file__).parent.parent)
if _CC_SRC in sys.path:
    sys.path.remove(_CC_SRC)
sys.path.insert(0, _CC_SRC)

# Pre-import addons from CommandCenter BEFORE utils pulls in Overmind
import addons  # noqa: F401  — anchors addons to CommandCenter/src/addons

# Now import utils (triggers Overmind sys.path addition)
import utils  # noqa: F401

# After utils init, Overmind src is on path. Ensure addons still points to CC.
_expected = str(Path(_CC_SRC) / "addons" / "__init__.py")
if getattr(sys.modules.get("addons"), "__file__", "") != _expected:
    for key in list(sys.modules):
        if key == "addons" or key.startswith("addons."):
            del sys.modules[key]
    importlib.import_module("addons")


# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _mock_secrets(monkeypatch):
    """Patch load_secrets so modules don't need real config/secrets.json."""
    fake_secrets = {
        "overmind_bot_token": "fake-bot-token-for-testing",
        "openai_api_key": "fake-openai-key",
        "fred_api_key": "fake-fred-key",
        "discord_webhook": "https://fake.discord.webhook/test",
    }
    monkeypatch.setattr(
        "utils.config.load_secrets",
        lambda *a, **kw: fake_secrets,
        raising=False,
    )


@pytest.fixture()
def mock_urllib(monkeypatch):
    """Patch urllib.request.urlopen to prevent real HTTP calls."""
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)

    mock_open = MagicMock(return_value=mock_resp)
    monkeypatch.setattr("urllib.request.urlopen", mock_open)
    return mock_open


@pytest.fixture()
def mock_subprocess(monkeypatch):
    """Patch subprocess.run to prevent real CLI calls."""
    mock_result = MagicMock()
    mock_result.returncode = 0
    mock_result.stdout = "mocked LLM response"
    mock_result.stderr = ""

    mock_run = MagicMock(return_value=mock_result)
    monkeypatch.setattr("subprocess.run", mock_run)
    return mock_run
