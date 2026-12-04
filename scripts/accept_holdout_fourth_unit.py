"""Source-audited fourth-unit acceptance with explicit form/group decisions."""
import re

from packages.agent.chapter_analysis import fingerprint
from packages.agent.character_profile_review import profile_context
from packages.domain import ReassignSpeakerCorrectionRule
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

PARENT = ROOT / 'data/real_acceptance/direct-generation-unit3-attribution-20261204'
DEST = ROOT / 'data/real_acceptance/direct-generation-unit3-accepted-20261204'
PINS = {'chapters.sqlite': 'a4d74091f57717e3207256bd34cc607c204320ec60eddfdbd0bc1cc82bc90835',
        'snapshot.json': '66bb4a136d611d9c62cfd76bd6a749983f4b6e86a411069105cc3b05463e5134'}
SPEAKERS = {64: '卫老婆子', 65: '祥林嫂', 70: '四婶', 72: '四婶', 75: '祥林嫂',
            78: '祥林嫂', 79: '大家', 81: '祥林嫂', 83: '大家'}


def audit(story, spans):
    if [s.paragraph_index for s in spans] != list(range(64, 84)):
        raise ValueError('UNIT3_SOURCE_CHANGED')
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]:
        raise ValueError('UNIT3_COVERAGE_CHANGED')
    source = {s.paragraph_index: s for s in spans}
    expected = [(source[i].id, name, text) for i, name in SPEAKERS.items()
                for text in re.findall('“([^”]*)”', source[i].normalized_text)]
    names = {c.id: c.canonical_name for c in story.characters}
    spoken = [d for d in story.dialogues if d.speaker_type.value == 'CHARACTER']
    if len(expected) != 11 or len(spoken) != 11 or len(story.dialogues) != 12:
        raise ValueError('UNIT3_RECORD_COUNT_CHANGED')
    for line, (sid, name, text) in zip(spoken, expected, strict=True):
        if (line.text != text or names.get(line.speaker_id) != name or sid not in line.source_span_ids):
            raise ValueError('UNIT3_SPOKEN_TEXT_ORDER_OR_OWNER_CHANGED')
    nonspoken = [d for d in story.dialogues if d.speaker_type.value != 'CHARACTER']
    source68 = source[68]
    if (len(nonspoken) != 1 or nonspoken[0].speaker_type.value != 'NARRATOR'
            or nonspoken[0].speaker_id is not None or nonspoken[0].source_span_ids != [source68.id]
            or nonspoken[0].text != source68.normalized_text.split('告诫四婶说，', 1)[1]):
        raise ValueError('UNIT3_INDIRECT_ADMONITION_CHANGED')


