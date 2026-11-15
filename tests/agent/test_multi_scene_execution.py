"""Offline orchestration using actual single-scene pipeline and fake Provider."""
import asyncio
import copy
import json

import pytest

from packages.agent.multi_scene_execution import execute_multi_scene
from packages.infra.llm import LLMOutputTruncatedError
from tests.agent.test_multi_scene_plan import inputs


class Provider:
    def __init__(self, fail_at=None, mutate=None, failure=None):
        self.calls = []
        self.fail_at = fail_at
        self.mutate = mutate
        self.failure = failure

    async def generate_json(self, **kwargs):
        payload = json.loads(kwargs["messages"][1]["content"])
        self.calls.append(payload["scene"]["scene_id"])
        if self.mutate:
            self.mutate()
            self.mutate = None
        if len(self.calls) == self.fail_at:
            if self.failure is not None:
                raise self.failure
            raise RuntimeError("PRIVATE_PROVIDER_CONTENT")
        return kwargs["response_model"].model_validate({
            "source_scene_id": payload["scene"]["scene_id"],
            "blocks": [{
                "block_type": "SCENE_HEADING",
                "text": f"内景 - {payload['scene']['location'] or '地点未知'} - {payload['scene']['time_of_day'] or 'UNKNOWN'}",
                "source_span_ids": [span["id"] for span in payload["source_spans"]],
                "transformation_type": "PARAPHRASE",
            }, *[{
                "block_type": "DIALOGUE", "line_id": line["line_id"],
                "speaker_id": line["speaker_id"], "text": line["text"],
                "source_span_ids": line["source_span_ids"], "confidence": line["confidence"],
                "transformation_type": "QUOTE",
            } for line in payload["dialogues"]]],
        })


def setup():
    story, spans, state = inputs()
    story.dialogues[1].id = "line:scene:demo:0002:0001"
    return story, spans, state


def run(data, provider):
    story, spans, state = data
    return asyncio.run(execute_multi_scene(
        provider, story, spans, state=state,
        structure_artifact_id="structure:demo:v1", target_format="short_drama",
    ))


def test_all_scenes_aggregate_one_rolebook_with_global_scene_order():
    data = setup()
    before = copy.deepcopy(data)
    provider = Provider()
    result = run(data, provider)
    assert result.outcome == "READY_CANDIDATE"
    assert result.logical_calls == 2
    assert provider.calls == ["scene:demo:0001", "scene:demo:0002"]
    assert len(result.candidate.screenplay.scenes) == 2
    assert len(result.candidate.rolebooks) == 1
    assert [s.core.scene_order for s in result.candidate.rolebooks[0].scenes] == [0, 1]
    assert result.candidate.validation.passed
    assert data == before
    assert data[2].screenplay_artifact_id is None


@pytest.mark.parametrize("fail_at", [1, 2])
def test_failure_stops_and_never_exposes_partial_candidate(fail_at):
    provider = Provider(fail_at)
    result = run(setup(), provider)
    assert result.outcome == "FAILED"
    assert result.candidate is None
    assert result.logical_calls == fail_at == len(provider.calls)
    assert len(result.verified_scene_ids) == fail_at - 1
    assert result.failed_scene_id == f"scene:demo:{fail_at:04d}"
    assert "PRIVATE_PROVIDER_CONTENT" not in repr(result)


def test_truncation_after_verified_scene_discards_partial_output_without_retry():
    provider = Provider(fail_at=2, failure=LLMOutputTruncatedError())
    result = run(setup(), provider)
    assert result.outcome == "FAILED"
    assert result.error_code == "VS1B_OUTPUT_TRUNCATED"
    assert result.candidate is None
    assert result.verified_scene_ids == ("scene:demo:0001",)
    assert result.failed_scene_id == "scene:demo:0002"
    assert result.logical_calls == len(provider.calls) == 2


def test_heading_evidence_diagnostic_survives_multi_scene_boundary():
    class MissingEvidence(Provider):
        async def generate_json(self, **kwargs):
            raw = await super().generate_json(**kwargs)
            if len(self.calls) == 2:
                raw.blocks[0].source_span_ids = []
            return raw
    provider = MissingEvidence()
    result = run(setup(), provider)
    assert result.error_code == "VS1B_BLOCK_EVIDENCE_REQUIRED"
    assert result.outcome == "FAILED" and result.candidate is None
    assert result.failed_scene_id == "scene:demo:0002" and result.logical_calls == 2
    assert result.verified_scene_ids == ("scene:demo:0001",)


def test_second_scene_pending_blocks_before_first_call():
    data = setup()
    data[0].dialogues[1].review_status = "PENDING"
    provider = Provider()
    result = run(data, provider)
    assert result.outcome == "BLOCKED_REVIEW"
    assert result.candidate is None and result.logical_calls == 0 and not provider.calls


def test_provider_cannot_change_later_input_through_callers_objects():
    data = setup()
    provider = Provider(mutate=lambda: setattr(data[0].dialogues[1], "text", "changed"))
    result = run(data, provider)
    assert result.outcome == "READY_CANDIDATE"
    assert result.candidate.screenplay.scenes[1].blocks[1].text == "第二场。"


def test_cancellation_propagates_without_result():
    class Cancel(Provider):
        async def generate_json(self, **kwargs):
            raise asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        run(setup(), Cancel())


def test_each_scene_has_its_own_single_quote_repair_budget():
    class Repair(Provider):
        async def generate_json(self, **kwargs):
            if kwargs["prompt_version"] == "screenplay_quote_repair@v0.1":
                self.calls.append(self.good.source_scene_id)
                return self.good
            self.good = await super().generate_json(**kwargs)
            broken = self.good.model_copy(deep=True)
            broken.blocks[1].text = "错误引用。"
            return broken
    provider = Repair()
    result = run(setup(), provider)
    assert result.outcome == "READY_CANDIDATE"
    assert result.logical_calls == 4
    assert provider.calls == ["scene:demo:0001"] * 2 + ["scene:demo:0002"] * 2


def test_aggregate_failure_discards_all_scene_candidates(monkeypatch):
    from packages.agent import multi_scene_execution as module
    from packages.domain import ValidationIssue, ValidationReport

    monkeypatch.setattr(module, "_validate", lambda *args: ValidationReport(issues=[
        ValidationIssue(issue_code="TEST_AGGREGATE_ERROR", severity="ERROR",
                        message="Synthetic aggregate failure", affected_ids=[], repairable=False),
    ]))
    result = run(setup(), Provider())
    assert result.outcome == "FAILED" and result.candidate is None
    assert result.error_code == "AGGREGATE_VERIFY_FAILED" and result.logical_calls == 2


@pytest.mark.parametrize("field", ["screenplay_artifact_id", "task"])
def test_stale_publication_or_active_task_rejected_before_calls(field):
    data = setup()
    setattr(data[2], field, "screenplay:old" if field == "screenplay_artifact_id" else "ADAPT_SCENE")
    provider = Provider()
    result = run(data, provider)
    assert result.outcome == "FAILED" and not provider.calls
    assert result.candidate is None
