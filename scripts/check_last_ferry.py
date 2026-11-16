"""Offline, source-bound fixture and event checks for one authored story.

Structure is explicit A engineering input, not a tested analysis output or human
approval. Literal event matches support review, never certify semantic fidelity.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.state import AgentState
from packages.domain import Character, DialogueLine, Scene, StoryStructure
from packages.infra.parsing import parse_text

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "notes/fixtures/original/last_ferry_20261115.json"
PROJECT = "last-ferry"
RUN = "run:last-ferry:20261115"
STRUCTURE_ID = "experimental-structure:last-ferry:reviewed-v1"


def inputs(fixture=None):
    fixture = fixture if fixture is not None else json.loads(FIXTURE.read_text())
    paragraphs = fixture["paragraphs"]
    doc = parse_text("\n\n".join(paragraphs), filename="last_ferry_20261115.txt")
    spans = doc.spans
    if [s.normalized_text for s in spans] != paragraphs:
        raise ValueError("FIXTURE_PARSE_CHANGED")
    chars = [Character(id=f"char:{PROJECT}:{i:04d}", canonical_name=name)
             for i, name in enumerate(fixture["characters"], 1)]
    names = {c.canonical_name: c.id for c in chars}
    if len(names) != len(chars):
        raise ValueError("DUPLICATE_CHARACTER")
    scenes, lines, covered = [], [], []
    for number, row in enumerate(fixture["scenes"], 1):
        indices = list(range(row["first"], row["last"] + 1))
        covered.extend(indices)
        scene = Scene(id=f"scene:{PROJECT}:{number:04d}", chapter_id=f"chapter:{PROJECT}:0001",
            source_span_ids=[spans[i].id for i in indices], cast_ids=list(names.values()),
            location=row["location"], time_of_day=row["time_of_day"],
            summary="按原文保留人物行动、对话与未确定事实。", confidence=1)
        scenes.append(scene)
        for line in fixture["dialogues"]:
            p = line["paragraph"]
            if p not in indices:
                continue
            cue = f"{line['speaker']}对{line['recipient']}说："
            if line["recipient"] not in names or paragraphs[p] != cue + "“" + line["text"] + "”":
                raise ValueError("DIALOGUE_ORACLE_SOURCE_MISMATCH")
            lines.append(DialogueLine(id=f"line:{scene.id}:{len(lines)+1:04d}", scene_id=scene.id,
                speaker_id=names[line["speaker"]], speaker_type="CHARACTER", text=line["text"],
                cue_before=cue, source_span_ids=[spans[p].id], evidence_level="E1", confidence=1,
                review_status="APPROVED"))
    if covered != list(range(len(spans))):
        raise ValueError("SCENE_PARTITION_MISMATCH")
    quotes = [(i, q) for i, p in enumerate(paragraphs) for q in re.findall(r"“([^”]+)”", p)]
    if quotes != [(row["paragraph"], row["text"]) for row in fixture["dialogues"]]:
        raise ValueError("DIALOGUE_ORACLE_INCOMPLETE")
    events = {row["id"]: row for row in fixture["events"]}
    if len(events) != len(fixture["events"]):
        raise ValueError("DUPLICATE_EVENT")
    for event in events.values():
        if not event["literal"] or paragraphs[event["paragraph"]].count(event["literal"]) != 1:
            raise ValueError("EVENT_ORACLE_SOURCE_MISMATCH")
    for left, right in fixture["event_order"]:
        a, b = events[left], events[right]
        ap = (a["paragraph"], paragraphs[a["paragraph"]].index(a["literal"]))
        bp = (b["paragraph"], paragraphs[b["paragraph"]].index(b["literal"]))
        if ap >= bp:
            raise ValueError("EVENT_ORDER_SOURCE_MISMATCH")
    structure = StoryStructure(characters=chars, scenes=scenes, dialogues=lines)
    state = AgentState(project_id=PROJECT, run_id=RUN,
                       source_artifact_id=f"experimental-source:{doc.source_hash}",
                       structure_artifact_id=STRUCTURE_ID, phase="ADAPT", lifecycle_status="PENDING")
    return fixture, spans, structure, state


def event_audit(fixture, spans, candidate):
    if not candidate:
        return {"status": "NO_COMPLETE_CANDIDATE", "semantic_approval": False}
    blocks = [b for scene in candidate["screenplay"]["scenes"] for b in scene["blocks"]
              if b["block_type"] != "SCENE_HEADING"]
    positions, rows = {}, []
    for event in fixture["events"]:
        sid = spans[event["paragraph"]].id
        matches = [(i, m.start()) for i, b in enumerate(blocks) if b["source_span_ids"] == [sid]
                   for m in re.finditer(re.escape(event["literal"]), b["text"])]
        if len(matches) == 1:
            positions[event["id"]] = matches[0]
        rows.append({"id": event["id"], "source_span_id": sid, "literal_matches": len(matches),
                     "status": "LITERAL_ANCHOR_PRESENT" if len(matches) == 1 else "REVIEW_REQUIRED"})
    order = [{"before": a, "after": b, "status":
              "LITERAL_ORDER_PRESENT" if a in positions and b in positions and positions[a] < positions[b]
              else "REVIEW_REQUIRED"} for a, b in fixture["event_order"]]
    passed = len(positions) == len(rows) and all(r["status"] == "LITERAL_ORDER_PRESENT" for r in order)
    return {"status": "PASS_LITERAL_EVENTS_ONLY" if passed else "REVIEW_REQUIRED",
            "semantic_approval": False, "events": rows, "order": order,
            "scope": "Source-bound literal anchors only; paraphrase/split blocks need review. Does not rule out contradictory additions elsewhere."}


if __name__ == "__main__":
    f, spans, story, _ = inputs()
    print(json.dumps({"status": "OFFLINE_FIXTURE_VALID", "characters": sum(len(s.normalized_text) for s in spans),
        "paragraphs": len(spans), "people": len(story.characters), "scenes": len(story.scenes),
        "dialogues": len(story.dialogues), "events": len(f["events"]), "model_calls": 0}))
