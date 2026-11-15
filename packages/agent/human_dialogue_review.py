"""Offline paired pilot. Human entries are declarations, never release authority.

No Provider, storage mutation, automatic rewrite, or statistical certification.
Checksums bind versions, not identity/authenticity. Keep organizer data private.
"""
from __future__ import annotations

import hashlib
import random
from copy import deepcopy
from typing import Annotated, Literal

from pydantic import Field, StrictInt, field_validator

from packages.agent.chapter_quality import validate_saved_quality_report
from packages.agent.dialogue_quality import (
    DIMENSIONS,
    QualityInput,
    QualityReport,
    Quotation,
    StrictModel,
    Text,
    serialized,
)

PROTOCOL = "human-dialogue-pilot-v1"
THREE_REVIEWER_PROTOCOL = "human-dialogue-pilot-v2-three-reviewers"
REVIEWERS = ("reviewer-1", "reviewer-2")
THREE_REVIEWERS = (*REVIEWERS, "reviewer-3")
ReviewProtocol = Literal["human-dialogue-pilot-v1", "human-dialogue-pilot-v2-three-reviewers"]


def digest(value):
    return hashlib.sha256(serialized(value).encode("utf-8")).hexdigest()


class ReviewPair(StrictModel):
    pair_id: Text
    provenance: Literal["SYNTHETIC_CONTROL", "SAVED_MODEL_PROPOSAL"]
    original: QualityInput
    proposed: QualityInput
    original_report: QualityReport | None = None
    proposed_report: QualityReport | None = None


class Study(StrictModel):
    protocol: ReviewProtocol = PROTOCOL
    seed: StrictInt
    rubric: dict
    pairs: list[ReviewPair] = Field(min_length=1, max_length=20)


def reviewers_for(study: Study):
    return THREE_REVIEWERS if study.protocol == THREE_REVIEWER_PROTOCOL else REVIEWERS


async def validate_study(value):
    study = Study.model_validate(value)
    rubric = study.rubric
    constraints, dimensions = rubric.get("hard_constraints"), rubric.get("dimensions")
    if (not isinstance(dimensions, dict) or set(dimensions) != DIMENSIONS
            or not isinstance(constraints, list) or len(constraints) != 5
            or any(not isinstance(c, str) or not c.strip() for c in constraints)
            or len(set(constraints)) != 5):
        raise ValueError("INVALID_RUBRIC")
    for anchors in dimensions.values():
        if (not isinstance(anchors, dict) or set(anchors) != {"1", "3", "5"}
                or any(not isinstance(v, str) or not v.strip() for v in anchors.values())):
            raise ValueError("INVALID_RUBRIC_ANCHORS")
    for key in ("version", "selection_rule", "insufficient_context"):
        if not isinstance(rubric.get(key), str) or not rubric[key].strip():
            raise ValueError("INVALID_RUBRIC_TEXT")
    if rubric["version"] == "dialogue-quality-0.2":
        for key, expected in (("dimension_boundaries", DIMENSIONS),
                              ("constraint_checks", set(constraints))):
            value = rubric.get(key)
            if (not isinstance(value, dict) or set(value) != expected
                    or any(not isinstance(v, str) or not v.strip() for v in value.values())):
                raise ValueError("INVALID_RUBRIC_BOUNDARIES")
        for key in ("reason_contract", "difference_contract"):
            if not isinstance(rubric.get(key), str) or not rubric[key].strip():
                raise ValueError("INVALID_RUBRIC_BOUNDARIES")
    if len({pair.pair_id for pair in study.pairs}) != len(study.pairs):
        raise ValueError("DUPLICATE_PAIR")
    identities = set()
    for pair in study.pairs:
        before, after = pair.original, pair.proposed
        context_fields = {"lines", "artifact_id"}
        if before.model_dump(exclude=context_fields) != after.model_dump(exclude=context_fields):
            raise ValueError("PAIR_CONTEXT_MISMATCH")
        identity = (before.run_id, before.scene_id)
        if identity in identities:
            raise ValueError("DUPLICATE_SCENE_PAIR")
        identities.add(identity)
        if bool(pair.original_report) != bool(pair.proposed_report):
            raise ValueError("PAIRED_REPORTS_REQUIRED")
        if pair.original_report:
            if pair.original_report.prompt_version != pair.proposed_report.prompt_version:
                raise ValueError("REPORT_VERSION_MISMATCH")
            for report, request in ((pair.original_report, before), (pair.proposed_report, after)):
                await validate_saved_quality_report(report, request, rubric=rubric)
    return study


