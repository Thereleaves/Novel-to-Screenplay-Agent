from scripts.evaluate_capacity_candidate import evaluate


def candidate(text, transformation="QUOTE"):
    return {"outcome": "READY_CANDIDATE", "candidate": {
        "screenplay": {"scenes": [{"blocks": [{"id": "b", "text": text, "block_type": "ACTION",
            "transformation_type": transformation, "source_span_ids": ["s"]},
            {"id": "d", "text": "等一下。", "block_type": "DIALOGUE", "speaker_id": "c"}]}]},
        "rolebooks": [], "validation": {"passed": True, "issues": []}}}


def test_exact_marker_and_dialogue_checks():
    result = evaluate('苏晚核对第1室第1项登记。\n林澈说：“等一下。”',
                      candidate("苏晚核对第1室第1项登记。"), [{"id": "c", "canonical_name": "林澈"}])
    assert result["status"] == "PASS_SYNTHETIC_CHECKS"
    assert not result["non_exact_narrative_paragraphs"]
    assert not result["published"]


def test_compression_missing_literals_is_review_not_silent_pass_or_failure():
    result = evaluate('苏晚核对第1室第1项登记。\n苏晚核对第1室第2项登记。\n林澈说：“等一下。”',
                      candidate("苏晚核对第1室第1至第2项登记。", "COMPRESS"),
                      [{"id": "c", "canonical_name": "林澈"}])
    assert result["status"] == "REVIEW_REQUIRED"
    assert len(result["missing_registration_markers"]) == 2
    assert len(result["compression_blocks_for_review"]) == 1
    assert result["dialogue_order_text_speakers_match"]


def test_wrong_speaker_does_not_pass_and_failed_output_is_not_exported():
    assert evaluate('林澈说：“等一下。”', candidate(""),
                    [{"id": "c", "canonical_name": "苏晚"}])["status"] == "REVIEW_REQUIRED"
    assert evaluate("source", None, []) == {"status": "NO_COMPLETE_CANDIDATE", "published": False}
    assert evaluate("source", {"outcome": "FAILED", "candidate": None}, [])["status"] == "NO_COMPLETE_CANDIDATE"
