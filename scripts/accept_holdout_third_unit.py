"""Explicit source-audited unit-3 acceptance, not manuscript approval."""
import re

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.recover_holdout_third_attribution import DEST as PARENT
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit2-accepted-20261204'
PINS = {'chapters.sqlite': 'e5e072cca0bd83c9fd3fe055ab930cc53c7d2aab464dd9471c89c1c95f6a3e01',
        'snapshot.json': '159928863e57c2e6b36ffb276214b513221ba13a139d90238ca4bff05e2c5ffa'}
SPEAKERS = {39: '四叔', 40: '四婶', 43: '四叔', 46: '四叔', 47: '四婶', 48: '卫老婆子',
    49: '四叔', 51: '四婶', 53: '卫老婆子', 54: '四婶', 55: '卫老婆子', 56: '四婶',
    57: '卫老婆子', 58: '四婶', 59: '卫老婆子', 60: '四婶', 61: '卫老婆子'}


def audit(story, spans):
    if [s.paragraph_index for s in spans] != list(range(39, 64)):
        raise ValueError('UNIT2_SOURCE_CHANGED')
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]:
        raise ValueError('UNIT2_COVERAGE_CHANGED')
    by_index = {s.paragraph_index: s for s in spans}
    expected = [(by_index[i].id, name, text) for i, name in SPEAKERS.items()
                for text in re.findall('“([^”]*)”', by_index[i].normalized_text)]
    names = {c.id: c.canonical_name for c in story.characters}
    if len(expected) != 19 or len(story.dialogues) != 19:
        raise ValueError('UNIT2_DIALOGUE_COUNT_CHANGED')
    for line, (sid, name, text) in zip(story.dialogues, expected, strict=True):
        if (line.speaker_type.value != 'CHARACTER' or line.text != text
                or names.get(line.speaker_id) != name or sid not in line.source_span_ids):
            raise ValueError('UNIT2_DIALOGUE_SOURCE_ORDER_OR_OWNER_CHANGED')


def execute():
    if any(sha(PARENT / name) != digest for name, digest in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    before = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if run.snapshot() != before or before['analysis_units']['accepted_units'] != 2:
        raise ValueError('ACCEPTANCE_BOUNDARY_CHANGED')
    story, spans = run._candidate.story_structure, run._current_source()[0]
    audit(story, spans)
    if any(c.traits for c in story.characters):
        raise ValueError('UNREVIEWED_TRAITS')
    names = {c.canonical_name: c.id for c in run._accepted.characters}
    mapping = {c.id: names.get('祥林嫂的婆婆' if c.canonical_name == '婆婆' else c.canonical_name)
               for c in story.characters}
    run.accept_current(mapping, expected_fingerprint=run.snapshot()['fingerprint'])
    if hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    DEST.mkdir(mode=0o700, exist_ok=False)
    store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
    store.save(run, expected_revision=0, request_id='accept-source-audited-unit2')
    loaded, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=before['source_sha256'])
    if loaded.snapshot() != run.snapshot():
        raise ValueError('REOPEN_MISMATCH')
    write(DEST / 'snapshot.json', run.snapshot())
    report = {'outcome': 'THIRD_UNIT_ACCEPTED', 'accepted_units': 3, 'model_requests': 0,
        'source_paragraphs': 25, 'spoken_records_checked': 19, 'identity_mapping': mapping,
        'explicit_judgments': [
            '58段原拼写四婢保留；依据52她们问答、54四婶问、57卫老婆子回答及58还问、59她答的连续问答归四婶，不新增另一个女仆。',
            '39婆婆与前单元38来接儿媳的祥林嫂婆婆为连续同一人物；阿牛与贺老六为新身份。',
            '51自言自语是长期反复发言概述，不能伪装为单一现在时刻；42目击者报告、拜年话中往事保留来源层次。',
            '63说话提示没有正文，当前单元零台词，下一单元64的承接仍需核验。'],
        'parent_sha256': hashes, 'full_text_generated': False, 'published': False}
    write(DEST / 'report.json', report)
    return report['outcome']


if __name__ == '__main__':
    print(execute())
