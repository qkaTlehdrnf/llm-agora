"""`pip install -e .` 없이도 `llm_agora` 를 임포트할 수 있게 한다.

이 디렉터리가 곧 `llm_agora` 패키지(package-dir 매핑)라서, 미설치 상태면 임시
폴더에 `llm_agora` symlink 를 만들어 sys.path 에 올린다.
"""

import importlib.util
import sys
import tempfile
from pathlib import Path

if importlib.util.find_spec("llm_agora") is None:
    _shim = Path(tempfile.mkdtemp(prefix="llm_agora_pkgs_"))
    (_shim / "llm_agora").symlink_to(Path(__file__).resolve().parents[1])
    sys.path.insert(0, str(_shim))
