"""Free second-unit source-bound import/profile review using frozen real captures.

Does not relax or invoke the old paid runner's changed-code lock. Instead checks
its immutable evidence and revalidates captures under the new offline contract.
No Provider, accept, generation, publication or paid options.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.agent.character_profile_review import profile_context
from packages.agent.dialogue_replay import scene_context_sha256
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import apply_attribution_import_plan as importer
from scripts import apply_structure_source_plan as source_plan
from scripts import run_natural_10k_attribution as normalization
from scripts.serve_fresh_workflow import ledger_rows

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'notes/reviews/A_NATURAL_10K_UNIT1_ATTRIBUTION_TRIAL_2026-11-30.json'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit1-offline-review-20261130'
read, sha = source_plan.read, source_plan.sha

# Source-specific explicit AGENT judgments, not production rules or model answers.
TRAITS = [
    ('连殳', '冷峭', [48], '第48段是这次谈话词气的冷峭，不要求演员在所有场景保持该态度。'),
    ('连殳', '爱吸烟', [19, 35, 39], '多处吸烟行为有原文依据，仍按各处动作保留，不用全局标签授权在未记载处添动作。'),
    ('连殳', '喜爱孩子', [21, 30], '欢喜与重视孩子是此处所见和概述，保留对应段落，不据标签新添心理、发言或全篇表情。'),
    ('连殳', '被称为新党', [19], '大家虽说是他人称谓而非系统确认的身份，引用保留来源，不变成全局角色定性。'),
    ('我', '失业', [19], '年底我失了职业是时间限定状态，保留事件，不推广为全篇永久身份或个性。'),
    ('我', '爱发议论', [30, 34], '议论非常多主要描述连殳；我第34段任意辩说不足以证明稳定的爱发议论人格。'),
    ('我', '看佛经', [34], '正在看佛经是该阶段活动，原文并说佛理不懂，不改成稳定信仰或持续表演指令。'),
    ('大良', '天真', [22, 31, 33], '对孩子天真的判断来自连殳立论，不能认证每个孩子的内在性格或把争论判成客观事实。'),
    ('大良', '爱争吵', [23, 30], '争吵为孩子们的群体行为，没有明确是哪一位，不能单凭姓名将爱争吵定为大良稳定属性。'),
    ('二良', '天真', [22, 31, 33], '同为连殳对孩子的论点，不把被呼唤的二良直接认证为稳定天真性格。'),
    ('三良', '曾患红斑痧', [30], '听说有一回的疾病是被转述的过去事件，保留来源和时态，不要求演员现在处于病态。'),
    ('房主人', '单身', [26, 27, 28], '婚姻情况来自连殳答话且带时间和推测限定，不推广为跨全文永久人格，房主人未在此现场。'),
    ('房主人', '妻子已故', [28], '他的妻子大概死了三四年了罢是带大概与罢的转述，不能删去不确定性当成无条件背景事实。'),
]


def check_guards(guards):
    if any(sha(ROOT / name) != digest for name, digest in guards.items()):
        raise ValueError('SECOND_UNIT_REVIEW_PARENT_EVIDENCE_CHANGED')


def prepare():
    report = read(REPORT)
    live = ROOT / report['saved_evidence']['directory']
    frozen = read(live / 'plan.json')
    guards = {**frozen['preparation']['guarded_sha256'],
        **{(live / n).relative_to(ROOT).as_posix(): d for n, d in report['saved_evidence']['files_sha256'].items()},
        REPORT.relative_to(ROOT).as_posix(): sha(REPORT),
        report['authorization']['record']: report['authorization']['record_sha256']}
    check_guards(guards)
    ledger = live / 'budget.sqlite'
    config, rows = ledger_rows(ledger)
    expected_charges = report['accounting']['settled_charges_micro_cny']
    if (config != (5861092, json.dumps(frozen['pricing'], sort_keys=True)) or len(rows) != 5
            or [r[2] for r in rows] != expected_charges or any(r[4] != 1 for r in rows)
            or config[0] + sum(r[2] for r in rows) != 5939492
            or sha(ledger) != report['accounting']['latest_ledger_sha256'] or (live / 'STOP.json').exists()):
        raise ValueError('SECOND_UNIT_FIVE_SETTLED_RESPONSES_REQUIRED')
    with sqlite3.connect(ledger.resolve().as_uri() + '?mode=ro', uri=True) as db:
        if db.execute('SELECT digest FROM trial_plan WHERE id=1').fetchone() != (fingerprint(frozen),):
            raise ValueError('SECOND_UNIT_FROZEN_PLAN_BINDING_CHANGED')
    source = ROOT / report['source_and_preparation']['source_reviewed_directory']
    source_value = read(source / 'plan.json')
    parent_report = read(ROOT / 'notes/reviews/A_NATURAL_10K_SECOND_UNIT_SOURCE_REVIEW_2026-11-30.json')
    source_plan.verify_saved(ROOT / parent_report['saved_evidence']['parent'], source_value, source)
    identity = source_value['identity']
    parent = source / 'chapters.sqlite'
    run, revision = ChapterCheckpointStore(parent, read_only=True).load(project_id=identity['project_id'],
        run_id=identity['run_id'], expected_source_sha256=identity['source_sha256'])
    if revision != 3 or fingerprint(run.checkpoint()) != report['source_and_preparation']['checkpoint_sha256']:
        raise ValueError('SECOND_UNIT_SOURCE_BOUNDARY_CHANGED')
    packet = frozen['preparation']
    if packet['checkpoint_sha256'] != fingerprint(run.checkpoint()):
        raise ValueError('SECOND_UNIT_REQUEST_CHECKPOINT_CHANGED')
    core, spans = run._candidate.structure_core, run._current_source()[0]
    records, expected_results = [], []
    for index, scene in enumerate(core.structure.scenes, start=1):
        result = normalization.verify_result(live, packet, index)
        review = read(live / f'review-scene-{index}.json')
        original_request = packet['requests'][index - 1]
        request = {k: original_request[k] for k in ('scene_id', 'messages', 'prompt_version')}
        if (original_request['fingerprint'] != fingerprint(request) or request['scene_id'] != scene.id
                or review['status'] != 'PASS' or review['reviewer'] != 'AGENT'
                or review['human_signoff'] is not False or len(review['reason'].strip()) < 16
                or review['result_sha256'] != sha(live / f'result-scene-{index}.json')
                or review['request_fingerprint'] != original_request['fingerprint']):
            raise ValueError('SECOND_UNIT_REAL_CONTENT_REVIEW_CHANGED')
        path = live / f'structured-scene-{index}-001.json'
        records.append({'scene_id': scene.id, 'capture_name': path.relative_to(ROOT).as_posix(),
            'capture_json': path.read_text(encoding='utf-8'), 'capture_sha256': sha(path),
            'context_sha256': scene_context_sha256(core, spans, scene.id),
            'request': request, 'request_sha256': fingerprint(request)})
        expected_results.append(result['normalized'])
    plan = {'version': 1, 'parent_file_sha256': sha(parent), 'parent_checkpoint_sha256': fingerprint(run.checkpoint()),
        'identity': identity, 'replay': {'records': records, 'unit_context': run.saved_attribution_unit_context()}}
    _, _, imported, _, _ = importer.preview(parent, plan)
    story = imported._candidate.story_structure
    if ([d.model_dump(mode='json') for d in imported._candidate.dialogue_results] != expected_results
            or [(c.canonical_name, t) for c in story.characters for t in c.traits]
            != [(name, trait) for name, trait, _, _ in TRAITS]):
        raise ValueError('SECOND_UNIT_RESULT_OR_PROFILE_SCOPE_CHANGED')
    source_by_index = {s.paragraph_index: s for s in spans}
    ids = {c.canonical_name: c.id for c in story.characters}
    plan['profile_review'] = {'context_fingerprint': profile_context(story, spans), 'decisions': [
        {'character_id': ids[name], 'expected_trait': trait, 'action': 'REMOVE_FROM_GLOBAL_PROFILE',
         'reviewer': 'AGENT', 'reason': reason,
         'citations': [{'span_id': source_by_index[i].id, 'quote': source_by_index[i].normalized_text} for i in indexes]}
        for name, trait, indexes, reason in TRAITS]}
    _, _, reviewed, commands, parent_revision = importer.preview(parent, plan)
    accepted = {c.canonical_name: c for c in run._accepted.characters}
    if ('魏连殳' not in accepted or '连殳' not in accepted['魏连殳'].aliases or '我' not in accepted):
        raise ValueError('SECOND_UNIT_PROJECT_IDENTITY_REGISTRY_CHANGED')
    mapping = {ids['连殳']: accepted['魏连殳'].id, ids['我']: accepted['我'].id,
               **{c.id: None for c in story.characters if c.canonical_name not in ('连殳', '我')}}
    identities = [
        ('连殳', [1, 19, 21], '前篇已具名魏连殳且接受别名连殳；当前延续相识与访问。显式复用项目0002，不照当前0001编号。'),
        ('我', [1, 16, 19, 40], '同篇第一人称叙述者的相识/吊慰/访问连续，显式复用项目0001；不由此选择旁白或画外音。'),
        ('大良', [21, 22, 23], '客厅孩子中被当面呼唤的姓名；前缀五实体中无该人物，拟NEW，不按当前0003与旧祖母合并。'),
        ('二良', [21, 22, 23], '与大良同时被呼唤，但为另一个孩子；拟独立NEW，不按当前0004与族长合并。'),
        ('三良', [30], '只在过去患病的听说中具名，拟NEW来源实体，不推为当次在场或新台词角色，不与村人合并。'),
        ('房主人', [26, 27, 28], '孩子父亲被答话谈及，别名房东有语境依据；拟NEW，未在场，不猜实名或与前篇祖母合并。'),
        ('堂兄', [41, 43, 45, 47], '连殳所谈堂兄为新被提及实体，拟NEW；儿子不因一大一小而自动新增有名在场角色。'),
    ]
    check_guards(guards)
    summary = importer._result(importer.ImportPlan.model_validate(plan), reviewed, commands, parent_revision)
    summary.update({'guarded_parent_files': len(guards), 'current_accounted_micro_cny': 5939492,
        'new_accounted_micro_cny': 0, 'identity_mapping_applied': False,
        'next_identity_decisions': mapping,
        'identity_review_draft': [{'local_character_id': ids[name], 'local_name': name,
            'target_character_id': mapping[ids[name]], 'source_paragraphs': indexes, 'reason': reason}
            for name, indexes, reason in identities],
        'identity_note': 'AGENT完整七项草案：两项REUSE、五项NEW；仅来源审阅建议，未接受或合并，不是编号自动复用。',
        'narrative_layer_review_complete': False, 'raw_traits_and_original_source_preserved': True,
        'old_paid_runner_code_lock_bypassed_or_edited': False,
        'current_replay_is_new_offline_validation_not_original_paid_code_replay': True})
    return parent, plan, summary, guards


async def execute(args):
    parent, plan, summary, guards = prepare()
    storage = 'MEMORY_PREVIEW_NO_FILES_CREATED'
    if args.output:
        await importer.save(parent, plan, args.output)
        storage = 'SAVED_AND_VERIFIED_NEW_PRIVATE_COPY'
    elif args.verify_saved:
        importer.verify_saved(parent, plan, args.verify_saved)
        storage = 'READ_ONLY_SAVED_VERIFICATION'
    check_guards(guards)
    summary['storage_status'] = storage
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--output', type=Path)
    modes.add_argument('--verify-saved', type=Path)
    print(json.dumps(asyncio.run(execute(parser.parse_args(argv))), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
