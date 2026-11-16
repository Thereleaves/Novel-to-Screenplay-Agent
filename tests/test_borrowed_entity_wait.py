import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from scripts.check_borrowed_identity import inputs


@pytest.mark.asyncio
async def test_valid_identity_uncertainty_persists_and_blocks_attribution_and_acceptance():
    session, _ = inputs()
    unit = session.snapshot()["analysis_units"]["units"][0]
    spans = unit["source_span_ids"]

    class StructureOnly:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            assert kwargs["stage"] == "EXTRACT_STRUCTURE"
            return kwargs["response_model"].model_validate({
                "schema_version": "0.1",
                "characters": [{"mention": name, "aliases": ["老陈"] if name == "陈岳" else [],
                    "confidence": 0.95, "evidence_span_ids": [spans[1]]}
                    for name in ["许宁", "周岑", "陈岳"]],
                "scenes": [{"start_span_id": spans[0], "end_span_id": spans[-1],
                    "location": "旧剧院前厅", "time_of_day": "DUSK", "summary": "Test fixture",
                    "beats": [], "cast_mentions": ["许宁", "周岑", "陈岳"],
                    "confidence": 0.95, "evidence_span_ids": [spans[1]]}],
                "unresolved": [{"kind": "ENTITY_UNSURE", "mention": "陈岳", "candidates": [],
                    "span_ids": [spans[1]], "reason": "Identity needs explicit evidence review"}]})

    provider = StructureOnly()
    snapshot = await session.analyze_next(provider)
    assert provider.calls == 1
    assert snapshot["status"] == "WAITING_REVIEW" and snapshot["error"] is None
    restored = ChapterAnalysisSession.from_checkpoint(session.checkpoint())
    assert restored.snapshot() == snapshot
    fingerprint = snapshot["fingerprint"]
    issue = snapshot["candidate"]["pending_review_ids"][0]
    with pytest.raises(ValueError, match="resolve alias/entity conflicts"):
        restored.review_structure(expected_fingerprint=fingerprint, review_id=issue)
    with pytest.raises(ValueError, match="STRUCTURE_NOT_READY"):
        await restored.continue_current(provider, expected_fingerprint=fingerprint)
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        restored.accept_current({}, expected_fingerprint=fingerprint)
    assert provider.calls == 1
    assert restored.snapshot() == snapshot
