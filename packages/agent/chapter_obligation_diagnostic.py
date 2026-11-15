"""One-scene isolated diagnostic with current-checkpoint binding, never publication.

Caller supplies a bounded provider and a loader that reopens current storage.
No provider construction, retries, writes, or automatic chapter-wide execution.
"""
from __future__ import annotations

from copy import deepcopy

from packages.agent import dialogue_obligation_definitions as prompts
from packages.agent import dialogue_obligations as base
from packages.agent import dialogue_obligations_quotes as quotes
from packages.agent.chapter_obligation_binding import verify_obligation_inputs
from packages.agent.human_dialogue_review import digest


def _select(manifest, scene_id):
    rows = [row for row in manifest["scenes"] if row["screenplay_scene_id"] == scene_id]
    if len(rows) != 1:
        raise ValueError("ONE_SAVED_SCREENPLAY_SCENE_REQUIRED")
    if rows[0]["input"] is None:
        raise ValueError("NO_DIALOGUE_SCENE_NOT_ASSESSABLE")
    return rows[0]


def _current(loader, manifest):
    session, revision = loader()
    return verify_obligation_inputs(session, revision, manifest)


def _report(manifest, row, source, observation):
    request = row["input"]
    requirements = base.build_requirements(source, request)
    observations = quotes.build_observations(observation, request)
    # Reuse the frozen obligation matrix, not a proposed rewrite comparison.
    # The two inputs are identical solely to evaluate this saved candidate once.
    outcome = quotes.compare_records(requirements, observations, observations, request, request)["outcomes"]["original"]
    return {
        "kind": "SAVED_CHAPTER_SINGLE_SCENE_DIAGNOSTIC_V1",
        "prompt_version": prompts.PROMPT_VERSION,
        "binding": deepcopy(manifest["binding"]), "manifest_sha256": manifest["manifest_sha256"],
        "screenplay_scene_id": row["screenplay_scene_id"], "source_scene_id": row["source_scene_id"],
        "input_sha256": row["input_sha256"], "requirements": requirements, "observations": observations,
        "outcome": outcome, "scope": "ONE_SAVED_CANDIDATE_NOT_REWRITE_COMPARISON",
        "decision": "KEEP_ORIGINAL", "automatic_publication_allowed": False,
        "semantic_fidelity_certified": False, "quality_improvement_established": False,
        "applied": False, "published": False,
    }


def verify_saved_diagnostic(loader, manifest, report):
    """Rebuild quotations and outcome; never call a provider during readback."""
    manifest, report = deepcopy(manifest), deepcopy(report)
    _current(loader, manifest)
    row = _select(manifest, report["screenplay_scene_id"])
    rebuilt = _report(manifest, row, report["requirements"]["wire_response"],
                      report["observations"]["wire_response"])
    if report != rebuilt or digest(report) != digest(rebuilt):
        raise ValueError("SAVED_DIAGNOSTIC_BINDING_MISMATCH")
    _current(loader, manifest)
    return {"status": "SAME_SOURCE_DIAGNOSTIC_REBUILT", "model_calls": 0,
            "report_sha256": digest(rebuilt), "report": rebuilt}


async def diagnose_saved_scene(provider, loader, manifest, *, screenplay_scene_id, persist=None):
    """Two fresh contexts at most; fail closed without accepting partial results.

    persist receives schema-valid raw responses before quotation validation so
    failures remain inspectable. Exceptions (including cancellation) propagate;
    caller owns failure bookkeeping. A raw response is not an accepted report.
    """
    manifest = deepcopy(manifest)
    _current(loader, manifest)
    row = _select(manifest, screenplay_scene_id)
    request = row["input"]

    async def extract(phase, schema, messages):
        _current(loader, manifest)
        raw = await provider.generate_json(stage=f"SAVED_OBLIGATION_{phase}", model_tier="quality",
            prompt_version=prompts.PROMPT_VERSION, response_model=schema, messages=messages)
        response = raw.model_dump(mode="json")
        if persist:
            persist(phase, {"phase": phase, "input_sha256": row["input_sha256"],
                            "messages_sha256": digest(messages), "response": deepcopy(response)})
        _current(loader, manifest)
        return response

    source = await extract("SOURCE", base.RawRequirements, prompts.messages_for_source(request))
    base.build_requirements(source, request)  # Reject before spending a second request.
    observation = await extract("CANDIDATE", quotes.RawObservations, prompts.messages_for_candidate(request))
    report = _report(manifest, row, source, observation)
    return verify_saved_diagnostic(loader, manifest, report)["report"]
