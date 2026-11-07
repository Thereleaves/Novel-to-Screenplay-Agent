import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from apps.api.chapter_experiment import ImportText
from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from scripts.check_capacity_ladder import TIERS, inspect_tier, source_for
from scripts.check_capacity_model import check_first_chapter


@pytest.mark.parametrize("tier", list(TIERS))
def test_ladder_preserves_complete_chapters_and_is_deterministic(tier):
    source = source_for(tier)
    assert source_for(tier) == source
    doc = parse_text(source, filename=f"capacity-{tier}.txt")
    plan = inspect_tier(tier)
    assert plan["chapters"] == TIERS[tier][0]
    assert len({span.original_text for span in doc.spans}) < len(doc.spans)  # Explicit repeated dialogue.
    assert plan["experimental_chapter_chars"] == [len("\n\n".join(
        span.normalized_text for span in doc.spans if span.chapter_index == index))
        for index in range(TIERS[tier][0])]
    assert max(plan["experimental_chapter_chars"]) <= 6000
    assert plan["provider_calls"] == 0 and not plan["model_capacity_verified"]
    assert plan["experiment_validation"] == "PASS"
    if tier == "large":
        assert plan["chars"] > 30000
        assert "UPLOAD_HANZI_LIMIT" in plan["current_runtime_blockers"]


def test_large_single_chapter_rejected_without_truncation():
    doc = parse_text("第1章 超长\n\n" + "长" * 6001)
    before = doc.model_dump()
    with pytest.raises(ValueError, match="CHAPTER_TOO_LARGE"):
        ChapterAnalysisSession(doc.spans, state=AgentState(project_id="p", run_id="r", source_artifact_id="s"))
    assert doc.model_dump() == before
    with pytest.raises(ValueError):
        ImportText(request_id="too-large", text="长" * 200001)


def test_dialogue_oracle_checks_speakers_order_and_text_but_does_not_approve():
    source = source_for("small")
    quoted = re.findall(r"“([^”]+)”", source.split("\n\n第2章", 1)[0])
    story = {"characters": [{"id": "a", "canonical_name": "林澈"}, {"id": "b", "canonical_name": "苏晚"}],
             "dialogues": [{"speaker_id": speaker, "text": text} for speaker, text in zip("abba", quoted, strict=True)]}
    snapshot = {"candidate": {"story_structure": story, "pending_review_ids": ["pending"]}}
    assert check_first_chapter(snapshot, source)["status"] == "PASS_DIALOGUE_ORACLE"
    assert check_first_chapter(snapshot, source)["pending_review_ids"] == ["pending"]
    story["dialogues"][0]["speaker_id"] = "b"
    assert check_first_chapter(snapshot, source)["status"] == "FAIL_DIALOGUE_ORACLE"
    assert check_first_chapter({"candidate": None}, source)["status"] == "NOT_READY"


@pytest.mark.parametrize("script", ["check_capacity_ladder.py", "check_capacity_model.py"])
def test_capacity_cli_defaults_to_no_files_or_model(tmp_path, script):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.pop("DEEPSEEK_API_KEY", None)
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, str(root / "scripts" / script)], cwd=tmp_path,
                            env=env, capture_output=True, text=True, timeout=15, check=False)
    assert result.returncode == 0
    assert not list(tmp_path.iterdir())
