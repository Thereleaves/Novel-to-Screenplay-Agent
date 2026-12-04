"""Source-bound dispositions for lexical risks, never a semantic certificate."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.narrative_layer_review import NarrativeLayerReview, validate_narrative_review
from packages.agent.structure_review import StructureReviewSnapshot
from packages.agent.structure_source_checks import VERSION, fingerprint, inspect_structure
from packages.domain import SourceSpan


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class SourceRiskCitation(_Strict):
    span_id: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=4)


class SourceRiskDecision(_Strict):
    risk_id: str = Field(pattern=r'^[0-9a-f]{64}$')
    action: Literal['KEEP_WITH_SOURCE']
    reviewer: Literal['AGENT', 'HUMAN']
    reason: str = Field(min_length=8, max_length=2000)
    citations: list[SourceRiskCitation] = Field(min_length=1)
    required_narrative_review: NarrativeLayerReview | None = None


class SourceRiskReview(_Strict):
    context_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    decisions: list[SourceRiskDecision]


def source_review_context(review, sources, *, version=VERSION):
    snapshot = StructureReviewSnapshot.model_validate(review.model_dump(mode='json')
        if isinstance(review, StructureReviewSnapshot) else review)
    spans = [SourceSpan.model_validate(s.model_dump(mode='json')) for s in sources]
    lookup = {s.id: s for s in spans}
    if len(lookup) != len(spans) or any(lookup.get(s.id) != s for s in snapshot.source_spans):
        raise ValueError('SOURCE_REVIEW_CONTEXT_MISMATCH')
    report = inspect_structure(snapshot, version=version)
    context = fingerprint({'report': report, 'sources': [s.model_dump(mode='json') for s in spans]})
    return {'context_sha256': context, 'report': report}


def review_source_risks(review, sources, value, *, version=VERSION):
    context = source_review_context(review, sources, version=version)
    packet = SourceRiskReview.model_validate(value)
    if packet.context_sha256 != context['context_sha256']:
        raise ValueError('STALE_SOURCE_RISK_REVIEW')
    risks = {r['id']: r for r in context['report']['risks']}
    ids = [d.risk_id for d in packet.decisions]
    if len(set(ids)) != len(ids) or set(ids) != set(risks):
        raise ValueError('SOURCE_RISK_DECISIONS_INCOMPLETE_OR_DUPLICATE')
    spans = {s.id: s for s in sources}
    snapshot = StructureReviewSnapshot.model_validate(review.model_dump(mode='json')
        if isinstance(review, StructureReviewSnapshot) else review)
    for decision in packet.decisions:
        if len(decision.reason.strip()) < 8:
            raise ValueError('SOURCE_RISK_REASON_REQUIRED')
        cites = [c.model_dump(mode='json') for c in decision.citations]
        if len({fingerprint(c) for c in cites}) != len(cites):
            raise ValueError('DUPLICATE_SOURCE_RISK_CITATION')
        risk_spans = {c['span_id'] for c in risks[decision.risk_id]['citations']}
        if not any(c.span_id in risk_spans for c in decision.citations):
            raise ValueError('CURRENT_RISK_SOURCE_CITATION_REQUIRED')
        for cite in decision.citations:
            source = spans.get(cite.span_id)
            if (source is None or not 0 <= cite.start < cite.end <= len(source.normalized_text)
                    or source.normalized_text[cite.start:cite.end] != cite.quote):
                raise ValueError('INVALID_SOURCE_RISK_CITATION')
        if decision.required_narrative_review is not None:
            risk = risks[decision.risk_id]
            if risk['code'] != 'SCENE_DAY_TRANSITION_REVIEW':
                raise ValueError('NARRATIVE_REQUIREMENT_NEEDS_TIME_RISK')
            scene = snapshot.normalized().structure.scenes[risk['scene_index']]
            checked = validate_narrative_review(scene,
                [s for s in snapshot.source_spans if s.id in scene.source_span_ids],
                decision.required_narrative_review.model_dump(mode='json', exclude_none=True))
            paragraphs = checked['review']['paragraphs']
            if (checked['coverage'] != 'FULL_SCENE' or any(f['layer'] == 'UNRESOLVED'
                    for p in paragraphs for f in p['fragments'])):
                raise ValueError('COMPLETE_NARRATIVE_REQUIREMENT_REQUIRED')
            for cite in risk['citations']:
                if not any(p['span_id'] == cite['span_id'] and
                    cite['start'] <= f['time_anchor']['start'] < f['time_anchor']['end'] <= cite['end']
                    for p in paragraphs for f in p['fragments'] if 'time_anchor' in f):
                    raise ValueError('TIME_RISK_ANCHOR_REQUIRED')
    encoded = packet.model_dump(mode='json', exclude_none=True)
    conditional = any(d.required_narrative_review is not None for d in packet.decisions)
    return {'version': 2 if conditional else 1, 'context_sha256': context['context_sha256'],
        'report_sha256': context['report']['report_sha256'], 'review': encoded,
        'cleared_risk_ids': list(risks), 'semantic_fidelity_certified': False,
        'reviewer_authenticated': False}


def enforce_narrative_requirements(records, structure, reviews):
    """Match source ranges after accepted-scene ID remapping; never silently drop a condition."""
    for record in records:
        for decision in record['receipt']['review']['decisions']:
            required = decision.get('required_narrative_review')
            if required is None:
                continue
            ids = [p['span_id'] for p in required['paragraphs']]
            matches = [s for s in structure.scenes if s.source_span_ids == ids]
            if len(matches) != 1:
                raise ValueError('REQUIRED_NARRATIVE_SCENE_CHANGED')
            actual = (reviews or {}).get(matches[0].id)
            # Scene identity changes during chapter acceptance. The normal
            # prepare_reviews check validates its new context independently.
            expected = {k: v for k, v in required.items() if k != 'context_fingerprint'}
            supplied = {k: v for k, v in (actual or {}).items() if k != 'context_fingerprint'}
            if expected != supplied:
                raise ValueError('REQUIRED_NARRATIVE_REVIEW_MISSING_OR_CHANGED')


def replay_source_risks(review, sources, receipt, *, version=VERSION):
    if not isinstance(receipt, dict) or 'review' not in receipt:
        raise ValueError('INVALID_SOURCE_RISK_RECEIPT')
    expected = review_source_risks(review, sources, receipt['review'], version=version)
    if expected != receipt:
        raise ValueError('SOURCE_RISK_RECEIPT_MISMATCH')
    return expected
