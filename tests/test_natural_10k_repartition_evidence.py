"""Real saved response, free-only draft; never releases the stopped run."""
import os
from copy import deepcopy

import pytest

from packages.agent.scene_partition_review import replay_scene_partition
from packages.agent.structure_review import StructureReviewSnapshot
from packages.infra.llm import DeepSeekProvider
from scripts import review_natural_10k_partition as draft

pytestmark = pytest.mark.skipif(os.environ.get("NATURAL_10K_STRUCTURE_PROBE_EVIDENCE") != "1",
                               reason="private saved structure probe opt-in")


@pytest.fixture
def packet(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("REPARTITION_DRAFT_MUST_NOT_CONSTRUCT_PROVIDER")
    monkeypatch.setattr(DeepSeekProvider, "__init__", forbidden)
    result = draft.build_draft()
    yield result
    draft.check_guards(result["summary"]["protected_sha256"])


def test_real_draft_exact_coverage_no_heading_only_scene_no_signoff(packet):
    summary = packet["summary"]
    assert summary["draft_ranges"] == [[0, 4], [5, 5], [6, 7], [8, 10], [11, 14], [15, 15], [16, 18]]
    assert summary["original_scene_ranges"] == [[0, 17], [18, 18]]
    assert summary["draft_confidences"] == [0.85] * 6 + [0.6]
    assert summary["source_paragraphs"] == 19
    assert summary["provider_calls"] == summary["new_accounted_micro_cny"] == summary["accepted_units"] == 0
    assert summary["accounted_micro_cny"] == 5790336
    assert summary["gate"] == "OTHER_STRUCTURE_REVIEW_REQUIRED"
    assert summary["pending_review_ids"] == ["scene:natural-guduzhe-structure-probe:0007"]
    assert not any(summary[k] for k in ("human_signoff", "generated", "published"))
    assert packet["decision"]["scene_confirmations"] == []
    before = StructureReviewSnapshot.model_validate(packet["receipt"]["before"])
    after = replay_scene_partition(before, source_spans=before.source_spans, receipt=packet["receipt"])
    assert after.model_dump(mode="json") == packet["draft"]
    assert [sid for scene in after.normalized().structure.scenes for sid in scene.source_span_ids] == [s.id for s in before.source_spans]
    assert after.raw.characters == before.raw.characters and after.raw.unresolved == before.raw.unresolved
    assert after.raw.scenes[0].cast_mentions == after.raw.scenes[2].cast_mentions == after.raw.scenes[5].cast_mentions == []
    assert after.raw.scenes[1].cast_mentions == ["连殳的祖母"]
    assert "传说" in after.raw.scenes[3].summary
    assert "窥探者来报告" in after.raw.scenes[4].summary and "似乎" in after.raw.scenes[4].summary
    assert after.raw.scenes[6].cast_mentions == ["我", "魏连殳"]


def test_export_is_new_private_draft_not_runnable_checkpoint(packet, tmp_path):
    output = tmp_path / "draft"
    draft.export_draft(packet, output)
    assert output.stat().st_mode & 0o777 == 0o700
    assert {p.name for p in output.iterdir()} == {"summary.json", "decision.json", "receipt.json", "draft.json"}
    for key in packet:
        path = output / f"{key}.json"
        assert path.stat().st_mode & 0o777 == 0o600
        assert draft.read(path) == packet[key]
    with pytest.raises(FileExistsError):
        draft.export_draft(packet, output)


def test_guard_failure_does_not_create_export_directory(packet, tmp_path):
    changed = deepcopy(packet)
    changed["summary"]["protected_sha256"][draft.REPORT.relative_to(draft.ROOT).as_posix()] = "0" * 64
    output = tmp_path / "must-not-exist"
    with pytest.raises(ValueError, match="PARENT_EVIDENCE_CHANGED"):
        draft.export_draft(changed, output)
    assert not output.exists()


def test_source_draft_is_not_generic_automatic_partition_rule(packet):
    review = StructureReviewSnapshot.model_validate(packet["receipt"]["before"])
    review.source_spans = review.source_spans[:-1]
    with pytest.raises(ValueError, match="EXPECTED_FIRST_UNIT_REQUIRED"):
        draft.decision_for(review)


def test_forged_approval_cannot_be_exported_as_the_bound_draft(packet, tmp_path):
    changed = deepcopy(packet)
    changed["summary"]["human_signoff"] = True
    output = tmp_path / "forged"
    with pytest.raises(ValueError, match="DRAFT_BINDING_CHANGED"):
        draft.export_draft(changed, output)
    assert not output.exists()
