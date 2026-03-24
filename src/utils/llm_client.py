"""LLM client -- re-exports from Project Overmind's utils.llm_client.

Ensures CommandCenter addons can simply do:
    from utils.llm_client import call_llm, call_llm_openai, LLMModel
"""

import importlib.util
import sys
from pathlib import Path

_OVERMIND_LLM_PATH = Path(
    "/Volumes/Core/Vault/\U0001f4bb Projects/Project Overmind/src/utils/llm_client.py"
)

# Ensure Overmind src is on path (needed for Overmind's internal imports)
_OVERMIND_SRC = str(_OVERMIND_LLM_PATH.parent.parent)
if _OVERMIND_SRC not in sys.path:
    sys.path.insert(0, _OVERMIND_SRC)

# Load Overmind's llm_client directly by file path to avoid module name collision
_spec = importlib.util.spec_from_file_location(
    "overmind_llm_client", str(_OVERMIND_LLM_PATH)
)
_overmind_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_overmind_mod)

# Re-export key symbols
call_llm = _overmind_mod.call_llm
LLMModel = _overmind_mod.LLMModel

# call_llm_openai was removed from Overmind; provide a stub for backwards compat
call_llm_openai = getattr(_overmind_mod, "call_llm_openai", None)

__all__ = ["call_llm", "call_llm_openai", "LLMModel"]
