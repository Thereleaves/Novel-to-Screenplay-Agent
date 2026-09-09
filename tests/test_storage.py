"""存储落库与 artifact 持久化测试（成员 C）。"""
import pytest

from packages.infra.llm import LLMCallLogger, LLMCallRecord
from packages.storage import (
    flush_llm_logs,
    get_session,
    init_db,
    read_artifact,
    read_latest_artifact,
    save_artifact,
)
from packages.storage.models import LLMCall


@pytest.fixture
def session(tmp_path):
    init_db(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    s = get_session()
    yield s
    s.close()


def test_flush_llm_logs(session):
    logger = LLMCallLogger()
    logger.log(
        LLMCallRecord(
            stage="extract",
            model="deepseek-chat",
            model_tier="fast",
            prompt_version="structure_extract@v0.1",
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15,
            cost=0.0001,
        )
    )
    logger.log(
        LLMCallRecord(stage="adapt", model="deepseek-chat", model_tier="quality", ok=False, error="boom")
    )

    n = flush_llm_logs(session, logger, run_id="run1")
    assert n == 2
    assert logger.records == []

    rows = session.query(LLMCall).order_by(LLMCall.id).all()
    assert len(rows) == 2
    assert rows[0].stage == "extract"
    assert rows[0].model_tier == "fast"
    assert rows[0].prompt_version == "structure_extract@v0.1"
    assert rows[0].prompt_tokens == 10
    assert rows[0].total_tokens == 15
    assert rows[0].run_id == "run1"
    assert rows[1].ok is False
    assert rows[1].error == "boom"


def test_save_and_read_artifact(session, tmp_path):
    data_dir = tmp_path / "data"
    a = save_artifact(
        session,
        project_id="p1",
        artifact_type="structure",
        data={"characters": []},
        data_dir=data_dir,
    )
    assert a.version == 1
    assert a.id == "structure:p1:v1"
    assert a.schema_version == "0.1"

    art, data = read_artifact(session, artifact_id="structure:p1:v1")
    assert data == {"characters": []}
    assert art.path == a.path


def test_artifact_version_increments_and_latest(session, tmp_path):
    data_dir = tmp_path / "data"
    save_artifact(session, project_id="p1", artifact_type="structure", data={"v": 1}, data_dir=data_dir)
    save_artifact(session, project_id="p1", artifact_type="structure", data={"v": 2}, data_dir=data_dir)

    art, data = read_latest_artifact(session, project_id="p1", artifact_type="structure")
    assert art.version == 2
    assert data == {"v": 2}


def test_init_db_creates_parent_dir(tmp_path):
    nested = tmp_path / "a" / "b" / "app.db"
    init_db(f"sqlite:///{nested.as_posix()}")
    assert nested.parent.exists()