def packets(study: Study):
    """Must receive a validated Study. Seeded AB/BA, reversed case order for rater 2.

    Only opaque item IDs, content and the rubric leave the organizer. Line IDs
    remain intact for evidence; wording/source can still reveal variant identity.
    """
    study_hash = digest(study.model_dump())
    rng = random.Random(study.seed)
    ordered = list(study.pairs)
    rng.shuffle(ordered)
    flips = {pair.pair_id: rng.randrange(2) for pair in ordered}
    # Preserve every v1 binding and assignment. Third rater uses a new protocol:
    # rotate case order, balance origins across A/B over the case list. Three
    # people necessarily give a 2:1 orientation split within each scene pair.
    third_bits = [i % 2 for i in range(len(ordered))]
    rng.shuffle(third_bits)
    third_flips = dict(zip((p.pair_id for p in ordered), third_bits, strict=True))
    public, private = {}, {}
    for index, reviewer in enumerate(reviewers_for(study)):
        cases, mapping = [], {}
        order = (ordered if index == 0 else list(reversed(ordered)) if index == 1
                 else ordered[1:] + ordered[:1])
        for pair in order:
            item_id = "item-" + digest([study_hash, reviewer, pair.pair_id])[:16]
            labels = ["original", "proposed"]
            flip = flips[pair.pair_id] ^ index if index < 2 else third_flips[pair.pair_id]
            if flip:
                labels.reverse()
            variants = {}
            for label, origin in zip(("A", "B"), labels, strict=True):
                request = getattr(pair, origin)
                variants[label] = {"lines": [line.model_dump() for line in request.lines]}
            request = pair.original
            cases.append({"item_id": item_id, "source_context": request.source_context,
                          "character_context": request.character_context,
                          "adaptation_rules": request.adaptation_rules,
                          "evaluation_scope": request.evaluation_scope,
                          "unassessable_dimensions": request.unassessable_dimensions,
                          "variants": variants})
            mapping[item_id] = {"pair_id": pair.pair_id, **dict(zip(("A", "B"), labels, strict=True))}
        # Do not publish the rubric's historical calibration note or organizer seed.
        packet = {"protocol": study.protocol, "study_sha256": study_hash, "reviewer": reviewer,
                  "rubric": {key: deepcopy(study.rubric[key]) for key in (
                      "version", "dimensions", "hard_constraints", "selection_rule",
                      "insufficient_context")}, "cases": cases}
        # New rubric explanations travel with new packets only; v0.1 packet
        # bytes/bindings and previously distributed reviewer pages stay intact.
        if study.rubric["version"] == "dialogue-quality-0.2":
            for key in ("dimension_boundaries", "constraint_checks", "reason_contract", "difference_contract"):
                packet["rubric"][key] = deepcopy(study.rubric[key])
        packet["packet_sha256"] = digest(packet)
        public[reviewer], private[reviewer] = packet, mapping
    return public, private


class DimensionRating(StrictModel):
    score: Annotated[int, Field(ge=1, le=5)] | None
    reason: Text


class ConstraintRating(StrictModel):
    result: Literal["PASS", "FAIL", "UNCERTAIN"]
    reason: Text


class HumanRating(StrictModel):
    dimensions: dict[str, DimensionRating]
    constraints: dict[str, ConstraintRating]
    citations: list[Quotation] = Field(min_length=1)


class PairRating(StrictModel):
    item_id: Text
    variants: dict[str, HumanRating]
    preference: Literal["A", "B", "TIE", "UNCERTAIN"]
    reason: Text


class HumanResponse(StrictModel):
    protocol: ReviewProtocol
    packet_sha256: Text
    reviewer: Literal["reviewer-1", "reviewer-2", "reviewer-3"]
    # Pseudonyms only; declarations cannot establish real identity or independence.
    reviewer_code: Text
    human_confirmed: Literal[True]
    prior_exposure: Literal["NO", "YES", "UNCERTAIN"]
    cases: list[PairRating]

    @field_validator("human_confirmed", mode="before")
    @classmethod
    def explicit_boolean(cls, value):
        if value is not True:
            raise ValueError("EXPLICIT_HUMAN_DECLARATION_REQUIRED")
        return value


def validate_response(packet, value):
    response = HumanResponse.model_validate(value)
    if (response.protocol != packet["protocol"] or response.reviewer != packet["reviewer"]
            or response.packet_sha256 != packet["packet_sha256"]):
        raise ValueError("RESPONSE_PACKET_MISMATCH")
    expected = {case["item_id"]: case for case in packet["cases"]}
    if (len(response.cases) != len(expected)
            or {case.item_id for case in response.cases} != set(expected)):
        raise ValueError("RESPONSE_CASES_MISMATCH")
    for case in response.cases:
        context = expected[case.item_id]
        if set(case.variants) != {"A", "B"}:
            raise ValueError("RESPONSE_VARIANTS_MISMATCH")
        for label, rating in case.variants.items():
            if (set(rating.dimensions) != DIMENSIONS
                    or set(rating.constraints) != set(packet["rubric"]["hard_constraints"])):
                raise ValueError("RESPONSE_RUBRIC_MISMATCH")
            for dimension in context["unassessable_dimensions"]:
                if rating.dimensions[dimension].score is not None:
                    raise ValueError("UNASSESSABLE_DIMENSION_MUST_BE_NULL")
            lines = {line["line_id"]: line["text"] for line in context["variants"][label]["lines"]}
            for citation in rating.citations:
                if citation.line_id not in lines or citation.quote not in lines[citation.line_id]:
                    raise ValueError("HUMAN_CITATION_MISMATCH")
    return response


