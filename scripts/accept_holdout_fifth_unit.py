"""Accept final analyzed unit and audit all five units; no generation/publication."""
import re
import shutil

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.character_profile_review import profile_context
from packages.agent.narrative_layer_review import narrative_context_fingerprint, prepare_reviews
from packages.domain import ReassignSpeakerCorrectionRule, StoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_direct_generation_holdout import OUT, PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, read, sha

PARENT = ROOT / 'data/real_acceptance/direct-generation-unit4-attribution-v2-20261204'
DEST = ROOT / 'data/real_acceptance/direct-generation-all-units-accepted-20261204'
PINS = {'chapters.sqlite': '05eb2ac35a5097319138369205b1e3b07621d597d3bc4c81c741c49f99e652fe',
        'snapshot.json': 'e32a5a1c47f894323bffb9d5104e3db5c9add3bc232e6f4f68c0f059007a0f94'}
SPEAKERS = {86: '祥林嫂', 87: '柳妈', 88: '祥林嫂', 89: '柳妈', 90: '祥林嫂',
    91: '柳妈', 92: '祥林嫂', 93: '柳妈', 94: '祥林嫂', 96: '柳妈', 98: '柳妈',
    100: '人们', 101: '人们', 104: '四婶', 106: '四婶'}


def audit(story, spans):
    if [s.paragraph_index for s in spans] != list(range(84, 109)):
        raise ValueError('UNIT4_SOURCE_CHANGED')
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]:
        raise ValueError('UNIT4_COVERAGE_CHANGED')
    source = {s.paragraph_index: s for s in spans}
    expected = [(source[i].id, name, text) for i, name in SPEAKERS.items()
                for text in re.findall('“([^”]*)”', source[i].normalized_text)]
    names = {c.id: c.canonical_name for c in story.characters}
    if len(story.dialogues) != 17 or len(expected) != 17:
        raise ValueError('UNIT4_DIALOGUE_COUNT_CHANGED')
    for line, (sid, name, text) in zip(story.dialogues, expected, strict=True):
        if (line.speaker_type.value != 'CHARACTER' or line.text != text
                or names.get(line.speaker_id) != name or sid not in line.source_span_ids):
            raise ValueError('UNIT4_DIALOGUE_SOURCE_ORDER_OR_OWNER_CHANGED')


def audit_all(run):
    from scripts.accept_holdout_first_unit import audit as one
    from scripts.accept_holdout_fourth_unit import audit as four
    from scripts.accept_holdout_second_unit import audit as two
    from scripts.accept_holdout_third_unit import audit as three

    snapshot = run.snapshot()
    if (snapshot['status'] != 'COMPLETE_ANALYSIS' or snapshot['analysis_units']['accepted_units'] != 5
            or snapshot['candidate'] is not None or snapshot['error'] or snapshot['generation_outcome'] is not None):
        raise ValueError('COMPLETE_ANALYSIS_BOUNDARY_REQUIRED')
    spans = run._spans
    if (len(spans) != 109 or [s.paragraph_index for s in spans] != list(range(109))
            or [sid for scene in run._accepted.scenes for sid in scene.source_span_ids] != [s.id for s in spans]):
        raise ValueError('FULL_SOURCE_COVERAGE_OR_ORDER_CHANGED')
    by_id = {s.id: s for s in spans}
    checks = []
    for index, (raw, unit, check) in enumerate(zip(run._accepted_candidates, run._units,
                                                 [one, two, three, four, audit], strict=True)):
        local = StoryStructure.model_validate(raw['story_structure'])
        source = [by_id[sid] for sid in unit.source_span_ids]
        check(local, source)
        if any(scene.summary != ''.join(by_id[sid].normalized_text for sid in scene.source_span_ids)
               for scene in local.scenes):
            # First-unit summaries predate full-source summaries; coverage is
            # certified by source IDs, not by claiming every summary is complete.
            summaries = 'ABSTRACTS_NOT_FULL_TEXT'
        else:
            summaries = 'EXACT_SOURCE_CONCATENATION'
        checks.append({'unit_index': index, 'paragraph_count': len(source),
            'scene_count': len(local.scenes), 'records': len(local.dialogues),
            'spoken_records': sum(d.speaker_type.value == 'CHARACTER' for d in local.dialogues),
            'source_span_coverage_and_order': 'EXACT', 'spoken_source_plan': 'PASS',
            'summary_coverage': summaries})
    reviews = {}
    for record in snapshot['structure_source_reviews']:
        for decision in record['receipt']['review']['decisions']:
            required = decision.get('required_narrative_review')
            if required is None:
                continue
            ids = [p['span_id'] for p in required['paragraphs']]
            scene = next(s for s in run._accepted.scenes if s.source_span_ids == ids)
            reviews[scene.id] = {**required, 'context_fingerprint': narrative_context_fingerprint(scene,
                [s for s in spans if s.id in ids])}
    checked, _ = prepare_reviews(run._accepted, spans, 'stage', reviews)
    run._enforce_narrative_requirements(checked)
    if len(checked) != 3:
        raise ValueError('REQUIRED_TIME_CONDITION_COUNT_CHANGED')
    # Verify omission cannot silently clear a future generation condition.
    try:
        run._enforce_narrative_requirements({})
    except ValueError as exc:
        if str(exc) != 'REQUIRED_NARRATIVE_REVIEW_MISSING_OR_CHANGED':
            raise
    else:
        raise ValueError('GENERATION_CONDITION_BYPASS')
    return checks, checked


