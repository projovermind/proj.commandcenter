"""Prompt loader -- delegates to Overmind's prompt_loader.

Searches for prompts in two locations (in order):
  1. CommandCenter/config/prompts/{key}.json   (local overrides)
  2. Project Overmind/src/config/prompts/{key}.json  (shared prompts)
"""

import json
import sys
from functools import lru_cache
from pathlib import Path

# CommandCenter project root  (src/utils -> src -> CommandCenter)
_CC_ROOT = Path(__file__).resolve().parent.parent.parent
_CC_PROMPTS_DIR = _CC_ROOT / "config" / "prompts"

# Overmind project root
_OVERMIND_ROOT = Path("/Volumes/Core/Vault/\U0001f4bb Projects/Project Overmind")
_OVERMIND_PROMPTS_DIR = _OVERMIND_ROOT / "src" / "config" / "prompts"


@lru_cache(maxsize=None)
def get_prompt(key: str, field: str = "system") -> str:
    """Load a prompt field from {key}.json.

    Checks CommandCenter/config/prompts/ first, then falls back to
    Overmind/src/config/prompts/.
    """
    # 1. Local override
    local_path = _CC_PROMPTS_DIR / f"{key}.json"
    if local_path.exists():
        data = json.loads(local_path.read_text(encoding="utf-8"))
        if field in data:
            return data[field]

    # 2. Overmind fallback
    overmind_path = _OVERMIND_PROMPTS_DIR / f"{key}.json"
    if overmind_path.exists():
        data = json.loads(overmind_path.read_text(encoding="utf-8"))
        return data.get(field, "")

    return ""


def reload_prompts() -> None:
    """Clear cache -- call after editing prompt JSON at runtime."""
    get_prompt.cache_clear()