def summarize(study: Study, raw_responses):
    """Descriptive rows only. A scene pair is a sampling unit, not each rating.

    No p-values, weighted winner, automatic adoption, or false 'calibrated' flag.
    Partial data stays partial. Uncertain/missing scores are never imputed.
    """
    public, mapping = packets(study)
    expected_reviewers = reviewers_for(study)
    responses = {}
    by_pair = {pair.pair_id: {} for pair in study.pairs}
    for raw in raw_responses:
        response = HumanResponse.model_validate(raw)
        if response.reviewer not in public:
            raise ValueError("UNEXPECTED_REVIEWER_SLOT")
        if response.reviewer in responses:
            raise ValueError("DUPLICATE_REVIEWER_SLOT")
        response = validate_response(public[response.reviewer], raw)
        responses[response.reviewer] = response
        for case in response.cases:
            key = mapping[response.reviewer][case.item_id]
            by_pair[key["pair_id"]][response.reviewer] = {
                "variants": {key[label]: rating.model_dump() for label, rating in case.variants.items()},
                "preference": key.get(case.preference, case.preference), "reason": case.reason,
            }
    if len({r.reviewer_code.strip().casefold() for r in responses.values()}) != len(responses):
        raise ValueError("DISTINCT_REVIEWER_CODES_REQUIRED")
    comparisons, disagreements = [], []
    for pair in study.pairs:
        reviews = by_pair[pair.pair_id]
        present = [r for r in expected_reviewers if r in reviews]
        for origin in ("original", "proposed"):
            report = getattr(pair, origin + "_report")
            for reviewer, review in reviews.items():
                human = review["variants"][origin]
                if report:
                    for dimension, rating in human["dimensions"].items():
                        model_score = report.assessment.dimensions[dimension].score
                        score = rating["score"]
                        comparisons.append({"pair_id": pair.pair_id, "variant": origin,
                            "reviewer": reviewer, "dimension": dimension, "human_score": score,
                            "model_score": model_score, "difference_human_minus_model": (
                                score - model_score if score is not None and model_score is not None else None),
                            "model_score_supported": dimension not in report.unsupported_score_dimensions})
                    for name, rating in human["constraints"].items():
                        model_result = report.assessment.constraints[name].result
                        if model_result != rating["result"]:
                            disagreements.append({"type": "MODEL_HUMAN_CONSTRAINT", "pair_id": pair.pair_id,
                                "variant": origin, "reviewer": reviewer, "constraint": name,
                                "model": model_result, "human": rating["result"]})
            if len(present) >= 2:
                ratings = [reviews[r]["variants"][origin] for r in present]
                for group, field in (("dimensions", "score"), ("constraints", "result")):
                    for name in ratings[0][group]:
                        values = [rating[group][name][field] for rating in ratings]
                        if len(set(values)) > 1:
                            disagreements.append({"type": "HUMAN_HUMAN", "pair_id": pair.pair_id,
                                "variant": origin, "group": group, "name": name,
                                "reviewers": present, "values": values})
        preferences = [reviews[r]["preference"] for r in present]
        if len(set(preferences)) > 1:
            disagreements.append({"type": "HUMAN_PREFERENCE", "pair_id": pair.pair_id,
                                  "reviewers": present, "values": preferences})
    return {"protocol": study.protocol, "study_sha256": digest(study.model_dump()),
        "status": ("PILOT_COMPLETE_NEEDS_DISCUSSION" if len(responses) == len(expected_reviewers)
                   else "AWAITING_REVIEW"),
        "expected_reviewers": list(expected_reviewers), "received_reviewers": list(responses),
        "missing_reviewers": [r for r in expected_reviewers if r not in responses],
        "reviewer_declarations": {r: {"code": v.reviewer_code, "prior_exposure": v.prior_exposure}
                                  for r, v in responses.items()},
        "independence_verified": False, "unit": "scene_pair", "scene_pairs": len(study.pairs),
        "real_model_pairs": sum(pair.provenance == "SAVED_MODEL_PROPOSAL" for pair in study.pairs),
        "human_reviews": by_pair, "model_human_comparisons": comparisons, "disagreements": disagreements,
        "comparable_score_count": sum(r["difference_human_minus_model"] is not None for r in comparisons),
        "uncomparable_score_count": sum(r["difference_human_minus_model"] is None for r in comparisons),
        "rubric_calibrated": False, "quality_improvement_established": False,
        "decision": "KEEP_ORIGINAL", "automatic_publication_allowed": False, "model_calls": 0,
        "limitations": ["Convenience pilot, not a representative benchmark or independent novels",
                        "Declared human raters; identity and independence are not authenticated",
                        "Hidden labels/scores, but source wording can reveal variant identity",
                        "Literal citation matching does not validate rating reasons",
                        "Counts of dimensions/variants/raters are not independent sample size"]}
