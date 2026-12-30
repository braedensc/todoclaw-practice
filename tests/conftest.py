import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tally.config import load_stalls  # noqa: E402


@pytest.fixture(scope="session")
def stalls():
    return {s.slug: s for s in load_stalls(ROOT / "stalls.toml")}


@pytest.fixture
def write(tmp_path):
    def _write(name, text, encoding="utf-8"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding=encoding)
        return path
    return _write
