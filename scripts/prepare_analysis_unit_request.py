"""Reusable offline observation of one guarded follow-up analysis request.

No online Provider construction, response fabrication, persistence or authority.
"""
from __future__ import annotations

import json
from copy import deepcopy

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_context import UNIT_POLICY, UNIT_VERSION, build_chapter_context, encode
from packages.agent.structure_normalization import RawStoryStructure
from packages.prompts import structure_extract_v0_1 as prompt


class _Captured(BaseException):
    """Terminate a discarded preview without manufacturing a model response."""


def require_ready(run, *, unit_index, total_units):
    value = run.snapshot()
    units = value.get('analysis_units', {})
    policy = value.get('structure_source_checks', {})
    start = policy.get('from_unit_index')
    if (type(unit_index) is not int or type(total_units) is not int
            or not 0 < unit_index < total_units
            or units.get('accepted_units') != unit_index or units.get('current_unit_index') != unit_index
            or len(units.get('units', [])) != total_units or len(value['receipts']) != unit_index
            or value.get('require_structure_review') is not True
            or type(start) is not int or not 0 <= start <= unit_index or policy.get('current') is not None
            or value['status'] != 'PENDING' or value['candidate'] is not None or value['error']
            or value['publication_allowed'] or run.generation_result() is not None or run._generation_attempted):
        raise ValueError('GUARDED_FOLLOWUP_UNIT_PARENT_REQUIRED')
    return value


def context_inventory(run, context):
    """Disclose omissions without inserting a second, larger model context."""
    current, _ = run._current_source()
    expected = build_chapter_context(run._accepted, run._spans,
        chapter_index=current[0].chapter_index, before_paragraph_index=current[0].paragraph_index)
    if context != expected:
        raise ValueError('FOLLOWUP_CONTEXT_NOT_ACCEPTED_SOURCE_BOUND')
    accepted_ids = {sid for scene in run._accepted.scenes for sid in scene.source_span_ids}
    accepted = [s for s in run._spans if s.id in accepted_ids]
    included = {item['span_id'] for item in context['source_excerpts']}
    hints = {item['project_character_id'] for item in context['characters']}
    snapshot = run.snapshot()
    return {'accepted_prefix_sha256': fingerprint({
                'receipts': snapshot['receipts'], 'structure': snapshot['accepted_structure'],
                'source_spans': [s.model_dump(mode='json') for s in accepted]}),
        'context_sha256': fingerprint(context), 'context_chars': len(encode(context)),
        'context_paragraphs': len(included), 'accepted_prior_paragraphs': len(accepted),
        'omitted_prior_span_ids': [s.id for s in accepted if s.id not in included],
        'identity_hints': len(hints),
        'omitted_project_character_ids': [c.id for c in run._accepted.characters if c.id not in hints],
        'last_scene_source_range': deepcopy(context.get('last_scene_source_range')),
        'identity_roster_not_sent_to_model': [
            {'project_character_id': c.id, 'canonical_name': c.canonical_name, 'aliases': list(c.aliases)}
            for c in run._accepted.characters],
        'omissions_are_not_absence_or_identity_decisions': True}


async def capture_request(run, *, unit_index, total_units):
    require_ready(run, unit_index=unit_index, total_units=total_units)
    before = deepcopy(run.checkpoint())
    clone = ChapterAnalysisSession.from_checkpoint(before)
    captured = []

    class Capture:
        async def generate_json(self, **kwargs):
            if (captured or kwargs['stage'] != 'EXTRACT_STRUCTURE'
                    or kwargs['response_model'] is not RawStoryStructure):
                raise ValueError('EXACTLY_ONE_STRUCTURE_PREVIEW_REQUIRED')
            captured.append({key: deepcopy(kwargs[key]) for key in
                             ('stage', 'model_tier', 'prompt_version', 'messages')})
            captured[0]['response_schema'] = kwargs['response_model'].model_json_schema()
            raise _Captured()

    try:
        await clone.analyze_next(Capture())
    except _Captured:
        pass
    finally:
        if run.checkpoint() != before:
            raise ValueError('FOLLOWUP_PREVIEW_MODIFIED_PARENT')
    if len(captured) != 1:
        raise ValueError('EXACTLY_ONE_STRUCTURE_PREVIEW_REQUIRED')
    request = captured[0]
    source, _ = run._current_source()
    context = build_chapter_context(run._accepted, run._spans,
        chapter_index=source[0].chapter_index, before_paragraph_index=source[0].paragraph_index)
    expected_payload = {**prompt.build_payload(source), 'prior_chapter_context': context}
    expected_messages = [
        {'role': 'system', 'content': prompt.SYSTEM_MESSAGE + '\n\n' + UNIT_POLICY},
        {'role': 'user', 'content': encode(expected_payload)}]
    if (request['messages'] != expected_messages or request['stage'] != 'EXTRACT_STRUCTURE'
            or request['model_tier'] != prompt.MODEL_TIER
            or request['prompt_version'] != f'{prompt.PROMPT_ID}@{prompt.PROMPT_VERSION}+{UNIT_VERSION}'
            or request['response_schema'] != RawStoryStructure.model_json_schema()):
        raise ValueError('FOLLOWUP_ANALYSIS_REQUEST_SCOPE_CHANGED')
    context_inventory(run, json.loads(request['messages'][1]['content'])['prior_chapter_context'])
    return request
