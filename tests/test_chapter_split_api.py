import sqlite3

from fastapi.testclient import TestClient

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore

TOKEN = "test-only-split-api-token-not-production"


def client(tmp_path):
    store = ChapterCheckpointStore(tmp_path / "chapters.sqlite")
    return TestClient(create_chapter_experiment_app(enabled=True, store=store, access_token=TOKEN),
                      headers={"X-Chapter-Token": TOKEN}), store


def test_opt_in_import_keeps_one_original_chapter_and_exact_spans(tmp_path):
    api, store = client(tmp_path)
    text = "\n\n".join(["苏晚说：“我记住了。”" + "灯亮着。" * 800] * 3)
    expected = parse_text(text, filename="chapter-experiment.txt")
    url = "/experimental/chapters/book/run:split"
    body = {"request_id": "source", "text": text}
    assert api.put(url + "/source-text", json=body).json() == {"detail": "CHAPTER_TOO_LARGE_FOR_EXPERIMENT"}
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT count(*) FROM chapter_checkpoints").fetchone()[0] == 0
    body["split_long_chapters"] = True
    response = api.put(url + "/source-text", json=body)
    assert response.status_code == 200
    state = response.json()["snapshot"]
    assert state["chapter_count"] == 1 and state["analysis_units"]["accepted_units"] == 0
    assert len(state["analysis_units"]["units"]) == 3
    assert api.put(url + "/source-text", json=body).json() == response.json()
    read = api.get(url, params={"source_sha256": state["source_sha256"]}).json()
    assert read["source_spans"] == [s.model_dump(mode="json") for s in expected.spans]
    assert read["generation_result"] is None
    assert read["snapshot"]["publication_allowed"] is False
    # Cannot reinterpret an existing run with a different batching budget/plan.
    assert api.put(url + "/source-text", json={**body, "max_chapter_chars": 4000}).status_code == 409


def test_unsafe_quote_or_single_paragraph_has_safe_error_and_no_save(tmp_path):
    api, store = client(tmp_path)
    for i, (text, code) in enumerate([
        ("文" * 7000, "CHAPTER_ATOMIC_GROUP_TOO_LARGE"),
        ("“未闭合\n\n" + "文" * 7000, "CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS"),
    ]):
        response = api.put(f"/experimental/chapters/book/run:{i}/source-text", json={
            "request_id": "import", "text": text, "split_long_chapters": True})
        assert response.status_code == 422 and response.json() == {"detail": code}
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT count(*) FROM chapter_checkpoints").fetchone()[0] == 0


def test_split_flag_strict_and_initialization_has_same_contract(tmp_path):
    api, _ = client(tmp_path)
    url = "/experimental/chapters/book/run:split"
    document = parse_text("苏晚回答。\n\n苏晚离开。", filename="chapter-experiment.txt")
    for flag in ["true", 1, None]:
        assert api.put(url + "/source-text", json={"request_id": "source", "text": "text",
                                                     "split_long_chapters": flag}).status_code == 422
    response = api.put(url, json={"request_id": "source", "source_artifact_id": "source:test",
        "spans": [s.model_dump(mode="json") for s in document.spans], "max_chapter_chars": 5,
        "split_long_chapters": True})
    assert response.status_code == 200
    assert len(response.json()["snapshot"]["analysis_units"]["units"]) == 2
    api.headers.pop("X-Chapter-Token")
    assert api.get(url, params={"source_sha256": response.json()["snapshot"]["source_sha256"]}).status_code == 401
