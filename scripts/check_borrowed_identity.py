"""Longer, previously authored story variant: fixed identity/attribution oracle.

Not a blind sample, metadata approval, generation test or semantic certificate.
"""
import json
import re

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text, split_paragraphs
from scripts.check_last_ferry import ROOT

SOURCE = ROOT / "notes/fixtures/original/borrowed_light_20261111.txt"
ORACLE = SOURCE.with_suffix(".expected.json")
PROJECT = "borrowed-identity"
RUN = "run:borrowed-identity:20261115"
NAMES = {"许宁": "许宁", "周岑": "周岑", "陈岳": "陈岳", "老陈": "陈岳"}


def inputs():
    original = split_paragraphs(SOURCE.read_text("utf-8"))
    if len(original) != 60:
        raise ValueError("FROZEN_SOURCE_CHANGED")
    paragraphs, positions = [], {}
    for index, paragraph in enumerate(original):
        if index in {21, 48}:
            paragraphs.append({21: "第二章 空白的记录", 48: "第三章 灯与铁盒"}[index])
        positions[index] = len(paragraphs)
        if index == 1:
            paragraph += "周岑一直把陈岳称作老陈，许宁也知道老陈和陈岳是同一个人。"
        if index >= 21:
            paragraph = paragraph.replace("陈岳", "老陈")
        paragraphs.append(paragraph)
    doc = parse_text("\n\n".join(paragraphs), filename="borrowed_identity_20261115.txt")
    if [s.normalized_text for s in doc.spans] != paragraphs:
        raise ValueError("PARSER_ORACLE_MISMATCH")
    expected = []
    for row in json.loads(ORACLE.read_text("utf-8"))["dialogues"]:
        span = doc.spans[positions[row["paragraph"]]]
        text = row["text"].replace("陈岳", "老陈") if row["paragraph"] >= 21 else row["text"]
        mention = "老陈" if row["speaker"] == "陈岳" and row["paragraph"] >= 21 else row["speaker"]
        cue = span.normalized_text.split("“", 1)[0]
        if not cue.startswith(mention) or span.normalized_text != cue + f"“{text}”":
            raise ValueError("SOURCE_DIALOGUE_ORACLE_MISMATCH")
        expected.append({"speaker": row["speaker"], "text": text, "cue": cue, "spans": [span.id]})
    quoted = [(s.id, q) for s in doc.spans for q in re.findall(r"“([^”]+)”", s.normalized_text)]
    if quoted != [(d["spans"][0], d["text"]) for d in expected]:
        raise ValueError("QUOTE_COVERAGE_MISMATCH")
    session = ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=f"experimental-source:{doc.source_hash}"), max_chapter_chars=4000,
        split_long_chapters=True)
    return session, expected


def review(snapshot, expected):
    candidate = snapshot.get("candidate")
    if (snapshot["status"] != "WAITING_REVIEW" or not candidate or snapshot.get("error")
            or candidate["pending_review_ids"] or candidate["structure_review_snapshot"]):
        raise ValueError("UNRESOLVED_REVIEW")
    story = candidate["story_structure"]
    index = snapshot["analysis_units"]["current_unit_index"]
    unit = snapshot["analysis_units"]["units"][index]
    identities = {}
    for char in story["characters"]:
        name = char["canonical_name"]
        if name not in NAMES or char["id"] in identities or NAMES[name] in identities.values():
            raise ValueError("UNKNOWN_OR_DUPLICATE_IDENTITY")
        if any(NAMES.get(alias) != NAMES[name] for alias in char["aliases"]):
            raise ValueError("UNSUPPORTED_ALIAS")
        identities[char["id"]] = NAMES[name]
    if set(identities.values()) != set(NAMES.values()):
        raise ValueError("CHARACTER_SET_MISMATCH")
    scenes = story["scenes"]
    if (not scenes or len({s["id"] for s in scenes}) != len(scenes)
            or [sid for s in scenes for sid in s["source_span_ids"]] != unit["source_span_ids"]):
        raise ValueError("SCENE_COVERAGE_MISMATCH")
    by_scene = {s["id"]: s for s in scenes}
    for scene in scenes:
        if not set(scene["cast_ids"]) <= set(identities):
            raise ValueError("UNKNOWN_CAST")
    for line in story["dialogues"]:
        scene = by_scene.get(line["scene_id"])
        if (not scene or line["speaker_type"] != "CHARACTER" or line["review_status"] == "PENDING"
                or line["speaker_id"] not in scene["cast_ids"]
                or not set(line["source_span_ids"]) <= set(scene["source_span_ids"])):
            raise ValueError("INVALID_DIALOGUE_BINDING")
    actual = [{"speaker": identities.get(d["speaker_id"]), "text": d["text"],
        "cue": d["cue_before"], "spans": d["source_span_ids"]} for d in story["dialogues"]]
    wanted = [d for d in expected if d["spans"][0] in unit["source_span_ids"]]
    if actual != wanted:
        raise ValueError("ATTRIBUTION_MISMATCH")
    prior = snapshot["accepted_structure"]["characters"]
    old = {NAMES.get(c["canonical_name"]): c["id"] for c in prior}
    if (index and (set(old) != set(NAMES.values()) or len(prior) != 3)) or (not index and prior):
        raise ValueError("PRIOR_REGISTRY_MISMATCH")
    return {"status": "PASS_IDENTITY_ATTRIBUTION_AND_SOURCE_COVERAGE_ONLY", "unit": index,
        "dialogues_checked": len(wanted), "local_identities": identities,
        "decisions": {local: old.get(person) for local, person in identities.items()},
        "metadata": [{"id": s["id"], "location": s["location"], "time_of_day": s["time_of_day"]} for s in scenes],
        "metadata_status": "OBSERVED_NOT_APPROVED", "semantic_approval": False,
        "reviewer": "A-engineering-not-human", "publication_allowed": False}
