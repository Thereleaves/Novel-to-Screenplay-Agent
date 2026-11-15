import asyncio
import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from packages.agent.chapter_obligation_binding import prepare_obligation_inputs
from packages.agent.chapter_obligation_diagnostic import (
    diagnose_saved_scene,
    verify_saved_diagnostic,
)

pytest_plugins = ["tests.test_chapter_obligation_binding"]


class Provider:
    def __init__(self, *, fail=None, bad=None):
        self.calls = []
        self.fail, self.bad = fail, bad

    async def generate_json(self, **kwargs):
        self.calls.append(deepcopy(kwargs["messages"]))
        phase = len(self.calls)
        if self.fail == phase:
            raise RuntimeError("synthetic provider failure")
        payload = json.loads(kwargs["messages"][1]["content"])
        if phase == 1:
            raw = {"requirements": [{"check": name, "requirement": "NOT_REQUIRED", "claim": "合成测试",
                "reason": "只验证连接，不判断真实内容", "source_evidence_ids": ["INVALID"] if self.bad == 1 else []}
                for name in ("delegated_message", "narrative_repetition")]}
        else:
            line = payload["lines"][0]
            raw = {"observations": [{"check": name, "observation": "NOT_OBSERVED", "claim": "合成测试",
                "reason": "只验证连接，不判断真实内容", "evidence": [{"line_id": line["line_id"],
                    "quote": "not in candidate" if self.bad == 2 else line["text"], "occurrence": 0}]}
                for name in ("delegated_message", "narrative_repetition")]}
        return kwargs["response_model"].model_validate(raw)


def context(saved):
    store, session, revision, common, _ = saved

    def loader():
        return store.load(project_id=common["project_id"], run_id=common["run_id"],
                          expected_source_sha256=common["source_sha256"])

    manifest = prepare_obligation_inputs(session, revision)
    return loader, manifest, manifest["scenes"][0]["screenplay_scene_id"]


async def test_isolated_two_calls_readback_and_no_db_mutation(saved):
    loader, manifest, scene = context(saved)
    before, original = saved[0].path.read_bytes(), deepcopy(manifest)
    provider, records = Provider(), []
    report = await diagnose_saved_scene(provider, loader, manifest, screenplay_scene_id=scene,
        persist=lambda phase, value: records.append((phase, value)))
    assert len(provider.calls) == 2 and [r[0] for r in records] == ["SOURCE", "CANDIDATE"]
    source, candidate = [json.loads(call[1]["content"]) for call in provider.calls]
    assert set(source) == {"source_bank", "adaptation_rules", "evaluation_scope"}
    assert set(candidate) == {"evaluation_scope", "lines"}
    assert "source_bank" not in candidate and "lines" not in source
    assert all(len(call) == 2 for call in provider.calls)
    assert report["prompt_version"] == "dialogue-obligations-0.1.2"
    assert report["outcome"]["status"] == "REVIEW_REQUIRED_NOT_ACCEPTED"
    assert not report["published"] and not report["applied"]
    assert not report["automatic_publication_allowed"]
    assert verify_saved_diagnostic(loader, manifest, report)["model_calls"] == 0
    assert len(provider.calls) == 2 and manifest == original and saved[0].path.read_bytes() == before


@pytest.mark.parametrize("phase", [1, 2])
@pytest.mark.parametrize("mode", ["fail", "bad"])
async def test_failure_no_retry_no_partial_report(saved, phase, mode):
    loader, manifest, scene = context(saved)
    provider, records = Provider(**{mode: phase}), []
    with pytest.raises((ValueError, RuntimeError)):
        await diagnose_saved_scene(provider, loader, manifest, screenplay_scene_id=scene,
            persist=lambda stage, value: records.append(value))
    assert len(provider.calls) == phase
    assert len(records) == (phase if mode == "bad" else phase - 1)


@pytest.mark.parametrize("at", [1, 3, 5, 7])
async def test_stale_checkpoint_before_between_and_after_calls(saved, at):
    load, manifest, scene = context(saved)
    count = 0

    def loader():
        nonlocal count
        count += 1
        session, revision = load()
        return session, revision + int(count >= at)

    provider = Provider()
    with pytest.raises(ValueError, match="BINDING_MISMATCH"):
        await diagnose_saved_scene(provider, loader, manifest, screenplay_scene_id=scene)
    assert len(provider.calls) <= 2
    if at == 1:
        assert not provider.calls


@pytest.mark.parametrize("field", ["outcome", "published", "input_sha256", "source_scene_id", "prompt_version"])
async def test_readback_rejects_tampered_report(saved, field):
    loader, manifest, scene = context(saved)
    report = await diagnose_saved_scene(Provider(), loader, manifest, screenplay_scene_id=scene)
    report[field] = "tampered"
    with pytest.raises(ValueError, match="DIAGNOSTIC_BINDING_MISMATCH"):
        verify_saved_diagnostic(loader, manifest, report)


async def test_unknown_scene_and_cancel_do_not_retry(saved):
    loader, manifest, scene = context(saved)
    provider = Provider()
    with pytest.raises(ValueError, match="ONE_SAVED"):
        await diagnose_saved_scene(provider, loader, manifest, screenplay_scene_id="unknown")
    assert not provider.calls

    class Cancel:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            raise asyncio.CancelledError

    cancel = Cancel()
    with pytest.raises(asyncio.CancelledError):
        await diagnose_saved_scene(cancel, loader, manifest, screenplay_scene_id=scene)
    assert cancel.calls == 1


async def test_no_dialogue_scene_never_calls_provider(saved):
    _, session, revision, _, _ = saved
    result = deepcopy(session.generation_result())
    scene = result["candidate"]["screenplay"]["scenes"][0]
    scene["blocks"] = [b for b in scene["blocks"] if b["block_type"] != "DIALOGUE"]
    view = SimpleNamespace(generation_result=lambda: result, snapshot=session.snapshot, checkpoint=session.checkpoint)
    manifest = prepare_obligation_inputs(view, revision)
    provider = Provider()
    with pytest.raises(ValueError, match="NO_DIALOGUE"):
        await diagnose_saved_scene(provider, lambda: (view, revision), manifest, screenplay_scene_id=scene["id"])
    assert not provider.calls


async def test_readback_rejects_changed_quote_and_source_evidence(saved):
    loader, manifest, scene = context(saved)
    original = await diagnose_saved_scene(Provider(), loader, manifest, screenplay_scene_id=scene)
    for phase in ("requirements", "observations"):
        report = deepcopy(original)
        if phase == "requirements":
            report[phase]["wire_response"]["requirements"][0]["source_evidence_ids"] = ["not-a-source"]
        else:
            report[phase]["wire_response"]["observations"][0]["evidence"][0]["quote"] = "invented quotation"
        with pytest.raises(ValueError):
            verify_saved_diagnostic(loader, manifest, report)
