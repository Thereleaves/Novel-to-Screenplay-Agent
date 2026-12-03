"""Offline successor delivery; preserve v1, raw candidate and all paid evidence."""
import argparse
import json
import shutil
import zipfile

from scripts.review_natural_10k_performance import frozen_checkpoint, prepare, validate_actions
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, fingerprint, read, sha
from scripts.verify_performance_bundle import coverage, verify

OUT = DIRECTORY / 'final-performance-v2'
OLD = DIRECTORY / 'final-performance'


def prepare_v2():
    state, receipt = prepare()
    if state != read(OLD / 'performance-state.json'):
        raise ValueError('V1_REPRODUCTION_FAILED')
    action = next(a for a in state['performance_review']['actions'] if a['block_id'].endswith(':0008:0005'))
    original = action['text']
    # Quoted frozen input is not third-person stage narration or invented dialogue.
    quote = '但是世事升沉无定，失意人也不会我一投名片，'
    if not any(quote in s['normalized_text'] for s in state['source_spans']):
        raise ValueError('SOURCE_QUOTE_CHANGED')
    action['text'] = f'【背景原文·非口播】“{quote}”'
    action['note'] = ('v2撤回未经权威底本支持的缺文判断和新增省略号；争议衔接逐字引用冻结输入，'
                      '引文中的“我”指申飞，不是新增演员台词。相邻接见动作仍保留；不声称原文已校勘。')
    heading = next(b for s in state['generation_result']['candidate']['screenplay']['scenes']
                   for b in s['blocks'] if b['id'].endswith(':0012:0001'))
    if heading['text'] != '场景 - 我的寓里 - 未知':
        raise ValueError('HEADING_CHANGED')
    state['delivery_heading_reviews'] = [{'block_id': heading['id'], 'before': heading['text'],
        'text': '场景 - 申飞的寓里 - 未知',
        'reason': '仅此单元叙述者所在地标题改第三人称，与正文申飞一致；不改角色对白。'}]
    state['delivery_revision'] = {'edition': 'v2', 'parent_state_sha256': sha(OLD / 'performance-state.json'),
        'body_revision': {'block_id': action['block_id'], 'v1_text': original, 'v2_text': action['text']},
        'semantic_acceptance': 'PENDING', 'windows_word_acceptance': 'PENDING'}
    receipt['source_caveats'][0] = '冻结输入第19段衔接按原文引用保留，不认定缺文，不作权威底本认证。'
    receipt['edition'] = 'v2'
    validate_actions(state, state['performance_review']['actions'])
    report = coverage(state)
    checkpoint = frozen_checkpoint(state, receipt)
    if fingerprint(checkpoint) != receipt['checkpoint_sha256']:
        raise ValueError('CHECKPOINT_CHANGED')
    OUT.mkdir(mode=0o700, exist_ok=False)
    write(OUT / 'performance-state.json', state)
    write(OUT / 'review-receipt.json', receipt)
    write(OUT / '最终稿覆盖与顺序报告.json', report)
    evidence = OUT / 'evidence'
    evidence.mkdir(mode=0o700)
    for name in receipt['frozen_inputs']:
        target = evidence / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(DIRECTORY / name, target)
    shutil.copyfile(OLD / 'performance-state.json', evidence / 'v1-state.json')
    shutil.copyfile(OLD / 'export-receipt.json', evidence / 'v1-receipt.json')
    write(evidence / 'checkpoint.json', checkpoint)
    print(json.dumps({'prepared': str(OUT), 'new_model_calls': 0, 'report_status': report['status']}))


def package(out=OUT):
    payload = out / 'portable'
    payload.mkdir(mode=0o700, exist_ok=False)
    for path in (out / 'word').glob('*.docx'):
        shutil.copyfile(path, payload / path.name)
    for pattern in ('*.html', '*.txt'):
        for path in out.glob(pattern):
            shutil.copyfile(path, payload / path.name)
    for source, target in [('performance-state.json', '完整追溯.json'),
                           ('export-receipt.json', '验收记录.json'),
                           ('rendered-documents.json', 'rendered-documents.json'),
                           ('最终稿覆盖与顺序报告.json', '最终稿覆盖与顺序报告.json')]:
        shutil.copyfile(out / source, payload / target)
    if (out / 'semantic-review.json').exists():
        shutil.copyfile(out / 'semantic-review.json', payload / 'semantic-review.json')
    shutil.copytree(out / 'evidence', payload / 'evidence')
    shutil.copyfile(DIRECTORY / 'delivery/literal-coverage.json', payload / '原候选逐字覆盖检查.json')
    shutil.copyfile(DIRECTORY.parents[2] / 'scripts/verify_performance_bundle.py', payload / 'verify_bundle.py')
    files = {p.relative_to(payload).as_posix(): sha(p) for p in sorted(payload.rglob('*')) if p.is_file()}
    write(payload / 'manifest.json', {'schema': 'performance-bundle-v2', 'files': files,
        'hash_algorithm': 'SHA256 of raw file bytes',
        'checkpoint_algorithm': 'SHA256 UTF-8 json.dumps(ensure_ascii=False,sort_keys=True,separators=(comma,colon))',
        'trust': 'Self-contained consistency only; not independent authenticity or semantic certification.'})
    result = verify(payload)
    edition = read(out / 'review-receipt.json')['edition']
    archive = out / f'孤独者-万字全文最终候选包-{edition}.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as bundle:
        for p in sorted(payload.rglob('*')):
            if p.is_file():
                bundle.write(p, p.relative_to(payload).as_posix())
    print(json.dumps({'archive': str(archive), 'sha256': sha(archive), **result}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'package'))
    args = parser.parse_args()
    prepare_v2() if args.action == 'prepare' else package()
