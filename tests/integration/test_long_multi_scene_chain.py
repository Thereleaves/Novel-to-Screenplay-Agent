"""Bounded synthetic long upload, real HTTP/storage, deterministic fake Provider.

This is orchestration coverage, not model quality, context-window or load testing.
"""
import asyncio
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from apps.api import single_scene_runner
from packages.domain import ValidationIssue, ValidationReport
from packages.infra.parsing import count_hanzi
from packages.storage.db import get_session
from packages.storage.models import Artifact
from packages.storage.runs import load_run
from tests.integration.test_upload_analysis_chain import (  # noqa: F401
    env,
    no_artifacts,
    settled,
    start,
    upload,
)

SCENES = 12


def long_source():
    filler = "桌上的文件袋仍然封着，窗边的灯没有亮。" * 25
    return "\n\n".join(
        f"两人来到房间{i + 1}。{filler}{name}说：“我记住了。”"
        for i in range(SCENES) for name in ("林澈", "苏晚")
    )


class LongProvider:
    def __init__(self, scenario):
        self.scenario = scenario
        self.calls = []
        self.progress = []
        self.run_id = None

    async def generate_json(self, **kwargs):
        stage = kwargs["stage"]
        payload = json.loads(kwargs["messages"][-1]["content"])
        self.calls.append(stage)
        ordinal = self.calls.count(stage)
        spans = payload.get("source_spans", [])
        expected_paragraphs = long_source().split("\n\n")
        if stage in {"ATTRIBUTE_DIALOGUE", "ADAPT_SCENE"}:
            assert [s["paragraph_index"] for s in spans] == [2 * (ordinal - 1), 2 * ordinal - 1]
            assert [s["normalized_text"] for s in spans] == expected_paragraphs[2 * (ordinal - 1):2 * ordinal]
        if stage == "EXTRACT_STRUCTURE":
            assert len(spans) == SCENES * 2
            assert [s["normalized_text"] for s in spans] == expected_paragraphs
            result = {
                "characters": [{"mention": name, "confidence": 0.99,
                                "evidence_span_ids": [spans[j]["id"]]}
                               for j, name in enumerate(("林澈", "苏晚"))],
                # Reverse model array order: normalization must use source order,
                # not lexical location labels (房间10 must not precede 房间2).
                "scenes": [{
                    "start_span_id": spans[2 * i]["id"], "end_span_id": spans[2 * i + 1]["id"],
                    "location": f"房间{i + 1}", "time_of_day": "DAY", "summary": "两人核对文件。",
                    "cast_mentions": ["林澈", "苏晚"], "confidence": 0.99,
                    "evidence_span_ids": [spans[2 * i]["id"], spans[2 * i + 1]["id"]],
                } for i in reversed(range(SCENES))],
            }
        elif stage == "ATTRIBUTE_DIALOGUE":
            if self.scenario == "last_attribution_failure" and ordinal == SCENES:
                raise RuntimeError("PRIVATE_LONG_SOURCE_FAILURE")
            result = {"lines": [{
                "text": "我记住了。", "span_ids": [span["id"]],
                "speaker_id": payload["cast"][j]["character_id"], "speaker_type": "CHARACTER",
                "evidence_level": "E1", "reasoning": "合成样例中的显式姓名。",
                "confidence": 0.3 if self.scenario == "last_review" and ordinal == SCENES else 0.99,
            } for j, span in enumerate(spans)]}
        elif stage == "ADAPT_SCENE":
            with get_session() as session:
                state = load_run(session, self.run_id)
                self.progress.append(state.progress)
                assert state.screenplay_artifact_id is None and not state.rolebook_artifact_ids
                assert not session.scalars(select(Artifact).where(
                    Artifact.project_id == state.project_id, Artifact.type != "structure",
                )).all()
            if ((self.scenario == "middle_failure" and ordinal == 6)
                    or (self.scenario == "last_failure" and ordinal == SCENES)):
                raise RuntimeError("PRIVATE_LONG_SOURCE_FAILURE")
            if self.scenario == "last_cancel" and ordinal == SCENES:
                raise asyncio.CancelledError
            result = {"source_scene_id": payload["scene"]["scene_id"], "blocks": [{
                "block_type": "SCENE_HEADING", "text": f"内景 - 房间{ordinal} - 白天",
                "source_span_ids": [span["id"] for span in spans], "transformation_type": "PARAPHRASE",
            }, *[{
                "block_type": "DIALOGUE", "text": line["text"], "line_id": line["line_id"],
                "speaker_id": line["speaker_id"], "source_span_ids": line["source_span_ids"],
                "confidence": line["confidence"], "transformation_type": "QUOTE",
            } for line in payload["dialogues"]]]}
        else:
            raise AssertionError(stage)
        return kwargs["response_model"].model_validate(result)