def execute():
    if any(sha(PARENT / n) != h for n, h in PINS.items()):
        raise ValueError('PARENT_CHANGED')
    hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    before = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if run.snapshot() != before or before['analysis_units']['accepted_units'] != 3:
        raise ValueError('UNIT3_BOUNDARY_CHANGED')
    pending = ['line:scene:holdout-zhufu:0002:0001', 'line:scene:holdout-zhufu:0004:0004']
    if run._candidate.pending_review_ids != pending:
        raise ValueError('UNIT3_PENDING_CHANGED')
    spans = run._current_source()[0]
    by_index = {s.paragraph_index: s for s in spans}
    line = next(d for d in run._candidate.story_structure.dialogues if d.id == pending[0])
    s = by_index[68]
    if (line.text != s.normalized_text.split('告诫四婶说，', 1)[1]
            or line.source_span_ids != [s.id] or line.speaker_type.value != 'CHARACTER'):
        raise ValueError('INDIRECT_SOURCE_CHANGED')
    decision = {'review_id': line.id, 'decision_id': 'holdout:unit3:indirect-admonition',
        'expected_line_sha256': fingerprint(line.model_dump(mode='json')),
        'target_form': 'NON_SPOKEN_REFERENCE', 'reviewer': 'AGENT',
        'reason': '原文以暗暗地告诫四婶说引出间接转述，无直接引号；保留全部文字为非口播参考，不指定画外音、不改造成逐字台词。',
        'citations': [{'span_id': s.id, 'quote': s.normalized_text}]}
    run.review_dialogue_form(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
    line = next(d for d in run._candidate.story_structure.dialogues if d.id == pending[1])
    if (line.speaker_id is not None or line.text not in by_index[79].normalized_text
            or '他们立即打断她的话' not in by_index[79].normalized_text
            or '大家' not in by_index[77].normalized_text):
        raise ValueError('GROUP_SOURCE_CHANGED')
    group = next(c for c in run._candidate.story_structure.characters if c.canonical_name == '大家')
    correction = ReassignSpeakerCorrectionRule.model_validate({
        'id': 'holdout:unit3:group-response', 'project_id': PROJECT, 'type': 'REASSIGN_SPEAKER',
        'scope': 'DIALOGUE', 'affected_ids': [line.id], 'created_by': 'AGENT source review', 'version': 1,
        'payload': {'dialogue_line_id': line.id, 'from_character_id': None, 'to_character_id': group.id}})
    run.review_dialogue(expected_fingerprint=run.snapshot()['fingerprint'], review_id=line.id,
        decision_id=correction.id, expected_speaker_id=None, correction=correction)
    story = run._candidate.story_structure
    audit(story, spans)
    citations = {'祥林嫂': 65, '四婶': 68, '四叔': 68, '卫老婆子': 64, '阿毛': 65}
    removals = []
    for char in story.characters:
        for trait in char.traits:
            s = by_index[citations[char.canonical_name]]
            removals.append({'character_id': char.id, 'expected_trait': trait,
                'action': 'REMOVE_FROM_GLOBAL_PROFILE', 'reviewer': 'AGENT',
                'reason': '局部神态、失子状态、他人评价或故事事实不固化为跨时间全局人格；原文与叙事仍完整保留。',
                'citations': [{'span_id': s.id, 'quote': s.normalized_text}]})
    if removals:
        run.review_character_profiles(expected_fingerprint=run.snapshot()['fingerprint'],
            review={'context_fingerprint': profile_context(story, spans), 'decisions': removals})
    names = {c.canonical_name: c.id for c in run._accepted.characters}
    mapping = {c.id: names.get(c.canonical_name) for c in run._candidate.story_structure.characters}
    run.accept_current(mapping, expected_fingerprint=run.snapshot()['fingerprint'])
    if run.snapshot()['analysis_units']['accepted_units'] != 4:
        raise ValueError('ACCEPTANCE_FAILED')
    if hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('PARENT_CHANGED')
    if DEST.exists():
        if {p.name for p in DEST.iterdir()} != {'chapters.sqlite'}:
            raise ValueError('DESTINATION_ALREADY_COMPLETE_OR_CHANGED')
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite', read_only=True)
    else:
        DEST.mkdir(mode=0o700, exist_ok=False)
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        store.save(run, expected_revision=0, request_id='accept-source-audited-unit3')
    restored, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if restored.checkpoint() != run.checkpoint():
        raise ValueError('REOPEN_MISMATCH')
    write(DEST / 'snapshot.json', run.snapshot())
    report = {'outcome': 'FOURTH_UNIT_ACCEPTED', 'accepted_units': 4, 'model_requests': 0,
        'source_paragraphs': 20, 'spoken_records_checked': 11, 'nonspoken_records_checked': 1,
        'form_decision': decision, 'speaker_correction': correction.model_dump(mode='json'),
        'group_evidence': [by_index[i].model_dump(mode='json') for i in (74, 77, 79, 82, 83)],
        'group_reason': '大家表示未具名镇民集合；79他们承接77大家/全镇的人们，不承诺不同段落为同一个人。',
        'profile_removals': removals, 'identity_mapping': mapping, 'parent_sha256': hashes,
        'remaining_generation_review': '往事/惯常反复不可压成单次现场，间接告诫非口播；此接受不是表演稿签收。',
        'full_text_generated': False, 'published': False}
    write(DEST / 'report.json', report)
    return report['outcome']


if __name__ == '__main__':
    print(execute())
