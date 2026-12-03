"""Free third-unit input, context and source checklist; no model execution.

Only new private preparation files may be saved. Parent acceptance stays 2/7.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import accept_natural_10k_second_unit as parent
from scripts.prepare_analysis_unit_request import capture_request, context_inventory, require_ready
from scripts.prepare_natural_10k_second_unit import citation
from scripts.prepare_natural_10k_second_unit_review import check_guards
from scripts.run_capacity_200k import implementation
from scripts.run_last_ferry import write

ROOT = parent.ROOT
PARENT_REPORT = 'notes/reviews/A_NATURAL_10K_SECOND_UNIT_ACCEPTANCE_2026-11-30.json'
PARENT_REPORT_SHA = 'a8bdfdb28c07c1b5940d77fd73f047195d6200eafc97e2addcb3d35f414a8bf6'
PARENT_CHECKPOINT = 'e1b96cf3ef55d442b0fcc967ba012b2c3c222a163d63b89bbdbe7c18c57e87d1'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit2-prepared-20261130'
CONTRACT = 'notes/contracts/natural_10k_third_unit_preparation_v0.1.md'
sha, read = parent.sha, parent.read


def load_parent():
    check_guards({PARENT_REPORT: PARENT_REPORT_SHA})
    report = read(ROOT / PARENT_REPORT)
    evidence = report['persistence_and_provenance']
    directory = ROOT / evidence['directory']
    parent.verify_saved(directory)
    prepared = read(directory / 'preparation.json')
    guards = {**prepared['guarded_sha256'], PARENT_REPORT: PARENT_REPORT_SHA,
        report['authorization']['record']: report['authorization']['record_sha256'],
        **{f'{evidence["directory"]}/{name}': digest for name, digest in evidence['files_sha256'].items()}}
    check_guards(guards)
    check_guards(report['implementation_sha256'])
    # Identity comes from the parent's reconstructed and verified snapshot, not a caller-supplied ID.
    _, expected, _ = parent.prepare()
    identity = expected.snapshot()
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=identity['project_id'], run_id=identity['run_id'],
        expected_source_sha256=identity['source_sha256'])
    if (revision != 2 or fingerprint(run.checkpoint()) != PARENT_CHECKPOINT
            or run.checkpoint() != expected.checkpoint()):
        raise ValueError('THIRD_UNIT_ACCEPTED_PARENT_CHANGED')
    require_ready(run, unit_index=2, total_units=7)
    return run, guards, report


def review_checklist(run):
    entries = [
        ('UNIT_CONTINUATION', [(50, '他两眼向上凝视，'), (51, '你究竟为什么老不结婚的呢？'),
                                (52, '于是就吸烟，没有回答。')],
         '51至52接续上单元寓里谈话，不因容量边界另造抵达/转场；第二句问题实际问出，但连殳没有回答，不补台词。'),
        ('CHAPTER_NUMBER_AND_REPORT', [(53, '三'), (54, '小报上有匿名人来攻击他'),
                                        (54, '忽然听说他已被校长辞退了。')],
         '三是编号不是独立剧情场景。匿名攻击、流言、原因解释与春天辞退的听说分层，不能让匿名人/校长在场说话。'),
        ('PLANNED_TEACHING_JOB', [(55, '接洽本年秋天到山阳去当教员的事'),
                                  (55, '离他被辞退那时大约快有三个月了')],
         '山阳教职是筹划，不是已经到任或赴山阳；辞退近三月的时间跳跃保留，不混成上一场连续酒后谈话。'),
        ('BOOKSTALL_THEN_VISIT', [(55, '偶然在旧书摊前停留'),
                                  (55, '正是连殳的书。'), (55, '于是我便决意访问连殳去'),
                                  (56, '他的房门关闭著，叫了两声，不见答应。')],
         '书摊看到书、决意访问和实际到门口有先后；不跳过买酒菜，也不把书摊与客厅合成一个地点。贫穷原因包含叙述者推断，不作全局traits。'),
        ('DISTINCT_GRANDMOTHERS', [(5, '可是到四更天竟咽了气'),
                                    (57, '大良们的祖母，那三角眼的胖女人'),
                                    (57, '从对面的窗口探出她花白的头来了')],
         '窗口说话者为大良们祖母，不复用魏连殳已故祖母，不与房主人仅按亲属/住所合并；有发言的女性须按实际输出显式审核身份。'),
        ('DOOR_WINDOW_AND_ROOM', [(59, '一会儿总会回来的。'), (60, '我便推开门走进他的客厅去。'),
                                  (61, '房门一开，一个人悄悄地阴影似的进来了，正是连殳。')],
         '祖母关于回来的话是她的预测，之后连殳实际回来另有来源；门外/对窗交谈与进客厅按连续动作核对，不一段一场。阴影是比喻，不加灯光特效。'),
        ('UNCERTAIN_TIME_AND_LAMP', [(61, '也许是傍晚之故罢'), (80, '他一面点灯，一面冷静地说')],
         '也许傍晚是带不确定性的观察解释，不自动写成确定NIGHT；点灯是实际动作但不证明深夜或时间跳跃。'),
        ('QUOTED_IDIOM_NOT_SPEECH', [(60, '真是“一日不见，如隔三秋”'),
                                    (60, '先前曾经常常围绕著'), (65, '忽而感到一种淡漠的孤寂和悲哀')],
         '成语引号不算人物发言，常态来客是过去背景，孤寂悲哀是叙述者感受；不造内心台词、画外音或全局人物情绪。'),
        ('RETORT_AND_SILENT_CHILDREN', [(68, '你在图谋的职业也还是毫无把握罢？'),
                                        (69, '正想发话'), (70, '却不听得有回答。')],
         '68问句实际说出，69想发话未说，不生成反驳；门外孩子有笑嚷和离去迹象却没有应答原话，不虚构儿童对白或凭大良们分配每个孩子。'),
        ('OPINIONS_AND_METAPHOR', [(72, '你看得人间太坏'), (75, '但有时也这样想。'),
                                   (76, '亲手造了独头茧，将自己裹在里面了')],
         '人物对彼此及世间的判断保持发言归属，不当系统事实；独头茧是比喻不生成蚕茧动作，也不推成永久性格。'),
        ('GRANDMOTHER_RELATIONSHIPS', [(77, '我虽然没有分得她的血液'),
                                       (80, '这祖母，是我父亲的继母；'),
                                       (80, '他的生母，他三岁时候就死去了。')],
         '80明确父亲继母与父亲生母之别；三岁指父亲，不是连殳三岁。不能只按祖母称谓合并，也不能误与大良们祖母相认。'),
        ('REMEMBERING_NOT_PRESENT_FUNERAL', [(78, '我即刻记起他祖母大殓时候的情景来，如在眼前一样。'),
                                            (79, '我总不解你那时的大哭'),
                                            (80, '吃完了一个熏鱼头。')],
         '78回忆感受不变成当场丧礼或默认画外音；79/80当前谈话仍保留，80话中往事与当前点灯吃鱼分层。单元末尾不提前加入后文或替全文作结。'),
    ]
    return [{'id': key, 'citations': [citation(run, i, quote) for i, quote in refs],
             'review_instruction': reason} for key, refs, reason in entries]


def prepare():
    run, guards, report = load_parent()
    before = run.checkpoint()
    spans, chapter_id = run._current_source()
    if ([s.paragraph_index for s in spans] != list(range(51, 81))
            or len('\n\n'.join(s.normalized_text for s in spans)) != 1949):
        raise ValueError('THIRD_UNIT_SOURCE_RANGE_CHANGED')
    request = asyncio.run(capture_request(run, unit_index=2, total_units=7))
    if request['prompt_version'] != 'structure_extract@v0.1.8+chapter-context@v0.3-units':
        raise ValueError('THIRD_UNIT_PROMPT_CONTRACT_CHANGED')
    context = json.loads(request['messages'][1]['content'])['prior_chapter_context']
    inventory = context_inventory(run, context)
    transport = {'messages': DeepSeekProvider._with_schema(
        request['messages'], json.dumps(request['response_schema'], ensure_ascii=False)),
        'response_format': {'type': 'json_object'}}
    envelope = json.dumps(transport, ensure_ascii=False)
    own = [Path(__file__).relative_to(ROOT).as_posix(), CONTRACT,
           'scripts/prepare_analysis_unit_request.py', 'scripts/prepare_natural_10k_second_unit.py']
    implementations = {**implementation(), **report['implementation_sha256'],
                       **{name: sha(ROOT / name) for name in own}}
    checklist = review_checklist(run)
    summary = {'status': 'THIRD_UNIT_REQUEST_PREPARED_REVIEW_REQUIRED',
        'accepted_units': 2, 'total_capacity_units': 7, 'unit_index': 2,
        'source_paragraphs': len(spans), 'source_range': [51, 80], 'normalized_chars': 1949,
        'stage': request['stage'], 'prompt_version': request['prompt_version'], 'parent_revision': 2,
        'parent_checkpoint_sha256': fingerprint(before), 'request_sha256': fingerprint(request),
        'transport_preview_sha256': fingerprint(transport), 'transport_chars': len(envelope),
        'transport_utf8_bytes': len(envelope.encode('utf-8')),
        **{k: inventory[k] for k in ('accepted_prefix_sha256', 'context_sha256', 'context_chars',
                                    'context_paragraphs', 'identity_hints')},
        'omitted_prior_paragraphs': len(inventory['omitted_prior_span_ids']),
        'omitted_identity_hints': len(inventory['omitted_project_character_ids']),
        'checklist_items': len(checklist), 'protected_file_count': len(guards),
        'generated': False, 'published': False, 'human_signoff': False,
        'new_model_calls': 0, 'new_accounted_micro_cny': 0, 'accounted_micro_cny': 5939492,
        'paid_authority': False, 'identity_decisions': None}
    if run.checkpoint() != before:
        raise ValueError('THIRD_UNIT_PREPARATION_CHANGED_PARENT')
    check_guards(guards)
    check_guards(implementations)
    return {'summary': summary, 'chapter_id': chapter_id,
        'request': request, 'transport_preview': transport, 'context_inventory': inventory,
        'review_checklist': checklist, 'reviewer_checklist_sent_to_model': False,
        'guarded_sha256': guards, 'implementation_sha256': implementations}


def verify_saved(directory):
    packet = prepare()
    names = {'preparation.json', 'receipt.json'}
    if (directory.is_symlink() or not directory.is_dir() or directory.stat().st_mode & 0o777 != 0o700
            or {p.name for p in directory.iterdir()} != names
            or any((directory / n).is_symlink() or not (directory / n).is_file()
                   or (directory / n).stat().st_mode & 0o777 != 0o600 for n in names)):
        raise ValueError('THIRD_UNIT_PRIVATE_PREPARATION_FILES_REQUIRED')
    before = {name: sha(directory / name) for name in names}
    receipt = {'status': 'SAVED_OFFLINE_THIRD_UNIT_PREPARATION',
        'preparation_sha256': before['preparation.json'],
        'request_sha256': packet['summary']['request_sha256'],
        'parent_checkpoint_sha256': PARENT_CHECKPOINT, 'new_model_calls': 0, 'new_accounted_micro_cny': 0}
    if (read(directory / 'preparation.json') != packet or read(directory / 'receipt.json') != receipt
            or before != {name: sha(directory / name) for name in names}):
        raise ValueError('THIRD_UNIT_SAVED_PREPARATION_CHANGED')
    check_guards(packet['guarded_sha256'])
    check_guards(packet['implementation_sha256'])
    return {**packet['summary'], 'readback': 'PASS_NO_CALLS_NO_MUTATION'}


def save(directory):
    packet = prepare()
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'preparation.json', packet)
    write(directory / 'receipt.json', {'status': 'SAVED_OFFLINE_THIRD_UNIT_PREPARATION',
        'preparation_sha256': sha(directory / 'preparation.json'),
        'request_sha256': packet['summary']['request_sha256'],
        'parent_checkpoint_sha256': PARENT_CHECKPOINT, 'new_model_calls': 0, 'new_accounted_micro_cny': 0})
    return verify_saved(directory)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--output', type=Path)
    modes.add_argument('--verify-saved', type=Path)
    args = parser.parse_args(argv)
    result = (verify_saved(args.verify_saved) if args.verify_saved else
              save(args.output) if args.output else prepare()['summary'])
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
