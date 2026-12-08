import pytest
from tidemark import config as C, pipeline, service


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tidemark")
    C.DB_PATH = tmp / "t.db"
    meta = pipeline.run(db_path=C.DB_PATH, report_dir=tmp / "reports")
    service._daily_cached.cache_clear()
    return meta
