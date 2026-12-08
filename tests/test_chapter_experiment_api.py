import pytest
from fastapi.testclient import TestClient

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider, spans

URL = "/experimental/chapters/book/run:book"
TOKEN = "test-only-chapter-token-not-for-production"


def client(tmp_path, provider=None):
    store = ChapterCheckpointStore(tmp_path / "http.sqlite")
    app = create_chapter_experiment_app(enabled=True, store=store, provider=provider, access_token=TOKEN)
    return TestClient(app, headers={"x-chapter-token": TOKEN}), store


def initialize(http):
    return http.put(URL, json={"request_id": "initial", "source_artifact_id": "source:book:1",
        "spans": [s.model_dump(mode="json") for s in spans()]})


def command(http, source, revision, request, action, arguments=None):
    return http.post(URL + "/commands", json={"request_id": request, "source_sha256": source,
        "expected_revision": revision, "action": action, "arguments": arguments or {}})


def test_disabled_factory_and_production_app_have_no_experimental_routes():
    from apps.api.main import app

    assert TestClient(create_chapter_experiment_app()).get(URL).status_code == 404
    assert not any("experimental/chapters" in path for path in app.openapi()["paths"])
    with pytest.raises(ValueError, match="STRONG_TOKEN"):
        create_chapter_experiment_app(enabled=True)


@pytest.mark.parametrize("token", [None, "wrong"])
def test_auth_rejects_before_creating_checkpoint(tmp_path, token):
    http, store = client(tmp_path)
    http.headers.pop("x-chapter-token")
    if token:
        http.headers["x-chapter-token"] = token
    assert initialize(http).status_code == 401
    with pytest.raises(ValueError, match="NOT_FOUND"):
        store.load(project_id="book", run_id="run:book", expected_source_sha256="unknown")


def test_http_review_flow_replay_conflict_and_diagnostic(tmp_path):
    provider = ChapterProvider(low=True)
    http, _ = client(tmp_path, provider)
    initial = initialize(http)
    assert initial.status_code == 200
    source = initial.json()["snapshot"]["source_sha256"]
    assert initialize(http).json() == initial.json()
    analyzed = command(http, source, 1, "analyze", "analyze").json()
    assert analyzed["status"] == "SUCCEEDED"
    blocked = command(http, source, 2, "blocked", "accept", {"decisions": {"char:book:0001": None}})
    assert blocked.json()["status"] == "FAILED"  # Command receipt, not transport failure.
    review_id = analyzed["snapshot"]["candidate"]["pending_review_ids"][0]
    reviewed = command(http, source, 3, "review", "review_structure", {"review_id": review_id})
    assert reviewed.json()["status"] == "SUCCEEDED"
    assert command(http, source, 4, "continue", "continue").json()["status"] == "SUCCEEDED"
    accepted = command(http, source, 5, "accept", "accept", {"decisions": {"char:book:0001": None}})
    assert accepted.json()["snapshot"]["accepted_chapters"] == 1
    assert command(http, source, 1, "analyze", "analyze").json() == analyzed
    assert len(provider.calls) == 2
    assert command(http, source, 1, "stale", "analyze").status_code == 409
    read = http.get(URL, params={"source_sha256": source})
    assert read.json()["revision"] == 6
    diagnostic = http.get(URL + "/diagnostic", params={"source_sha256": source}).json()
    assert diagnostic["execution_state"] == "IDLE" and "snapshot" not in diagnostic
    assert http.post(URL + "/recover", json={}).status_code == 404


def test_missing_provider_does_not_claim_or_change_state(tmp_path):
    http, _ = client(tmp_path)
    source = initialize(http).json()["snapshot"]["source_sha256"]
    assert command(http, source, 1, "analyze", "analyze").status_code == 503
    diagnostic = http.get(URL + "/diagnostic", params={"source_sha256": source}).json()
    assert diagnostic["revision"] == 1 and diagnostic["active_request"] is None


@pytest.mark.parametrize("action,args", [("generate", {}), ("analyze", {"retry": "yes"}),
    ("accept", {}), ("review_structure", {}), ("analyze", {"extra": True})])
