"""Smoke tests — regression prevention for CommandCenter critical modules.

Runs in < 10 seconds. Catches:
- Broken imports after refactoring
- Function signature changes (missing/wrong args)
- NoneType/TypeError in formatting code
- Discord sender contract violations
- Re-export contract violations (utils wrappers)

Run manually:
    cd CommandCenter/src
    python -m pytest tests/test_smoke.py -x -q
"""
from __future__ import annotations

import importlib
import inspect

import pytest


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# P1: Critical Module Imports (0% tolerance)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CRITICAL_MODULES = [
    "utils.llm_client",
    "utils.config",
    "utils.prompt_loader",
    "addons.youtube",
    "addons.youtube.script_generator",
    "addons.youtube.character_video_prompt_generator",
    "addons.youtube_topics.addon",
    "addons.youtube_topics.discord_sender",
]


@pytest.mark.parametrize("module", CRITICAL_MODULES)
def test_critical_import(module: str):
    """Each critical module must import without errors."""
    importlib.import_module(module)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# P2: Function Signature Contracts
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_call_llm_signature():
    """call_llm must accept the documented 4 parameters."""
    from utils.llm_client import call_llm
    sig = inspect.signature(call_llm)
    params = set(sig.parameters.keys())
    required = {"user_prompt", "system", "model", "max_tokens"}
    assert required.issubset(params), f"Missing params: {required - params}"


def test_send_to_discord_signature():
    """send_to_discord must accept (message, channel_id, token)."""
    from addons.youtube_topics.discord_sender import send_to_discord
    sig = inspect.signature(send_to_discord)
    params = set(sig.parameters.keys())
    required = {"message", "channel_id", "token"}
    assert required.issubset(params), f"Missing params: {required - params}"


def test_get_prompt_signature():
    """get_prompt must accept (key, field)."""
    from utils.prompt_loader import get_prompt
    sig = inspect.signature(get_prompt)
    params = list(sig.parameters.keys())
    assert "key" in params
    assert "field" in params


def test_run_youtube_topics_signature():
    """run_youtube_topics must accept (channel_id, dry_run, skip_youtube)."""
    from addons.youtube_topics.addon import run_youtube_topics
    sig = inspect.signature(run_youtube_topics)
    params = set(sig.parameters.keys())
    required = {"channel_id", "dry_run", "skip_youtube"}
    assert required.issubset(params), f"Missing params: {required - params}"


def test_format_message_signature():
    """format_message must accept (topics, date_str)."""
    from addons.youtube_topics.discord_sender import format_message
    sig = inspect.signature(format_message)
    params = list(sig.parameters.keys())
    assert params == ["topics", "date_str"], f"Expected ['topics', 'date_str'], got {params}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# P3: NoneType / Edge Case Handling
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_get_prompt_nonexistent_key():
    """get_prompt('nonexistent') must return '', not crash."""
    from utils.prompt_loader import get_prompt, reload_prompts
    reload_prompts()  # clear cache first
    result = get_prompt("nonexistent_key_xyz_12345")
    assert result == ""


def test_reload_prompts_no_crash():
    """reload_prompts() must not crash."""
    from utils.prompt_loader import reload_prompts
    reload_prompts()  # should not raise


def test_send_to_discord_empty_token():
    """send_to_discord with empty token must return False, not crash."""
    from addons.youtube_topics.discord_sender import send_to_discord
    result = send_to_discord("test", "123456", token="")
    assert result is False


def test_format_message_empty_topics():
    """format_message({}, date) must return a string, not crash."""
    from addons.youtube_topics.discord_sender import format_message
    result = format_message({}, "2026-01-01")
    assert isinstance(result, str)
    assert "2026-01-01" in result


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# P4: Discord Sender Contract
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_discord_send_builds_request(mock_urllib):
    """send_to_discord must build correct HTTP request."""
    from addons.youtube_topics.discord_sender import send_to_discord

    result = send_to_discord("Test message", "123456789", token="test-token")
    assert result is True
    assert mock_urllib.called
    req = mock_urllib.call_args[0][0]
    assert "123456789" in req.full_url
    assert req.get_header("Authorization") == "Bot test-token"
    assert req.get_header("Content-type") == "application/json"


def test_discord_send_no_token_returns_false():
    """send_to_discord without token must return False, not crash."""
    from addons.youtube_topics.discord_sender import send_to_discord
    result = send_to_discord("Test", "123", token="")
    assert result is False


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# P5: Re-export Contracts (utils wrappers)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def test_llm_model_enum():
    """LLMModel enum must be re-exported and have REPORT/FAST members."""
    from utils.llm_client import LLMModel
    assert hasattr(LLMModel, "REPORT")
    assert hasattr(LLMModel, "FAST")


def test_config_load_secrets_callable():
    """load_secrets must be callable via CommandCenter's utils.config."""
    from utils.config import load_secrets
    assert callable(load_secrets)
