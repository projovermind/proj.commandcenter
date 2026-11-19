"""CommandCenter utilities.

Ensures Project Overmind's src/ is on sys.path so shared utilities
(llm_client, config, logger, etc.) are importable.
"""

import sys
from pathlib import Path

# Project roots
# 두 프로젝트는 같은 "Projects" 디렉토리의 형제. 절대경로를 박아두면 Vault 가
# 이동할 때 조용히 깨지므로(실제로 hivemind/ 세그먼트가 추가되며 브리지 전체가
# 깨졌음) 이 파일 위치에서 상대적으로 유도한다.
COMMANDCENTER_ROOT = Path(__file__).resolve().parent.parent.parent
OVERMIND_ROOT = COMMANDCENTER_ROOT.parent / "Project Overmind"
OVERMIND_SRC = OVERMIND_ROOT / "src"

if not OVERMIND_SRC.is_dir():
    raise ImportError(
        f"Project Overmind 를 찾을 수 없습니다: {OVERMIND_SRC}\n"
        "CommandCenter 와 Project Overmind 가 같은 상위 디렉토리에 있어야 합니다."
    )

# Ensure Overmind src is on sys.path for shared utilities
_overmind_src_str = str(OVERMIND_SRC)
if _overmind_src_str not in sys.path:
    sys.path.append(_overmind_src_str)

# 두 프로젝트가 모두 `utils` 라는 패키지명을 쓰기 때문에, CommandCenter 쪽이 먼저
# import 되면 Overmind 내부의 `from utils.X import ...` 가 여기서 해석되며 실패한다
# (예: utils.llm_rate_guard). 이 패키지의 검색 경로에 Overmind 의 utils 를 덧붙여
# CommandCenter 에 없는 모듈은 Overmind 것으로 자동 위임한다.
# 순서가 중요: CommandCenter 경로가 앞에 있어야 로컬 shim 이 우선한다.
_overmind_utils = str(OVERMIND_SRC / "utils")
if _overmind_utils not in __path__:
    __path__.append(_overmind_utils)
