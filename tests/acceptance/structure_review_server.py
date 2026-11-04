"""Isolated loopback browser harness; all semantic outputs are TEST-ONLY fake."""
from __future__ import annotations

import json
import os
from pathlib import Path


def main():
    workdir = Path(os.environ["STRUCTURE_REVIEW_TEST_DIR"]).resolve()
    if (workdir / "app.db").exists():
        raise RuntimeError("Fresh test directory required")
    os.environ["DATABASE_URL"] = f"sqlite:///{workdir / 'app.db'}"
    os.environ["PROJECT_DATA_DIR"] = str(workdir / "projects")
    import uvicorn

    from apps.api import main as api
    from apps.api import single_scene_runner

    calls = []

    class FakeProvider:
        async def generate_json(self, **kwargs):
            stage = kwargs["stage"]
            calls.append(stage)
            payload = json.loads(kwargs["messages"][-1]["content"])
            spans = payload["source_spans"]
            ids = [s["id"] for s in spans]
            if stage == "EXTRACT_STRUCTURE":
                alias = any("掌柜" in s["normalized_text"] for s in spans)
                characters = [{"mention": "林澈", "aliases": ["掌柜"] if alias else [],
                    "confidence": 0.99 if alias else 0.3, "evidence_span_ids": ids}]
                if alias:
                    characters.append({"mention": "苏晚", "aliases": ["掌柜"],
                                       "confidence": 0.99, "evidence_span_ids": ids})
                result = {"characters": characters, "scenes": [{
                    "start_span_id": ids[0], "end_span_id": ids[-1], "location": "巷口",
                    "time_of_day": "NIGHT", "summary": "相遇", "confidence": 0.99,
                    "cast_mentions": ["掌柜" if alias else "林澈"], "evidence_span_ids": ids}]}
            elif stage == "ATTRIBUTE_DIALOGUE":
                result = {"lines": [{"text": "你来了。", "span_ids": ids,
                    "speaker_id": payload["cast"][0]["character_id"], "speaker_type": "CHARACTER",
                    "evidence_level": "E1", "confidence": 0.99, "reasoning": "TEST_ONLY"}]}
            elif stage == "ADAPT_SCENE":
                result = {"source_scene_id": payload["scene"]["scene_id"], "blocks": [{
                    "block_type": "SCENE_HEADING", "text": "EXT. 巷口 - NIGHT",
                    "source_span_ids": ids, "transformation_type": "PARAPHRASE"}, *[{
                    "block_type": "DIALOGUE", "line_id": line["line_id"],
                    "speaker_id": line["speaker_id"], "text": line["text"],
                    "confidence": line["confidence"], "source_span_ids": line["source_span_ids"],
                    "transformation_type": "QUOTE"} for line in payload["dialogues"]]]}
            else:
                raise AssertionError(f"unexpected task {stage}")
            return kwargs["response_model"].model_validate(result)

    single_scene_runner._default_provider_factory = FakeProvider

    @api.app.get("/api/_structure_review_test/calls")
    def counts():
        return {"provider": "TEST_ONLY_FAKE", "calls": calls}

    uvicorn.run(api.app, host="127.0.0.1", port=18000, log_level="warning")


if __name__ == "__main__":
    main()
