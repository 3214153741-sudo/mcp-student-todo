from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from study_assistant.db import init_db


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "study.db"
    init_db(path)
    return path
