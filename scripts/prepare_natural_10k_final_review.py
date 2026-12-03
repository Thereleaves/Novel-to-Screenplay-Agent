"""Materialize reviewed sample readings into existing source-bound contracts."""
import argparse
import asyncio
import json

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.character_profile_review import profile_context
from packages.agent.narrative_layer_review import narrative_context_fingerprint, prepare_reviews
from scripts.natural_10k_final_readings import UNITS
from scripts.prepare_kong_yiji_generation import split_paragraph
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, command, load


def partition_arguments(run, spec):
    spans = run._current_source()[0]
    source = {s.paragraph_index: s for s in spans}
    def cite(index):
        s = source[index]
        return {'span_id': s.id, 'quote': s.normalized_text}
    raw = run._candidate.structure_review_snapshot.raw
    data = {'scene_index': 0, 'end_scene_index': len(raw.scenes) - 1, 'reviewer': 'AGENT',
        'reason': spec['source_reason'], 'parts': []}
    if len(raw.scenes) == 1:
        data.pop('end_scene_index')
    for first, last, location, cast, summary in spec['parts']:
        refs = list(dict.fromkeys([first, *[i for _, i in cast]]))
        data['parts'].append({'start_span_id': source[first].id, 'end_span_id': source[last].id,
            'summary': summary, 'location': location, 'citations': [cite(i) for i in refs],
            'cast': [{'name': name, 'citations': [cite(i)],
                      'reason': '依原文当前动作或发言确认；不根据前文名单自动列入。'} for name, i in cast],
            'boundary_reason': spec['source_reason']})
    if spec.get('exclude'):
        data['excluded_characters'] = [{'character_index': next(i for i, c in enumerate(raw.characters) if c.mention == name),
            'expected_name': name, 'citations': [cite(s.paragraph_index) for s in spans],
            'reason': '逐段复核本单元，没有该角色也没有指向该角色的代指；模型从前文带入且所引本段没有相关事实，不把前文人物全量复制。'} for name in spec['exclude']]
    if spec.get('confirm_characters'):
        characters = run._candidate.structure_core.structure.characters
        data['character_confirmations'] = [{'character_id': next(c.id for c in characters if c.canonical_name == name),
            'citations': [cite(index)], 'reason': reason} for name, index, reason in spec['confirm_characters']]
    if spec.get('character_reviews'):
        data['character_reviews'] = [{**item,
            'character_index': next(i for i, c in enumerate(raw.characters) if c.mention == item['expected_name']),
            'citations': [cite(s.paragraph_index) for s in spans]} for item in spec['character_reviews']]
    if spec.get('scene_confirmations'):
        data['scene_confirmations'] = [{'part_index': i,
            'citations': [cite(spec['parts'][i][0])],
            'reason': '显式核对这个来源区间；低置信度章节编号并入叙事资料，不抬高模型置信度或把编号当独立场景。'}
            for i in spec['scene_confirmations']]
    clone = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    clone.review_scene_partition(decision=data, expected_fingerprint=clone.snapshot()['fingerprint'])
    return {'decision': data}