@pytest.mark.parametrize("scenario", [
    "success", "middle_failure", "last_failure", "last_attribution_failure", "last_review",
    "last_cancel", "aggregate_failure", "publication_failure",
])
def test_twelve_scene_long_upload_all_or_nothing(env, monkeypatch, scenario):  # noqa: F811
    client, _, data_root = env
    provider = LongProvider(scenario)
    monkeypatch.setattr(single_scene_runner, "_default_provider_factory", lambda: provider)
    source = long_source()
    assert 8000 < count_hanzi(source) < 12000
    pid, metadata = upload(client, source)
    assert metadata["span_count"] == SCENES * 2
    rid = start(client, pid)
    provider.run_id = rid
    analyzed = settled(client, rid)
    assert provider.calls == ["EXTRACT_STRUCTURE"] + ["ATTRIBUTE_DIALOGUE"] * SCENES
    if scenario == "last_attribution_failure":
        assert analyzed["status"] == "FAILED"
        no_artifacts(rid)
        return
    snapshot = client.get(f"/api/runs/{rid}/structure").json()
    story = snapshot["structure"]
    assert [s["location"] for s in story["scenes"]] == [f"房间{i + 1}" for i in range(SCENES)]
    assert len(story["dialogues"]) == len({line["id"] for line in story["dialogues"]}) == 24
    if scenario == "last_review":
        assert analyzed["status"] == "WAITING_REVIEW"
        assert client.post(f"/api/runs/{rid}/resume").status_code == 409
        assert "ADAPT_SCENE" not in provider.calls
        return
    assert analyzed["status"] == "PENDING", analyzed
    if scenario == "aggregate_failure":
        from packages.agent import multi_scene_execution
        monkeypatch.setattr(multi_scene_execution, "_validate", lambda *args: ValidationReport(issues=[
            ValidationIssue(issue_code="TEST_AGGREGATE", severity="ERROR", message="Synthetic failure",
                            affected_ids=[], repairable=False),
        ]))
    staged = []
    if scenario == "publication_failure":
        from packages.storage import single_scene_runtime
        original_link = single_scene_runtime.os.link

        def fail_final_file(source, destination):
            staged.append(Path(destination).parent.name)
            if Path(destination).parent.name == "validation":
                raise OSError("SYNTHETIC_FINAL_FILE_FAILURE")
            return original_link(source, destination)

        monkeypatch.setattr(single_scene_runtime.os, "link", fail_final_file)
    assert client.post(f"/api/runs/{rid}/resume").status_code == 202
    final = settled(client, rid)
    result = client.get(f"/api/runs/{rid}/results").json()
    calls = 6 if scenario == "middle_failure" else SCENES
    assert provider.calls.count("ADAPT_SCENE") == calls
    assert provider.progress == pytest.approx([0.35 + 0.60 * i / SCENES for i in range(calls)])
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409
    if scenario != "success":
        assert final["status"] == "FAILED", final
        verified = SCENES if scenario in {"aggregate_failure", "publication_failure"} else calls - 1
        assert final["progress"] == pytest.approx(0.35 + 0.60 * verified / SCENES)
        assert "PRIVATE_LONG_SOURCE_FAILURE" not in json.dumps(final)
        assert result["screenplay"] is None and result["rolebooks"] == [] and result["validation"] is None
        with get_session() as session:
            assert not session.scalars(select(Artifact).where(
                Artifact.project_id == pid, Artifact.type != "structure",
            )).all()
        for kind in ("screenplay", "rolebook", "validation"):
            assert not list(Path(data_root).glob(f"**/artifacts/{kind}/*"))
        if scenario == "publication_failure":
            assert staged == ["screenplay", "rolebook", "rolebook", "validation"]
        return
    assert final["status"] == "COMPLETED" and final["progress"] == 1.0
    script = result["screenplay"]["content"]
    assert len(script["scenes"]) == SCENES
    assert [s["source_scene_id"] for s in script["scenes"]] == [s["id"] for s in story["scenes"]]
    assert [b["line_id"] for s in script["scenes"] for b in s["blocks"] if b["line_id"]] == [
        line["id"] for line in story["dialogues"]]
    assert len(result["rolebooks"]) == 2 and result["validation"]["content"]["passed"]
    with get_session() as session:
        restored = load_run(session, rid)
        assert restored.screenplay_artifact_id == result["screenplay"]["artifact_id"]
        assert restored.progress == 1.0
    for artifact in result["rolebooks"]:
        book = artifact["content"]
        assert [s["core"]["scene_order"] for s in book["scenes"]] == list(range(SCENES))
        assert [line["line_id"] for s in book["scenes"] for line in s["core"]["lines"]] == [
            line["id"] for line in story["dialogues"] if line["speaker_id"] == book["character_id"]]
