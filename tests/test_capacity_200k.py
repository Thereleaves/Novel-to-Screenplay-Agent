"""Boundary and recovery acceptance only; synthetic provider is not a model."""
import json

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_capacity_200k import manifest, prepare, source_text
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.agent.test_chapter_scene_resume import ResumableProvider
from tests.test_chapter_split_api import client


def test_exact_capacity_api_boundary_and_idempotent_import(tmp_path):
    text = source_text()
    assert len(text) == 200000 and text == source_text()
    api, store = client(tmp_path)
    url = "/experimental/chapters/book/run:capacity"
    body = {"request_id": "source", "text": text, "split_long_chapters": True}
    accepted = api.put(url + "/source-text", json=body)
    assert accepted.status_code == 200
    assert api.put(url + "/source-text", json=body).json() == accepted.json()
    before = store.path.read_bytes()
    assert api.put(url + "-over/source-text", json={**body, "text": text + "字"}).status_code == 422
    assert store.path.read_bytes() == before
    read = api.get(url, params={"source_sha256": accepted.json()["snapshot"]["source_sha256"]})
    assert read.status_code == 200
    expected = parse_text(text, filename="chapter-experiment.txt")
    assert read.json()["source_spans"] == [s.model_dump(mode="json") for s in expected.spans]
    assert read.json()["generation_result"] is None
    assert read.json()["snapshot"]["publication_allowed"] is False


def test_offline_preparation_is_exact_and_never_overwrites(tmp_path):
    folder = tmp_path / "new"
    result = prepare(folder)
    assert result["units"] == result["chapters"] == 40
    assert result["model_calls"] == 0
    assert (folder / "source.txt").read_text("utf-8") == source_text()
    assert json.loads((folder / "manifest.json").read_text()) == manifest()
    with pytest.raises(FileExistsError):
        prepare(folder)


@pytest.mark.asyncio
async def test_200k_mock_pipeline_reopens_every_unit_and_resumes_failed_scene(tmp_path):
    document = parse_text(source_text(), filename="chapter-experiment.txt")
    run = ChapterAnalysisSession(document.spans, state=AgentState(project_id="book", run_id="run:book",
        source_artifact_id=f"source:{document.source_hash}"), split_long_chapters=True)
    store = ChapterCheckpointStore(tmp_path / "chapters.sqlite")
    revision = store.save(run, expected_revision=0, request_id="import")
    binding = {"project_id": "book", "run_id": "run:book", "source_sha256": run.snapshot()["source_sha256"]}
    # Controlled fake outputs intentionally do not certify prose/dialogue recall.
    provider = ChapterProvider()
    count = len(run.snapshot()["analysis_units"]["units"])
    for index in range(count):
        ready = await run.analyze_next(provider)
        assert ready["status"] == "WAITING_REVIEW"
        run.accept_current({"char:book:0001": "char:book:0001" if index else None},
                           expected_fingerprint=ready["fingerprint"])
        revision = store.save(run, expected_revision=revision, request_id=f"unit-{index}")
        run, reopened_revision = ChapterCheckpointStore(store.path).load(project_id="book", run_id="run:book",
            expected_source_sha256=binding["source_sha256"])
        assert reopened_revision == revision
        assert run.checkpoint()["payload"]["spans"] == [s.model_dump(mode="json") for s in document.spans]
    assert len(provider.calls) == count * 2 == 80
    assert [sid for scene in run.snapshot()["accepted_structure"]["scenes"]
            for sid in scene["source_span_ids"]] == [s.id for s in document.spans]
    failed = await ChapterRuntime(store).execute(**binding, expected_revision=revision,
        request_id="fail-at-20", action="generate", arguments={"target_format": "short_drama"},
        provider=ResumableProvider(fail_at=20))
    assert failed["status"] == "FAILED"
    restored, revision = ChapterCheckpointStore(store.path).load(project_id="book", run_id="run:book",
        expected_source_sha256=binding["source_sha256"])
    assert restored.generation_result()["candidate"] is None
    good = ResumableProvider()
    completed = await ChapterRuntime(ChapterCheckpointStore(store.path)).execute(**binding,
        expected_revision=revision, request_id="resume", action="generate",
        arguments={"target_format": "short_drama", "retry": True}, provider=good)
    assert completed["status"] == "SUCCEEDED"
    assert good.calls == [f"scene:book:{n:04d}" for n in range(20, 41)]
    restored, _ = store.load(project_id="book", run_id="run:book",
                             expected_source_sha256=binding["source_sha256"])
    assert len(restored.generation_result()["candidate"]["screenplay"]["scenes"]) == 40
    assert completed["snapshot"]["publication_allowed"] is False