def source_arguments(run, spec):
    context = run.snapshot()['structure_source_checks']['current']
    if [r['code'] for r in context['report']['risks']] != spec['risk_codes']:
        raise ValueError('NEW_SOURCE_RISKS_REQUIRE_READING')
    decisions = []
    for risk in context['report']['risks']:
        decisions.append({'risk_id': risk['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'AGENT',
            'reason': spec['source_reason'], 'citations': risk['citations']})
    args = {'review': {'context_sha256': context['context_sha256'], 'decisions': decisions}}
    clone = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    clone.review_source_checks(**args, expected_fingerprint=clone.snapshot()['fingerprint'])
    return args


def profile_arguments(run, spec):
    story, spans = run._candidate.story_structure, run._current_source()[0]
    # This sample's editorial policy: retain observations locally, no permanent trait labels.
    raw = run._candidate.structure_core.structure
    decisions = []
    for c in story.characters:
        original = next(x for x in raw.characters if x.id == c.id)
        citations = [{'span_id': s.id, 'quote': s.normalized_text} for s in spans
                     if any(n in s.normalized_text for n in [c.canonical_name, *c.aliases])][:8]
        if original.traits and not citations:
            citations = [{'span_id': s.id, 'quote': s.normalized_text} for s in spans[:8]]
        for trait in original.traits:
            decisions.append({'character_id': c.id, 'expected_trait': trait, 'action': 'REMOVE_FROM_GLOBAL_PROFILE',
                'reviewer': 'AGENT', 'reason': '本样例保留原处动作、人物观点与时态，不将模型概括变成全篇永久性格或新增表演动作的授权。' + spec['source_reason'],
                'citations': citations})
    return {'review': {'context_fingerprint': profile_context(story, spans), 'decisions': decisions}}


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['partition', 'source', 'forms', 'dialogue', 'profile', 'accept'])
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    _, _, run, revision = load()
    unit = len(run.snapshot()['receipts'])
    spec = UNITS[unit]
    if args.stage == 'forms':
        source = {s.id: s for s in run._current_source()[0]}
        for index, reason in spec['nonspoken']:
            lines = [d for d in run._candidate.story_structure.dialogues
                     if source[d.source_span_ids[0]].paragraph_index == index]
            if not lines:
                raise ValueError('EXPECTED_REFERENCE_LINE_MISSING')
            for line in lines:
                request = f'unit{unit}-form-{index}-{line.id.rsplit(":", 1)[-1]}'
                decision = {'review_id': line.id, 'decision_id': request,
                    'expected_line_sha256': fingerprint(line.model_dump(mode='json')),
                    'target_form': 'NON_SPOKEN_REFERENCE', 'reviewer': 'AGENT', 'reason': reason,
                    'citations': [{'span_id': sid, 'quote': source[sid].normalized_text} for sid in line.source_span_ids]}
                if args.execute:
                    result = await command('review_dialogue_form', request, {'decision': decision})
                    if result['command_status'] != 'SUCCEEDED':
                        raise ValueError('FORM_REVIEW_FAILED')
                    _, _, run, _ = load()
                else:
                    print(json.dumps(decision, ensure_ascii=False))
        return
    if args.stage == 'dialogue':
        story, spans = run._candidate.story_structure, run._current_source()[0]
        source = {s.id: s for s in spans}
        names = {c.canonical_name: c.id for c in story.characters}
        if len(story.dialogues) != len(spec['dialogue_owners']):
            raise ValueError('SOURCE_DIALOGUE_COUNT_MISMATCH')
        for line, (index, name) in zip(story.dialogues, spec['dialogue_owners'], strict=True):
            if source[line.source_span_ids[0]].paragraph_index != index:
                raise ValueError('SOURCE_DIALOGUE_ORDER_MISMATCH')
            target = names[name] if name is not None else None
            if target == line.speaker_id and line.id not in run._candidate.pending_review_ids:
                continue
            rule_id = f'unit{unit}-line-{index}-{line.id.rsplit(":", 1)[-1]}'
            value = {'review_id': line.id, 'decision_id': rule_id, 'expected_speaker_id': line.speaker_id}
            if target != line.speaker_id:
                value['correction'] = {'id': rule_id, 'project_id': run.snapshot()['project_id'],
                    'scope': 'DIALOGUE', 'type': 'REASSIGN_SPEAKER', 'version': 1,
                    'created_by': 'AGENT source-bound reading', 'affected_ids': [line.id],
                    'payload': {'dialogue_line_id': line.id, 'from_character_id': line.speaker_id,
                                'to_character_id': target}}
            if args.execute:
                write(DIRECTORY / f'arguments-{rule_id}.json', {'command': value,
                    'reason': spec['source_reason'], 'source': [source[s].model_dump(mode='json') for s in line.source_span_ids]})
                result = await command('review_dialogue', rule_id, value)
                if result['command_status'] != 'SUCCEEDED':
                    raise ValueError('SOURCE_DIALOGUE_REVIEW_FAILED')
                _, _, run, _ = load()
            else:
                print(json.dumps(value, ensure_ascii=False))
        if args.execute:
            write(DIRECTORY / f'unit{unit}-dialogue-reviewed.json', {'reviewer': 'AGENT',
                'human_signoff': False, 'source_reading': spec, 'candidate_sha256': fingerprint(run._candidate.model_dump(mode='json')),
                'lines': len(story.dialogues), 'new_model_calls': 0})
        return
    if args.stage == 'accept':
        names = {c.canonical_name: c.id for c in run._accepted.characters}
        local = run._candidate.story_structure.characters
        if set(spec['identities']) != {c.canonical_name for c in local}:
            raise ValueError('EXPLICIT_IDENTITY_SET_REQUIRED')
        value = {'decisions': {c.id: names[spec['identities'][c.canonical_name]]
            if spec['identities'][c.canonical_name] is not None else None for c in local}}
        if not (DIRECTORY / f'unit{unit}-dialogue-reviewed.json').is_file():
            raise ValueError('EXPLICIT_DIALOGUE_AUDIT_REQUIRED')
        spans = run._current_source()[0]
        if set(spec['layers']) != {s.paragraph_index for s in spans}:
            raise ValueError('EXACT_UNIT_NARRATIVE_COVERAGE_REQUIRED')
        paragraphs = {s.id: split_paragraph(s, spec['layers'][s.paragraph_index]) for s in spans}
        clone = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
        clone.accept_current(**value, expected_fingerprint=clone.snapshot()['fingerprint'])
        new_ids = set(clone.snapshot()['receipts'][-1]['id_maps']['scenes'].values())
        narratives = {}
        for scene in clone._accepted.scenes:
            if scene.id not in new_ids:
                continue
            scene_spans = [s for s in spans if s.id in scene.source_span_ids]
            review = {'context_fingerprint': narrative_context_fingerprint(scene, scene_spans),
                'paragraphs': [paragraphs[s.id] for s in scene_spans], 'reviewer': 'AGENT',
                'reason': spec['source_reason']}
            if not any(d.scene_id == scene.id for d in clone._accepted.dialogues):
                review['presentation'] = 'LABELED_PROSE_V1'
            narratives[scene.id] = review
        prepare_reviews(clone._accepted, clone._spans, 'screenplay', narratives)
        action = 'accept'
    else:
        value = {'partition': partition_arguments, 'source': source_arguments,
                 'profile': profile_arguments}[args.stage](run, spec)
        action = {'partition': 'review_scene_partition', 'source': 'review_source_checks',
                  'profile': 'review_character_profiles'}[args.stage]
        if args.stage == 'profile' and not value['review']['decisions']:
            print(json.dumps({'status': 'NO_GLOBAL_TRAITS_TO_REVIEW', 'unit': unit}))
            return
    request = f'unit{unit}-{args.stage}-r{revision}'
    if args.execute:
        write(DIRECTORY / f'arguments-{request}.json', value)
        result = await command(action, request, value)
        if result['command_status'] != 'SUCCEEDED':
            raise ValueError('REVIEW_COMMAND_FAILED:' + request)
        if args.stage == 'accept' and result['command_status'] == 'SUCCEEDED':
            write(DIRECTORY / f'unit{unit}-narrative-reviews.json', narratives)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    asyncio.run(main())