def execute():
    if any(sha(PARENT / n) != h for n, h in PINS.items()):
        raise ValueError('PARENT_CHANGED')
    hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    before = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if run.snapshot() != before or before['analysis_units']['accepted_units'] != 4:
        raise ValueError('UNIT4_BOUNDARY_CHANGED')
    expected_ids = [f'line:scene:holdout-zhufu:0003:{i:04d}' for i in (1, 2)]
    if run._candidate.pending_review_ids != expected_ids:
        raise ValueError('PENDING_SET_CHANGED')
    spans = run._current_source()[0]
    by_index = {s.paragraph_index: s for s in spans}
    group = next(c for c in run._candidate.story_structure.characters if c.canonical_name == '人们')
    corrections = []
    for i, (line_id, index, cue) in enumerate(zip(expected_ids, [100, 101],
            ['一个说', '一个看著她的疤，应和道'], strict=True), 1):
        line = next(d for d in run._candidate.story_structure.dialogues if d.id == line_id)
        source = by_index[index]
        if (line.speaker_type.value != 'UNKNOWN' or line.speaker_id is not None
                or line.source_span_ids != [source.id] or cue not in source.normalized_text
                or line.text not in source.normalized_text):
            raise ValueError('UNNAMED_SPEAKER_SOURCE_CHANGED')
        correction = ReassignSpeakerCorrectionRule.model_validate({
            'id': f'holdout:unit4:unnamed-group:{i}', 'project_id': PROJECT, 'type': 'REASSIGN_SPEAKER',
            'scope': 'DIALOGUE', 'affected_ids': [line.id], 'created_by': 'AGENT source review', 'version': 1,
            'payload': {'dialogue_line_id': line.id, 'from_character_id': None, 'to_character_id': group.id}})
        run.review_dialogue(expected_fingerprint=run.snapshot()['fingerprint'], review_id=line.id,
            decision_id=correction.id, expected_speaker_id=None, correction=correction)
        corrections.append({'rule': correction.model_dump(mode='json'), 'quote': source.normalized_text,
            'span_id': source.id, 'reason': '属于99段许多人/人们中的未具名说话者；两次一个和应和提示分别保留，不断言同一个人，也不发明姓名。'})
    story = run._candidate.story_structure
    audit(story, spans)
    citations = {'祥林嫂': 102, '柳妈': 96, '四婶': 104, '我': 108}
    removals = []
    for char in story.characters:
        for trait in char.traits:
            if char.canonical_name == '柳妈' and trait in {'吃素', '不杀生'}:
                continue
            source = by_index[citations[char.canonical_name]]
            removals.append({'character_id': char.id, 'expected_trait': trait,
                'action': 'REMOVE_FROM_GLOBAL_PROFILE', 'reviewer': 'AGENT',
                'reason': '临时情绪、评价及带引号善女人称谓不作为全篇固定人格；来源和故事内容不删除。',
                'citations': [{'span_id': source.id, 'quote': source.normalized_text}]})
    run.review_character_profiles(expected_fingerprint=run.snapshot()['fingerprint'],
        review={'context_fingerprint': profile_context(story, spans), 'decisions': removals})
    names = {c.canonical_name: c.id for c in run._accepted.characters}
    mapping = {c.id: names.get('大家' if c.canonical_name == '人们' else c.canonical_name)
               for c in run._candidate.story_structure.characters}
    run.accept_current(mapping, expected_fingerprint=run.snapshot()['fingerprint'])
    checks, required = audit_all(run)
    checkpoint = run.checkpoint()
    if ChapterAnalysisSession.from_checkpoint(checkpoint).checkpoint() != checkpoint:
        raise ValueError('REPLAY_MISMATCH')
    if hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('PARENT_CHANGED')
    DEST.mkdir(mode=0o700, exist_ok=False)
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    store.save(run, expected_revision=0, request_id='accept-final-unit-and-audit-all')
    restored, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if restored.checkpoint() != checkpoint or audit_all(restored) != (checks, required):
        raise ValueError('DISK_REOPEN_AUDIT_MISMATCH')
    write(DEST / 'checkpoint.json', checkpoint)
    write(DEST / 'snapshot.json', run.snapshot())
    write(DEST / 'required-generation-reviews.json', required)
    shutil.copyfile(OUT / 'source.txt', DEST / 'source.txt')
    report = {'outcome': 'ALL_FIVE_ANALYSIS_UNITS_ACCEPTED', 'accepted_units': 5, 'total_units': 5,
        'model_requests_in_acceptance': 0, 'source_non_whitespace_chars': len(re.sub(r'\s', '', (OUT / 'source.txt').read_text())),
        'source_paragraphs': 109, 'scene_count': len(run._accepted.scenes),
        'record_count': len(run._accepted.dialogues),
        'spoken_record_count': sum(d.speaker_type.value == 'CHARACTER' for d in run._accepted.dialogues),
        'character_registry_entries': len(run._accepted.characters), 'checks_by_unit': checks,
        'speaker_corrections': corrections, 'profile_removals': removals, 'identity_mapping': mapping,
        'required_time_review_count': len(required), 'missing_time_review_blocks_generation': True,
        'checkpoint_roundtrip': 'EXACT', 'source_original_sha256': sha(OUT / 'source.txt'),
        'parent_sha256': hashes, 'budget_after': FinalBudget(DIRECTORY / 'budget.sqlite').status(),
        'source_file_and_checkpoints_included': True,
        'limits': ['显式AGENT辅助复核后接受，不是首次全自动生成成功率。',
            '分析片段不等于物理舞台场景，分析层原段覆盖不等于最终剧本内容覆盖。',
            '人们/大家是未具名镇民集合，不表示各段同一个人；排演需保留一个/应和等不同发言提示。',
            '尚未执行ADAPT/DERIVE/VERIFY，无全文剧本或Word验收结论；9173字符不能充当万字或20万字样例。'],
        'full_text_generated': False, 'published': False,
        'runner_sha256': sha(ROOT / 'scripts/accept_holdout_fifth_unit.py')}
    write(DEST / 'report.json', report)
    write(DEST / 'manifest.json', {p.name: sha(p) for p in DEST.iterdir() if p.is_file()})
    return {k: report[k] for k in ['outcome', 'accepted_units', 'scene_count', 'record_count',
                                 'spoken_record_count', 'budget_after', 'full_text_generated']}


if __name__ == '__main__':
    print(execute())
