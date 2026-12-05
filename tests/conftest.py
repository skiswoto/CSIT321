import pytest

from backend import config, store


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """A fresh, empty data folder and database for one test."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "touchstone.db")
    monkeypatch.setattr(config, "JOBS_DIR", tmp_path / "jobs")
    store.init()
    return tmp_path