def test_invalid_command_rejected_before_provider(tmp_path, action, args):
    provider = ChapterProvider()
    http, _ = client(tmp_path, provider)
    source = initialize(http).json()["snapshot"]["source_sha256"]
    assert command(http, source, 1, "bad", action, args).status_code == 422
    assert not provider.calls
    assert http.get(URL, params={"source_sha256": source}).json()["revision"] == 1


def test_failure_saved_and_explicit_retry_via_http(tmp_path):
    provider = ChapterProvider(fail=True)
    http, _ = client(tmp_path, provider)
    source = initialize(http).json()["snapshot"]["source_sha256"]
    failed = command(http, source, 1, "failure", "analyze")
    assert failed.status_code == 200 and failed.json()["status"] == "FAILED"
    assert command(http, source, 1, "failure", "analyze").json() == failed.json()
    assert len(provider.calls) == 1
    provider.fail = False
    assert command(http, source, 2, "retry", "analyze", {"retry": True}).json()["status"] == "SUCCEEDED"
    assert http.get(URL, params={"source_sha256": "wrong"}).status_code == 409


def test_two_chapters_with_restart_between_each_transition(tmp_path):
    provider = ChapterProvider(low_dialogue=True)
    http, store = client(tmp_path, provider)
    source = initialize(http).json()["snapshot"]["source_sha256"]
    revision = 1
    for index in range(2):
        for action in ("analyze", "review_dialogue", "accept"):
            # Fresh app, store connection and runtime: no shared session memory.
            app = create_chapter_experiment_app(enabled=True,
                store=ChapterCheckpointStore(store.path), provider=provider, access_token=TOKEN)
            with TestClient(app, headers={"x-chapter-token": TOKEN}) as restarted:
                saved = restarted.get(URL, params={"source_sha256": source}).json()
                assert saved["revision"] == revision
                args = {}
                if action == "review_dialogue":
                    line = saved["snapshot"]["candidate"]["story_structure"]["dialogues"][0]
                    args = {"review_id": line["id"], "decision_id": f"decision:{index}",
                            "expected_speaker_id": line["speaker_id"]}
                elif action == "accept":
                    args = {"decisions": {"char:book:0001": None if index == 0 else "char:book:0001"}}
                result = command(restarted, source, revision, f"{index}:{action}", action, args)
                assert result.status_code == 200 and result.json()["status"] == "SUCCEEDED"
                revision = result.json()["revision"]
    snapshot = result.json()["snapshot"]
    assert snapshot["status"] == "COMPLETE_ANALYSIS"
    assert snapshot["accepted_chapters"] == 2
    assert len(snapshot["accepted_structure"]["characters"]) == 1
    assert len(snapshot["accepted_structure"]["scenes"]) == 2
    assert not snapshot["publication_allowed"]
    assert len(provider.calls) == 4


def test_text_import_parses_chapters_idempotently_and_does_not_call_model(tmp_path):
    provider = ChapterProvider()
    http, store = client(tmp_path, provider)
    body = {"request_id": "import", "text": '第一章 书房\n\n苏晚说：“我记住了。”\n\n第二章 庭院\n\n苏晚停下。'}
    response = http.put(URL + "/source-text", json=body)
    assert response.status_code == 200
    snapshot = response.json()["snapshot"]
    assert snapshot["chapter_count"] == 2 and snapshot["accepted_chapters"] == 0
    assert http.put(URL + "/source-text", json=body).json() == response.json()
    changed = {**body, "text": body["text"] + "改动"}
    assert http.put(URL + "/source-text", json=changed).status_code == 409
    assert not provider.calls
    restored, revision = store.load(project_id="book", run_id="run:book",
                                    expected_source_sha256=snapshot["source_sha256"])
    assert revision == 1 and restored.snapshot() == snapshot


# 短 ids：巨型 CJK 参数会进入 pytest 的 PYTEST_CURRENT_TEST 环境变量，
# Windows 按 UTF-8 字节检查 32767 上限会直接 ValueError，无法进入测试体。
@pytest.mark.parametrize("text", ["   ", "正文" * 7000], ids=["blank", "oversized"])
def test_text_import_rejects_empty_or_oversized_chapter_without_truncation(tmp_path, text):
    http, store = client(tmp_path)
    assert http.put(URL + "/source-text", json={"request_id": "import", "text": text}).status_code == 422
    with pytest.raises(ValueError, match="NOT_FOUND"):
        store.load(project_id="book", run_id="run:book", expected_source_sha256="unknown")
