"""Independent, unbilled preparation is neither attribution nor generation."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.scene_partition_review import parse_partition_decision
from packages.agent.structure_review import StructureReviewSnapshot
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_attribution as preparation
from tests.agent.test_chapter_scene_partition import partition
from tests.agent.test_partition_character_additions import confirmed, missing_group, pending_missing
from tests.agent.test_scene_partition_review import resolve
from tests.test_prepare_natural_10k_content_review import assert_previews


def test_projection_excludes_profiles_without_editing_raw_data():
    before, spans, decision = missing_group()
    before.raw.characters[0].traits = ["局部行为，不是稳定性格"]
    before.raw.characters[0].role_type = "叙述者"
    after, _ = resolve(before, spans, parse_partition_decision(decision))
    original = deepcopy(after)
    assert_previews(after, preparation.verify_attribution_projection(after))
    assert after == original


@pytest.mark.parametrize("change", ["traits", "role", "oracle", "cast_extra"])
def test_projection_rejects_added_profiles_and_review_answers(monkeypatch, change):
    before, spans, decision = missing_group()
    after, _ = resolve(before, spans, parse_partition_decision(decision))
    builder = preparation.content.build_attribution_previews

    def changed(value):
        previews = builder(value)
        request = previews["requests"][0]
        payload = json.loads(request["messages"][1]["content"])
        if change == "traits":
            payload["traits"] = value.raw.characters[0].traits
        elif change == "role":
            payload["role_type"] = value.raw.characters[0].role_type
        elif change == "oracle":
            payload["expected_direct_speech"] = []
        else:
            payload["cast"][0]["review_answer"] = "unreviewed"
        request["messages"][1]["content"] = json.dumps(payload)
        return previews

    monkeypatch.setattr(preparation.content, "build_attribution_previews", changed)
    with pytest.raises(ValueError, match="ATTRIBUTION_PROFILE_EXCLUSION_CHANGED|ATTRIBUTION_UNREVIEWED_PAYLOAD"):
        preparation.verify_attribution_projection(after)


@pytest.mark.asyncio
async def test_public_confirmation_still_blocks_acceptance_and_generation():
    run, provider, data, spans = await pending_missing()
    with pytest.raises(ValueError, match="ATTRIBUTION_PREPARATION_BOUNDARY_REQUIRED"):
        preparation.validate_boundary(run)
    partition(run, confirmed(data, spans))
    before = run.checkpoint()
    after = preparation.validate_boundary(run)
    assert after.normalized().pending_review_ids == []
    assert run.checkpoint() == before
    with pytest.raises(ValueError, match="ALL_CHAPTERS_MUST_BE_ACCEPTED"):
        await run.generate_candidate(provider, expected_fingerprint=run.snapshot()["fingerprint"], target_format="STAGE")
    assert run.checkpoint() == before and provider.calls == ["EXTRACT_STRUCTURE"]


@pytest.mark.asyncio
async def test_public_attributed_state_is_not_a_preparation():
    run, provider, data, spans = await pending_missing()
    partition(run, confirmed(data, spans))
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    before = run.checkpoint()
    with pytest.raises(ValueError, match="ATTRIBUTION_PREPARATION_BOUNDARY_REQUIRED"):
        preparation.validate_boundary(run)
    assert run.checkpoint() == before


@pytest.mark.parametrize("argument", ["--execute", "--allow-real", "--budget", "--accept"])
def test_cli_does_not_accept_execution_or_paid_authority(monkeypatch, argument):
    monkeypatch.setattr("sys.argv", ["prepare_natural_10k_attribution.py", argument])
    with pytest.raises(SystemExit) as exc:
        preparation.main()
    assert exc.value.code == 2


@pytest.fixture
def prepared(monkeypatch):
    if os.environ.get("NATURAL_10K_STRUCTURE_PROBE_EVIDENCE") != "1":
        pytest.skip("private saved structure probe opt-in")

    def forbidden(*args, **kwargs):
        raise AssertionError("ATTRIBUTION_PREPARATION_MUST_NOT_CONSTRUCT_PROVIDER")

    monkeypatch.setattr(DeepSeekProvider, "__init__", forbidden)
    result = preparation.prepare()
    yield result
    preparation.parent.check_guards(result[2]["summary"]["protected_sha256"])


def test_real_three_explicit_confirmations_preserve_source_and_confidence(prepared):
    original, reviewed, packet = prepared
    summary = packet["summary"]
    assert summary["status"] == "STRUCTURE_CONFIRMED_ATTRIBUTION_NOT_EXECUTED"
    assert summary["reviewer"] == "AGENT" and summary["human_signoff"] is False
    assert summary["confirmed_review_ids"] == [f"{kind}:natural-guduzhe-structure-probe:{suffix}"
        for kind, suffix in [("char", "0004"), ("char", "0005"), ("scene", "0007")]]
    assert summary["pending_review_ids"] == []
    assert summary["source_paragraphs"] == 19 and len(summary["source_ranges"]) == 7
    assert summary["narrative_fragment_count"] == 45
    assert summary["model_calls"] == summary["new_accounted_micro_cny"] == summary["accepted_units"] == 0
    assert summary["accounted_micro_cny"] == 5790336 and len(summary["protected_sha256"]) == 50
    assert not any(summary[k] for k in ("generation_ready", "generated", "published", "paid_execution_authorized"))
    assert original.snapshot()["candidate"]["pending_review_ids"]
    before = StructureReviewSnapshot.model_validate(original.snapshot()["candidate"]["structure_review_snapshot"])
    after = preparation.validate_boundary(reviewed)
    assert after.source_spans == before.source_spans
    assert after.raw.characters[:3] == before.raw.characters
    assert all(c.confidence == 0.0 and not c.traits for c in after.raw.characters[3:])
    assert after.raw.scenes[-1].confidence == 0.6
    assert fingerprint(original.checkpoint()) == summary["original_checkpoint_fingerprint"]
    assert fingerprint(reviewed.checkpoint()) == summary["reviewed_checkpoint_fingerprint"]
    assert packet["partition_receipt"]["version"] == 3


def test_real_traits_are_audited_not_approved_or_sent_to_attribution(prepared):
    _, reviewed, packet = prepared
    after = preparation.validate_boundary(reviewed)
    audit = packet["profile_audit"]
    assert len(audit["items"]) == 9
    assert audit["status"] == "GENERATION_PROFILE_REVIEW_REQUIRED"
    assert not any(audit[k] for k in ("traits_mutated", "generation_profile_approved", "automatic_profile_guard_added",
                                     "attribution_consumes_traits_or_role"))
    assert audit["generation_consumes_traits_and_role"] is True
    assert [i["original_trait"] for i in audit["items"]] == [t for c in after.raw.characters for t in c.traits]
    assert all(i["global_trait_accepted"] is False for i in audit["items"])
    spans = {s.id: s.normalized_text for s in after.source_spans}
    for item in audit["items"]:
        assert all(spans[c["span_id"]] == c["quote"] for c in item["citations"])
    assert audit["items"][0]["interpretation"] == "LOCAL_UNCERTAIN_MOTIVE"
    assert audit["items"][-2]["interpretation"] == "INFERRED_MOTIVE"
    assert audit["items"][-1]["interpretation"] == "TIME_BOUND_STATE"
    assert_previews(after, packet["attribution_previews"])
    assert packet["summary"]["attribution_request_count"] == 7


@pytest.mark.parametrize("field", ["trait", "character"])
def test_profile_review_rejects_unreviewed_scope(prepared, field):
    _, reviewed, _ = prepared
    after = preparation.validate_boundary(reviewed)
    if field == "trait":
        after.raw.characters[0].traits.append("新增性格")
    else:
        after.raw.characters[0].mention = "另一个人"
    with pytest.raises(ValueError, match="ATTRIBUTION_PROFILE_SCOPE_CHANGED"):
        preparation.profile_audit(after)


@pytest.mark.asyncio
async def test_real_save_restore_no_provider_and_no_overwrite(prepared, tmp_path):
    directory = tmp_path / "independent"
    result = await preparation.save(directory, prepared)
    assert result["status"] == "SAVED_READBACK_PASS_NO_CALLS" and result["revision"] == 2
    assert result["protected_file_count"] == 50
    assert {p.name for p in directory.iterdir()} == {"preparation.json", "receipt.json", "result.json", "chapters.sqlite"}
    assert directory.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in directory.iterdir())
    digests = {p.name: preparation.parent.sha(p) for p in directory.iterdir()}
    assert preparation.verify_saved(directory) == result
    with pytest.raises(FileExistsError):
        await preparation.save(directory, prepared)
    store = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True)
    with pytest.raises(ValueError, match="PROVIDER_REQUIRED"):
        await ChapterRuntime(store).execute(project_id=preparation.parent.PROJECT, run_id=preparation.parent.RUN,
            source_sha256=prepared[2]["summary"]["source_sha256"], expected_revision=2,
            request_id="must-not-claim", action="continue")
    assert {p.name: preparation.parent.sha(p) for p in directory.iterdir()} == digests


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["human", "paid", "request", "decision", "guard", "profile", "checkpoint"])
async def test_forged_export_is_rejected_before_creating_files(prepared, tmp_path, field):
    changed = deepcopy(prepared)
    packet = changed[2]
    if field == "human":
        packet["summary"]["human_signoff"] = True
    elif field == "paid":
        packet["summary"]["paid_execution_authorized"] = True
    elif field == "request":
        packet["attribution_previews"]["requests"][0]["messages"][1]["content"] += "答案"
    elif field == "decision":
        packet["decision"]["reason"] = "未经复核的变更"
    elif field == "guard":
        packet["summary"]["protected_sha256"].clear()
    elif field == "profile":
        packet["profile_audit"]["generation_profile_approved"] = True
    else:
        changed = (changed[1], changed[1], packet)
    directory = tmp_path / "forged"
    with pytest.raises(ValueError, match="ATTRIBUTION_EXPORT_BINDING_CHANGED"):
        await preparation.save(directory, changed)
    assert not directory.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["permission", "extra", "preparation", "result", "receipt_bool", "database"])
async def test_readback_rejects_tampering_even_with_rehashed_outer_receipt(prepared, tmp_path, change):
    directory = tmp_path / "readback"
    await preparation.save(directory, prepared)
    if change == "permission":
        directory.chmod(0o755)
    elif change == "extra":
        (directory / "unreviewed.json").write_text("{}", encoding="utf-8")
    else:
        receipt = preparation.parent.read(directory / "receipt.json")
        if change == "preparation":
            path = directory / "preparation.json"
            value = preparation.parent.read(path)
            value["profile_audit"]["generation_profile_approved"] = True
            path.write_text(json.dumps(value), encoding="utf-8")
        elif change == "result":
            path = directory / "result.json"
            value = preparation.parent.read(path)
            value["snapshot"]["publication_allowed"] = True
            path.write_text(json.dumps(value), encoding="utf-8")
        elif change == "database":
            path = directory / "chapters.sqlite"
            store = ChapterCheckpointStore(path)
            store.save(prepared[0], expected_revision=2, request_id="replace-with-original")
        else:
            receipt["model_calls"] = False
        receipt["files_sha256"] = {name: preparation.parent.sha(directory / name)
            for name in ("preparation.json", "result.json", "chapters.sqlite")}
        (directory / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(ValueError, match="ATTRIBUTION_.*(CHANGED|REQUIRED)"):
        preparation.verify_saved(directory)
