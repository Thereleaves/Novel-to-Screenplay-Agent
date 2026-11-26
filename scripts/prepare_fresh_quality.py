"""Prepare exact scoring messages offline, without a provider or synthetic scores.

Diagnostic opinions are deliberately absent from scorer inputs. Existing frozen
runtime code is unchanged. An empty scene is N/A, never a zero/full score.
"""
from __future__ import annotations

import argparse
import asyncio
import json

from packages.agent.chapter_obligation_binding import prepare_obligation_inputs
from packages.agent.dialogue_quality import QualityInput, assess_dialogue
from packages.agent.human_dialogue_review import digest
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_presentation_reference_diagnostic as trial

OUTPUT = trial.ROOT / "data/real_acceptance/fresh-quality-inputs-20261125"


class CaptureComplete(Exception):
    pass


class MessageCapture:
    """Not an LLM: stop before generating a response, including a mock response."""

    def __init__(self):
        self.request = None

    async def generate_json(self, **kwargs):
        if self.request is not None:
            raise ValueError("ONE_CAPTURE_REQUIRED")
        self.request = {k: kwargs[k] for k in ("stage", "model_tier", "prompt_version", "messages")}
        self.request["response_schema"] = kwargs["response_model"].model_json_schema()
        raise CaptureComplete


async def prepare(session, revision, rubric):
    source = prepare_obligation_inputs(session, revision)
    rows = []
    for row in source["scenes"]:
        item = {k: row[k] for k in ("screenplay_scene_id", "source_scene_id", "input_sha256")}
        if row["input"] is None:
            rows.append({**item, "status": "NOT_APPLICABLE_NO_DIALOGUE", "request": None,
                         "request_sha256": None, "line_count": 0})
            continue
        capture = MessageCapture()
        try:
            await assess_dialogue(capture, QualityInput.model_validate(row["input"]), rubric=rubric)
        except CaptureComplete:
            pass
        if capture.request is None:
            raise ValueError("SCORING_MESSAGE_CAPTURE_REQUIRED")
        rows.append({**item, "status": "PREPARED_NOT_SCORED", "request": capture.request,
                     "request_sha256": digest(capture.request), "line_count": len(row["input"]["lines"]),
                     "message_chars": sum(len(m["content"]) for m in capture.request["messages"])})
    content = {"kind": "FRESH_QUALITY_INPUTS_V1", "binding": source["binding"],
               "rubric": rubric, "rubric_sha256": digest(rubric), "scenes": rows,
               "model_calls": 0, "scores": None, "decision": "KEEP_ORIGINAL",
               "diagnostic_opinions_in_scoring_messages": False,
               "automatic_publication_allowed": False, "semantic_fidelity_certified": False,
               "status": "PREPARED_NOT_SCORED"}
    # Isolate mutable caller-owned rubric and guarantee JSON serializability.
    return json.loads(json.dumps({**content, "manifest_sha256": digest(content)}, ensure_ascii=False))


async def verify(session, revision, rubric, manifest):
    current = await prepare(session, revision, rubric)
    if current != manifest or digest(current) != digest(manifest):
        raise ValueError("QUALITY_PREPARATION_BINDING_MISMATCH")
    return {"status": "VERIFIED_NOT_SCORED", "model_calls": 0,
            "manifest_sha256": current["manifest_sha256"],
            "scored_scenes": 0, "prepared_scenes": sum(r["request"] is not None for r in current["scenes"]),
            "no_dialogue_scenes": sum(r["request"] is None for r in current["scenes"]),
            "line_count": sum(r["line_count"] for r in current["scenes"])}


async def execute(*, export=False):
    trial.replay()  # Reject historical code/evidence/checkpoint drift first.
    binding = trial.read(trial.OUTPUT / "result.json")["report"]["binding"]
    store = ChapterCheckpointStore(trial.DIRECTORY / "chapters.sqlite", read_only=True)

    def load():
        return store.load(project_id=binding["project_id"], run_id=binding["run_id"],
                          expected_source_sha256=binding["source_sha256"])

    rubric = trial.read(trial.ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json")
    manifest = await prepare(*load(), rubric)
    result = await verify(*load(), rubric, manifest)
    if export:
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        trial.write_private(OUTPUT / "inputs.json", manifest)
    return {**result, "writes": export}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(execute(export=args.export)), ensure_ascii=False))


if __name__ == "__main__":
    main()
