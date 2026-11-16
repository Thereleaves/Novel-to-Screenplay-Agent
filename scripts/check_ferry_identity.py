"""Fixed, source-bound identity regression; not general semantic approval."""
import json
import re

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from scripts.check_last_ferry import FIXTURE

PROJECT = "ferry-identity"
RUN = "run:ferry-identity:20261115"
NAMES = {"林舟": "林舟", "顾岚": "顾岚", "陈叔": "陈叔", "老陈": "陈叔", "孟遥": "孟遥"}


def fresh_session():
    fixture = json.loads(FIXTURE.read_text("utf-8"))
    paragraphs = list(fixture["paragraphs"])
    paragraphs[0] += "陈叔姓陈，同事也叫他老陈；这两个称呼指的是同一个检票员。"
    paragraphs[8:] = [p.replace("陈叔", "老陈") for p in paragraphs[8:]]
    source = []
    for index, title in enumerate(["第一章 旧时刻", "第二章 未播完", "第三章 留白"]):
        source.extend([title, *paragraphs[index * 8:(index + 1) * 8]])
    doc = parse_text("\n\n".join(source), filename="ferry_identity_20261115.txt")
    return ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=f"experimental-source:{doc.source_hash}"),
        max_chapter_chars=2000, split_long_chapters=True)


def review(snapshot, spans, *, with_dialogue):
    """Return explicit A-engineering identity decisions only after fixed checks.

    Unknown names, duplicate local identities, pending reviews and non-exact
    attribution stop. REUSE does not silently add aliases to the global profile.
    """
    candidate = snapshot.get("candidate")
    if (snapshot["status"] != "WAITING_REVIEW" or not candidate
            or candidate["pending_review_ids"] or snapshot.get("error")):
        raise ValueError("UNRESOLVED_REVIEW")
    if with_dialogue and candidate["structure_review_snapshot"]:
        raise ValueError("ATTRIBUTION_NOT_READY")
    story = candidate["story_structure"]
    index = snapshot["analysis_units"]["current_unit_index"]
    unit = snapshot["analysis_units"]["units"][index]
    selected = [s for s in spans if s["id"] in unit["source_span_ids"]]
    identities = {}
    for char in story["characters"]:
        name = char["canonical_name"]
        if name not in NAMES or NAMES[name] in identities.values() or char["id"] in identities:
            raise ValueError("UNKNOWN_OR_DUPLICATE_IDENTITY")
        if any(NAMES.get(alias) != NAMES[name] for alias in char.get("aliases", [])):
            raise ValueError("UNSUPPORTED_ALIAS")
        identities[char["id"]] = NAMES[name]
    if set(identities.values()) != set(NAMES.values()):
        raise ValueError("CHARACTER_SET_MISMATCH")
    scenes = story["scenes"]
    if len(scenes) != 1 or scenes[0]["source_span_ids"] != unit["source_span_ids"]:
        raise ValueError("SCENE_COVERAGE_MISMATCH")
    fixture_scene = json.loads(FIXTURE.read_text("utf-8"))["scenes"][index]
    if (scenes[0]["location"] != fixture_scene["location"]
            or scenes[0]["time_of_day"] != fixture_scene["time_of_day"]
            or set(scenes[0]["cast_ids"]) != set(identities)):
        raise ValueError("SCENE_METADATA_REVIEW_REQUIRED")
    expected = []
    for span in selected:
        text = span["normalized_text"]
        match = re.fullmatch(r"(林舟|顾岚|陈叔|老陈|孟遥)对(林舟|顾岚|陈叔|老陈|孟遥)说：“([^”]+)”", text)
        if match:
            speaker, recipient, line = match.groups()
            expected.append({"speaker": NAMES[speaker], "text": line,
                "cue": f"{speaker}对{recipient}说：", "spans": [span["id"]]})
        elif "“" in text or "”" in text:
            raise ValueError("UNCOVERED_SOURCE_QUOTE")
    if len(expected) != 4:
        raise ValueError("FIXTURE_QUOTE_COUNT_CHANGED")
    if with_dialogue:
        actual = [{"speaker": identities.get(d["speaker_id"]), "text": d["text"],
            "cue": d["cue_before"], "spans": d["source_span_ids"]} for d in story["dialogues"]]
        if actual != expected or any(d["scene_id"] != scenes[0]["id"] for d in story["dialogues"]):
            raise ValueError("ATTRIBUTION_MISMATCH")
    prior = snapshot["accepted_structure"]["characters"]
    old = {NAMES.get(c["canonical_name"]): c["id"] for c in prior}
    if (index and (set(old) != set(NAMES.values()) or len(prior) != 4)) or (not index and prior):
        raise ValueError("PRIOR_REGISTRY_MISMATCH")
    return {"status": "PASS_FIXED_ORACLE_ONLY", "unit": index, "with_dialogue": with_dialogue,
        "expected_dialogues": expected, "local_identity_map": identities,
        "decisions": {local: old.get(person) for local, person in identities.items()},
        "reviewer": "A-engineering-not-human", "semantic_approval": False}
