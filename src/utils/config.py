"""Config -- re-exports from Project Overmind's utils.config."""

import importlib.util
import sys
from pathlib import Path

_OVERMIND_CONFIG_PATH = Path(
    "/Volumes/Core/Vault/\U0001f4bb Projects/Project Overmind/src/utils/config.py"
)

_spec = importlib.util.spec_from_file_location(
    "overmind_config", str(_OVERMIND_CONFIG_PATH)
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

# Re-export
load_secrets = _mod.load_secrets
load_sector_config = _mod.load_sector_config
load_json_config = _mod.load_json_config
list_sector_configs = _mod.list_sector_configs
CONFIG_DIR = _mod.CONFIG_DIR

__all__ = ["load_secrets", "load_sector_config", "load_json_config",
           "list_sector_configs", "CONFIG_DIR"]
