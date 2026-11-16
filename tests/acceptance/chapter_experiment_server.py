"""Loopback-only browser harness: real HTTP/SQLite, explicitly fake model outputs."""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
from pathlib import Path


async def seed_proposal(directory):
    from packages.agent.chapter_quality import candidate_quality_inputs
    from packages.agent.dialogue_proposal import digest
    from packages.agent.dialogue_wording import RawWordingProposal, WordingPlan, validate_wording
    from packages.agent.proposal_assessment import assess_proposal_pair, proposal_assessment_inputs
    from tests.agent.test_chapter_generation_storage import setup
    from tests.agent.test_multi_scene_execution import Provider
    from tests.test_proposal_assessment import AssessmentProvider

    store, runtime, binding = await setup(directory)
    await runtime.execute(**binding, action="generate", expected_revision=1, request_id="seed-proposal",
                          arguments={"target_format": "short_drama"}, provider=Provider())
    session, revision = store.load(project_id=binding["project_id"], run_id=binding["run_id"],
                                  expected_source_sha256=binding["source_sha256"])
    candidate, requests = candidate_quality_inputs(session)
    original = requests[0]
    line = original.lines[0]
    plan = WordingPlan(input_sha256=digest(original.model_dump()), target_line_id=line.line_id,
                       objective="模拟措辞测试，非真实优化", protected_in_order=[line.text])
    proposal = {"binding": {**binding, "revision": revision, "candidate_sha256": digest(candidate)},
        "proposal": validate_wording(original, plan, RawWordingProposal.model_validate({"edits": [
            {"line_id": line.line_id, "before": line.text, "after": "嗯，" + line.text, "reason": "TEST_ONLY"}]}))}
    rubric = json.loads((Path(__file__).resolve().parents[2] / "notes/fixtures/dialogue_quality_rubric_v0.2.json").read_text())
    _, before, after = proposal_assessment_inputs(session, revision, proposal)
    assessment = await assess_proposal_pair(AssessmentProvider([before, after], rubric),
                                            session, revision, proposal, rubric=rubric)
    if os.environ.get("CHAPTER_BROWSER_DECISIONS") == "1":
        from packages.agent.dialogue_quality import RawQualityAssessment, build_quality_report
        for key, request in (("original_report", before), ("proposed_report", after)):
            raw = assessment[key]["assessment"]
            for item in raw["constraints"].values():
                item["result"] = "UNCERTAIN"
                item["reason"] = "Synthetic browser fixture; not a human judgement"
            for item in raw["dimensions"].values():
                item["score"] = 3
            assessment[key] = build_quality_report(RawQualityAssessment.model_validate(raw), request,
                rubric=rubric, prompt_version=assessment[key]["prompt_version"]).model_dump()
    return store, proposal, assessment


async def seed_resume(store):
    from packages.agent.chapter_analysis import ChapterAnalysisSession
    from packages.agent.chapter_runtime import ChapterRuntime
    from packages.agent.state import AgentState
    from tests.agent.test_chapter_analysis import ChapterProvider, spans
    from tests.agent.test_multi_scene_execution import Provider

    class FailedOnce(Provider):
        def scene_resume_identity(self):
            return {"provider": "TEST_ONLY_BROWSER", "version": "v1"}

    session = ChapterAnalysisSession(spans(), state=AgentState(
        project_id="book", run_id="run:resume-browser", source_artifact_id="source:resume-browser"))
    for index in range(2):
        snapshot = await session.analyze_next(ChapterProvider())
        session.accept_current({"char:book:0001": "char:book:0001" if index else None},
                               expected_fingerprint=snapshot["fingerprint"])
    store.save(session, expected_revision=0, request_id="seed-resume")
    binding = {"project_id": "book", "run_id": "run:resume-browser",
               "source_sha256": session.snapshot()["source_sha256"]}
    result = await ChapterRuntime(store).execute(**binding, expected_revision=1, request_id="seed-failure",
        action="generate", arguments={"target_format": "short_drama"}, provider=FailedOnce(fail_at=2))
    assert result["status"] == "FAILED"
    return {**binding, "revision": result["revision"]}


