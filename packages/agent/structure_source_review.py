"""Source-bound dispositions for lexical risks, never a semantic certificate."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.structure_review import StructureReviewSnapshot
from packages.agent.structure_source_checks import fingerprint, inspect_structure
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


class SourceRiskReview(_Strict):
    context_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    decisions: list[SourceRiskDecision]


def source_review_context(review, sources):
    snapshot = StructureReviewSnapshot.model_validate(review.model_dump(mode='json')
        if isinstance(review, StructureReviewSnapshot) else review)
    spans = [SourceSpan.model_validate(s.model_dump(mode='json')) for s in sources]
    lookup = {s.id: s for s in spans}
    if len(lookup) != len(spans) or any(lookup.get(s.id) != s for s in snapshot.source_spans):
        raise ValueError('SOURCE_REVIEW_CONTEXT_MISMATCH')
    report = inspect_structure(snapshot)
    context = fingerprint({'report': report, 'sources': [s.model_dump(mode='json') for s in spans]})
    return {'context_sha256': context, 'report': report}


def review_source_risks(review, sources, value):
    context = source_review_context(review, sources)
    packet = SourceRiskReview.model_validate(value)
    if packet.context_sha256 != context['context_sha256']:
        raise ValueError('STALE_SOURCE_RISK_REVIEW')
    risks = {r['id']: r for r in context['report']['risks']}
    ids = [d.risk_id for d in packet.decisions]
    if len(set(ids)) != len(ids) or set(ids) != set(risks):
        raise ValueError('SOURCE_RISK_DECISIONS_INCOMPLETE_OR_DUPLICATE')
    spans = {s.id: s for s in sources}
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
    return {'version': 1, 'context_sha256': context['context_sha256'],
        'report_sha256': context['report']['report_sha256'], 'review': packet.model_dump(mode='json'),
        'cleared_risk_ids': list(risks), 'semantic_fidelity_certified': False,
        'reviewer_authenticated': False}


def replay_source_risks(review, sources, receipt):
    if not isinstance(receipt, dict) or 'review' not in receipt:
        raise ValueError('INVALID_SOURCE_RISK_RECEIPT')
    expected = review_source_risks(review, sources, receipt['review'])
    if expected != receipt:
        raise ValueError('SOURCE_RISK_RECEIPT_MISMATCH')
    return expected
