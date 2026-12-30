"""Pytest fixtures with isolated temporary SQLite database inside workspace."""
import os
from pathlib import Path
import sys
import uuid

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture(scope="session")
def test_client():
    tmp_dir = BACKEND_DIR / "tests" / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    db_file = tmp_dir / f"test_campusos_{uuid.uuid4().hex[:8]}.db"
    os.environ["CAMPUSOS_DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    os.environ["CAMPUSOS_DEMO_SEED"] = "true"
    os.environ["CAMPUSOS_AI_PROVIDER"] = "none"
    os.environ["CAMPUSOS_AI_API_KEY"] = ""

    from app.core.config import get_settings
    get_settings.cache_clear()

    from app.db.session import engine
    engine.dispose()

    from app.main import app
    with TestClient(app) as client:
        yield client

    engine.dispose()
    if db_file.exists():
        db_file.unlink(missing_ok=True)
