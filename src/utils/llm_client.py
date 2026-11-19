"""LLM client -- re-exports from Project Overmind's utils.llm_client.

Ensures CommandCenter addons can simply do:
    from utils.llm_client import call_llm, call_llm_openai, LLMModel
"""

import importlib.util
import sys
from pathlib import Path

# CommandCenter 와 Project Overmind 는 같은 "Projects" 디렉토리의 형제.
# 절대경로를 박아두면 Vault 가 이동할 때 조용히 깨지므로(실제로 hivemind/ 세그먼트가
# 추가되면서 한 번 깨졌음) 이 파일 위치에서 상대적으로 유도한다.
#   .../Projects/CommandCenter/src/utils/llm_client.py → parents[3] == ".../Projects"
_OVERMIND_LLM_PATH = (
    Path(__file__).resolve().parents[3]
    / "Project Overmind" / "src" / "utils" / "llm_client.py"
)

if not _OVERMIND_LLM_PATH.exists():
    raise ImportError(
        f"Project Overmind 의 llm_client 를 찾을 수 없습니다: {_OVERMIND_LLM_PATH}\n"
        "CommandCenter 와 Project Overmind 가 같은 상위 디렉토리에 있어야 합니다."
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