async def seed_identity(store):
    from packages.agent.chapter_analysis import ChapterAnalysisSession
    from packages.agent.state import AgentState
    from packages.domain import SourceSpan
    from tests.agent.test_chapter_analysis import ChapterProvider

    class AliasProvider(ChapterProvider):
        async def generate_json(self, **kwargs):
            result = await super().generate_json(**kwargs)
            raw = result.model_dump()
            if kwargs["stage"] == "EXTRACT_STRUCTURE":
                sid = raw["characters"][0]["evidence_span_ids"][0]
                name = "陈岳" if sid == "src:book:0:0" else "老陈"
                raw["characters"][0]["mention"] = name
                raw["scenes"][0].update(cast_mentions=[name], summary=f"{name}回应")
                if name == "老陈":
                    raw["unresolved"] = [{"kind": "ENTITY_UNSURE", "mention": name,
                        "candidates": [], "span_ids": [sid], "reason": "TEST_ONLY 跨章异名待复核"}]
            else:
                raw["lines"][0]["reasoning"] = "TEST_ONLY 明确说话人"
            return kwargs["response_model"].model_validate(raw)

    source = [SourceSpan(id=f"src:book:{i}:{i}", document_id="book", chapter_index=i,
        paragraph_index=i, original_text=text, normalized_text=text) for i, text in enumerate([
            '陈岳就是老陈。陈岳说：“我记住了。”', '老陈说：“我记住了。”'])]

    session = ChapterAnalysisSession(source, state=AgentState(
        project_id="book", run_id="run:identity-browser", source_artifact_id="source:identity-browser"))
    provider = AliasProvider()
    first = await session.analyze_next(provider)
    session.accept_current({"char:book:0001": None}, expected_fingerprint=first["fingerprint"])
    await session.analyze_next(provider)
    store.save(session, expected_revision=0, request_id="seed-identity")
    return {"project_id": "book", "run_id": session.snapshot()["run_id"],
            "source_sha256": session.snapshot()["source_sha256"]}


def main():
    import uvicorn

    from apps.api.chapter_experiment import create_chapter_experiment_app

    calls = []
    generation_calls = []

    class FakeProvider:
        def scene_resume_identity(self):
            return {"provider": "TEST_ONLY_BROWSER", "version": "v1"}

        async def generate_json(self, **kwargs):
            stage = kwargs["stage"]
            calls.append(stage)
            if stage == "ADAPT_SCENE":
                from tests.agent.test_multi_scene_execution import Provider
                generation_calls.append(json.loads(kwargs["messages"][1]["content"])["scene"]["scene_id"])
                return await Provider().generate_json(**kwargs)
            payload = json.loads(kwargs["messages"][-1]["content"])
            spans = payload["source_spans"]
            ids = [span["id"] for span in spans]
            evidence = next(span["id"] for span in spans if "我记住了" in span["normalized_text"])
            if stage == "EXTRACT_STRUCTURE":
                raw = {"characters": [{"mention": "苏晚", "aliases": [], "confidence": 0.6,
                                        "evidence_span_ids": [evidence]}],
                    "scenes": [{"start_span_id": ids[0], "end_span_id": ids[-1], "location": "书房",
                                "time_of_day": "UNKNOWN" if spans[0]["normalized_text"].startswith("续场") else "DAY",
                                "summary": "苏晚回答", "cast_mentions": ["苏晚"],
                                "confidence": 0.95, "evidence_span_ids": ids}], "unresolved": []}
            elif stage == "ATTRIBUTE_DIALOGUE":
                raw = {"lines": [{"text": "我记住了。", "span_ids": [evidence],
                    "speaker_id": "char:book:0001", "speaker_type": "CHARACTER", "evidence_level": "E1",
                    "confidence": 0.6, "reasoning": "TEST_ONLY"}]}
            else:
                raise AssertionError("Unexpected model stage")
            return kwargs["response_model"].model_validate(raw)

    with tempfile.TemporaryDirectory(prefix="chapter-browser-") as directory:
        store, proposal, assessment = asyncio.run(seed_proposal(Path(directory)))
        resume = asyncio.run(seed_resume(store))
        identity = asyncio.run(seed_identity(store))
        from tests.agent.test_scene_beat_review import ready
        beats = asyncio.run(ready("run:beat-browser"))
        store.save(beats, expected_revision=0, request_id="seed-beats")
        app = create_chapter_experiment_app(enabled=True,
            store=store, provider=FakeProvider(), proposal_bundle=proposal, proposal_assessment_bundle=assessment,
            enable_proposal_decisions=os.environ.get("CHAPTER_BROWSER_DECISIONS") == "1",
            access_token="test-only-chapter-browser-token-not-production")

        @app.get("/health")
        def health():
            return {"status": "TEST_ONLY", "calls": calls, "proposal_fixture": proposal["binding"],
                    "resume_fixture": resume, "identity_fixture": identity, "generation_calls": generation_calls,
                    "beat_fixture": {"project_id": "book", "run_id": "run:beat-browser",
                                     "source_sha256": beats.snapshot()["source_sha256"]}}

        uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")


if __name__ == "__main__":
    main()
