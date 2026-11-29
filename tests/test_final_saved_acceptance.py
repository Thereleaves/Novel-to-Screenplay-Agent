"""Opt-in final rehearsal against private evidence; never creates a Provider."""
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_literary_trial import OUTPUT, PROJECT, RUN, SOURCE, initial_session

pytestmark = pytest.mark.skipif(os.environ.get("FINAL_SAVED_EVIDENCE") != "1", reason="private final evidence opt-in")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.asyncio
async def test_real_literary_candidate_http_and_dialogues_are_unchanged():
    database = OUTPUT / "chapters.sqlite"
    before = sha(database)
    store = ChapterCheckpointStore(database, read_only=True)
    source_sha = initial_session().snapshot()["source_sha256"]
    session, revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source_sha)
    token = "local-test-only-final-acceptance-32-characters"
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=token)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        url = f"/experimental/chapters/{PROJECT}/{RUN}"
        response = await client.get(url, params={"source_sha256": source_sha}, headers={"X-Chapter-Token": token})
        assert response.status_code == 200
        body = response.json()
        assert body["revision"] == revision
        assert body["generation_result"] == session.generation_result()
        assert not body["snapshot"]["publication_allowed"]
        assert (await client.get(url, params={"source_sha256": source_sha})).status_code == 401
    candidate = body["generation_result"]["candidate"]
    names = {c["id"]: c["canonical_name"] for c in body["snapshot"]["accepted_structure"]["characters"]}
    spoken = [{"speaker": names[b["speaker_id"]], "text": b["text"]}
        for s in candidate["screenplay"]["scenes"] for b in s["blocks"] if b["block_type"] == "DIALOGUE"]
    expected = json.loads(SOURCE.with_suffix(".expected.json").read_text())
    assert spoken == expected["dialogues"]
    assert candidate["validation"]["passed"]
    assert sha(database) == before


def test_user_accepted_word_files_are_intact_and_readable_packages():
    report = json.loads(Path("notes/reviews/A_LITERARY_USER_ACCEPTANCE_2026-11-26.json").read_text())
    assert report["human_signoff"] is True
    for item in report["files"]:
        path = OUTPUT / "word-performance-v1" / item["name"]
        assert sha(path) == item["sha256"]
        with ZipFile(path) as document:
            assert document.testzip() is None
            text = document.read("word/document.xml").decode()
            assert "孔乙己" in text and "w:keepNext" in text
    # ZIP/XML tests do not replace Windows Word page-layout acceptance.
