import sqlite3
import pytest
from pathlib import Path

from spiderbox.db.store import SpiderboxDB


@pytest.fixture()
def tmp_db(tmp_path: Path) -> SpiderboxDB:
    db_path = tmp_path / "test.db"
    db = SpiderboxDB(db_path=db_path)
    db.connect()
    db.init_tables()
    return db
