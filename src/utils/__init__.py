"""CommandCenter utilities.

Ensures Project Overmind's src/ is on sys.path so shared utilities
(llm_client, config, logger, etc.) are importable.
"""

import sys
from pathlib import Path

# Project roots
COMMANDCENTER_ROOT = Path(__file__).resolve().parent.parent.parent
OVERMIND_ROOT = Path("/Volumes/Core/Vault/\U0001f4bb Projects/Project Overmind")
OVERMIND_SRC = OVERMIND_ROOT / "src"

# Ensure Overmind src is on sys.path for shared utilities
_overmind_src_str = str(OVERMIND_SRC)
if _overmind_src_str not in sys.path:
    sys.path.append(_overmind_src_str)
