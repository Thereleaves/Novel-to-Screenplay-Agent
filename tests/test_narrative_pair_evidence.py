import hashlib
import json
import os
from pathlib import Path

import pytest


@pytest.mark.skipif(os.environ.get("NATURAL_10K_EVIDENCE") != "1", reason="private real evidence opt-in")
def test_saved_pair_does_not_prove_rendering_improvement():
    root = Path("data/real_acceptance/guduzhe-paragraph19-pair-20261126")
    source = json.loads((root / "plan.json").read_text())["source"][0]["normalized_text"]
    hashes = {"baseline": "3557bb87976fba7be6450467fda864d317269abf3c32d638c8581892d17a808e",
              "annotated": "0e7c5d944be47a933f0ebde459a36b67124735db6e3b926d75143138d7bb99ee"}
    for arm, expected in hashes.items():
        raw = (root / f"result-{arm}.json").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected
        result = json.loads(raw)
        assert result["task_status"] == "SUCCEEDED" and result["logical_calls"] == 1
        blocks = result["screenplay_scene"]["blocks"][1:]
        assert "".join(b["text"] for b in blocks) == source
        assert all(b["block_type"] == "ACTION" and b["transformation_type"] == "QUOTE" for b in blocks)
        assert blocks[0]["text"].startswith("我们第三次相见")


@pytest.mark.skipif(os.environ.get("NATURAL_10K_EVIDENCE") != "1", reason="private real evidence opt-in")
def test_saved_unlabeled_outputs_fail_new_opt_in_presentation():
    from packages.agent.narrative_presentation import validate_presentation
    from packages.agent.screenplay_content import ScreenplayContentError
    from packages.domain import ScreenplayScene

    root = Path("data/real_acceptance/guduzhe-paragraph19-pair-20261126")
    plan = json.loads((root / "plan.json").read_text())
    for arm in ("baseline", "annotated"):
        output = ScreenplayScene.model_validate(json.loads(
            (root / f"result-{arm}.json").read_text())["screenplay_scene"])
        with pytest.raises(ScreenplayContentError, match="NARRATIVE_PRESENTATION"):
            validate_presentation(output, {"review": plan["review"]})
