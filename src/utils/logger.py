"""Logger -- re-exports from Project Overmind's utils.logger."""

import importlib.util

from utils import OVERMIND_SRC

_OVERMIND_LOGGER_PATH = OVERMIND_SRC / "utils" / "logger.py"

_spec = importlib.util.spec_from_file_location(
    "overmind_logger", str(_OVERMIND_LOGGER_PATH)
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

# Re-export
get_logger = _mod.get_logger
setup_file_logging = _mod.setup_file_logging

__all__ = ["get_logger", "setup_file_logging"]
