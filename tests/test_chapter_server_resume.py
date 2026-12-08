"""Server reopening is explicit; no model calls or budget/claim resets."""
import gc
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from packages.infra.bounded_llm import RequestBudget
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import serve_chapter_experiment as server


def existing(tmp_path):
    budget = RequestBudget(tmp_path / "budget.sqlite", max_requests=4,
                           max_input_chars=40000, max_output_tokens=4096)
    budget.reserve([])
    store = ChapterCheckpointStore(tmp_path / "chapters.sqlite")
    with sqlite3.connect(store.path) as db:
        db.execute("INSERT INTO chapter_commands VALUES "
                   "('project', 'run', 'request', 'digest', 'token', 'RUNNING', NULL)")
    return budget, store


def invoke(monkeypatch, tmp_path, *args):
    monkeypatch.setattr(sys, "argv", ["serve_chapter_experiment.py", "--workdir", str(tmp_path), *args])
    return server.main()


def test_resume_dry_run_preserves_files_and_needs_no_credentials(tmp_path, monkeypatch, capsys):
    existing(tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("CHAPTER_EXPERIMENT_TOKEN", raising=False)
    assert invoke(monkeypatch, tmp_path, "--resume-existing") == 0
    assert "DRY_RUN" in capsys.readouterr().out
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize("problem", ["budget_missing", "checkpoint_missing", "wrong_limits",
                                    "invalid_counter", "invalid_checkpoint", "invalid_budget"])
def test_invalid_resume_creates_or_changes_nothing(tmp_path, monkeypatch, problem):
    existing(tmp_path)
    gc.collect()  # sqlite3 的 with 块只提交不关闭；Windows 上重命名前需确保句柄已回收
    args = []
    if problem.endswith("_missing"):
        name = "budget.sqlite" if problem == "budget_missing" else "chapters.sqlite"
        (tmp_path / name).rename(tmp_path / (name + ".saved"))
    elif problem == "wrong_limits":
        args = ["--max-requests", "5"]
    elif problem == "invalid_counter":
        with sqlite3.connect(tmp_path / "budget.sqlite") as db:
            db.execute("UPDATE request_budget SET used=-1")
    else:
        name, table = (("chapters.sqlite", "chapter_checkpoints") if problem == "invalid_checkpoint"
                       else ("budget.sqlite", "request_budget"))
        with sqlite3.connect(tmp_path / name) as db:
            db.execute(f"DROP TABLE {table}")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-only-never-used")
    monkeypatch.setenv("CHAPTER_EXPERIMENT_TOKEN", "test-only-token-32-characters-long")
    with pytest.raises(SystemExit) as error:
        invoke(monkeypatch, tmp_path, "--resume-existing", "--execute", *args)
    assert error.value.code == 2
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


def test_resume_requires_existing_directory(tmp_path, monkeypatch):
    target = tmp_path / "missing"
    with pytest.raises(SystemExit):
        invoke(monkeypatch, target, "--resume-existing")
    assert not target.exists()


def test_execute_reopens_same_budget_and_preserves_unknown_running_claim(tmp_path, monkeypatch):
    budget, store = existing(tmp_path)
    observed = {}
    import uvicorn

    from apps.api import chapter_experiment
    from packages.infra import bounded_llm

    def provider(**kwargs):
        observed["budget"] = kwargs["budget"].status()
        return object()  # No client, calls or even network initialization in this test.

    def create_app(**kwargs):
        observed["store_path"] = kwargs["store"].path
        return SimpleNamespace(router=SimpleNamespace())

    def run(app, **kwargs):
        observed["server"] = kwargs

    monkeypatch.setattr(bounded_llm, "BoundedDeepSeekProvider", provider)
    monkeypatch.setattr(chapter_experiment, "create_chapter_experiment_app", create_app)
    monkeypatch.setattr(uvicorn, "run", run)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-only-never-used")
    monkeypatch.setenv("CHAPTER_EXPERIMENT_TOKEN", "test-only-token-32-characters-long")
    assert invoke(monkeypatch, tmp_path, "--execute", "--resume-existing") == 0
    assert observed["budget"] == budget.status()
    assert observed["budget"]["reserved_requests"] == 1
    assert observed["store_path"] == store.path
    assert observed["server"] == {"host": "127.0.0.1", "port": 8001, "access_log": False}
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT status,token FROM chapter_commands").fetchall() == [("RUNNING", "token")]


def test_without_resume_existing_directory_is_still_rejected(tmp_path, monkeypatch):
    existing(tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-only-never-used")
    monkeypatch.setenv("CHAPTER_EXPERIMENT_TOKEN", "test-only-token-32-characters-long")
    with pytest.raises(FileExistsError):
        invoke(monkeypatch, tmp_path, "--execute")
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
