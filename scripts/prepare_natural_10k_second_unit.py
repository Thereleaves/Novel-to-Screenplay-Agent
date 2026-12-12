"""Prepare the next real analysis request offline, without modifying its parent.

Capture the actual Session/context adapter boundary on a disposable clone.
No online Provider, model response, attribution, acceptance, generation or budget.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from copy import deepcopy
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_context import UNIT_VERSION, encode
from packages.agent.structure_normalization import RawStoryStructure
from packages.infra.llm import DeepSeekProvider
from packages.prompts import structure_extract_v0_1 as prompt
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import accept_natural_10k_first_unit as parent
from scripts.run_last_ferry import write

ROOT = parent.ROOT
PARENT_REPORT = 'notes/reviews/A_NATURAL_10K_FIRST_UNIT_ACCEPTANCE_2026-11-29.json'
PARENT_REPORT_SHA = '14835fb71c83d1a52f8fdf2f38d92cc818c5cc2183ecb939e9a4a5bcd24483cd'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit1-prepared-20261130'
CONTRACT = 'notes/contracts/natural_10k_second_unit_preparation_v0.1.md'
sha, read, check_guards = parent.sha, parent.read, parent.check_guards


class _PreviewCaptured(BaseException):
    """Internal offline control flow; never persisted as a runtime failure."""


def require_ready(run):
    value = run.snapshot()
    units = value.get('analysis_units', {})
    if (units.get('accepted_units') != 1 or units.get('current_unit_index') != 1
            or len(units.get('units', [])) != 7 or value.get('require_structure_review') is not True
            or value['status'] != 'PENDING' or value['candidate'] is not None or value['error']
            or value['publication_allowed'] or run.generation_result() is not None):
        raise ValueError('SECOND_UNIT_ACCEPTED_PARENT_REQUIRED')
    return value


async def capture_request(run):
    """Observe the production entry point; discard all preview process state."""
    require_ready(run)
    checkpoint = deepcopy(run.checkpoint())
    clone = ChapterAnalysisSession.from_checkpoint(checkpoint)
    captured = []

    class Capture:
        async def generate_json(self, **kwargs):
            if (captured or kwargs['stage'] != 'EXTRACT_STRUCTURE'
                    or kwargs['response_model'] is not RawStoryStructure):
                raise ValueError('UNEXPECTED_PREVIEW_REQUEST')
            captured.append({key: deepcopy(kwargs[key]) for key in
                             ('stage', 'model_tier', 'prompt_version', 'messages')})
            captured[0]['response_schema'] = kwargs['response_model'].model_json_schema()
            raise _PreviewCaptured()

    try:
        await clone.analyze_next(Capture())
    except _PreviewCaptured:
        pass
    finally:
        if run.checkpoint() != checkpoint:
            raise ValueError('PREVIEW_MODIFIED_PARENT')
    if len(captured) != 1:
        raise ValueError('EXACTLY_ONE_OFFLINE_PREVIEW_REQUIRED')
    request = captured[0]
    spans, _ = run._current_source()
    payload = json.loads(request['messages'][1]['content'])
    if (payload != {**prompt.build_payload(spans), 'prior_chapter_context': run._context(None).context}
            or request['prompt_version'] != f'{prompt.PROMPT_ID}@{prompt.PROMPT_VERSION}+{UNIT_VERSION}'
            or request['model_tier'] != 'fast'):
        raise ValueError('SECOND_UNIT_REQUEST_SCOPE_CHANGED')
    return request


def citation(run, paragraph_index, quote):
    current, _ = run._current_source()
    allowed = {s.id for s in current} | {
        sid for scene in run.snapshot()['accepted_structure']['scenes'] for sid in scene['source_span_ids']}
    matching = [s for s in run._spans if s.paragraph_index == paragraph_index]
    if len(matching) != 1 or matching[0].id not in allowed:
        raise ValueError('REVIEW_CITATION_OUTSIDE_ACCEPTED_OR_CURRENT_SOURCE')
    span = matching[0]
    if not quote or span.normalized_text.count(quote) != 1:
        raise ValueError('REVIEW_QUOTE_NOT_UNIQUE')
    start = span.normalized_text.index(quote)
    return {'span_id': span.id, 'paragraph_index': paragraph_index, 'quote': quote,
            'start': start, 'end': start + len(quote),
            'scope': 'CURRENT_UNIT' if span.id in {s.id for s in current} else 'ACCEPTED_PRIOR'}


def review_checklist(run):
    # Source-bound AGENT reading, kept outside the outgoing model messages.
    entries = [
        ('UNIT_START', [(18, '二'), (19, '我们第三次相见就在这年的冬初，S城的一个书铺子里'),
                        (19, '但使我们接近起来的，是在这年底我失了职业之后。')],
         ('首段含冬初书铺相遇、年底后交往及客厅事件；不得从上一单元吊慰直接继承地点或时刻。'
          '同段多个时点受段落区间表达限制，收到结果后核对分场、叙事层次及不确定性。')),
        ('RECURRING_AND_CURRENT', [(21, '四个男女孩子闯进来了。'),
                                   (30, '时常自命为“不幸的青年”或是“零余者”'),
                                   (31, '有一天特地乘机对我说。')],
         '孩子来访、日常来客概述和有一天的争论不可机械合为同一现场；背景评价不直接成为全局traits。'),
        ('THREE_MONTHS_LATER', [(36, '这仇恨是历了三月之久才消释的。'),
                                (36, '其时是在我的寓里的酒后')],
         '明确经过三月并转到叙述者寓里；核对相邻场景边界，不因同样两人谈话而忽略转场。'),
        ('NARRATOR_AND_WEI', [(1, '我和魏连殳相识一场'), (19, '我便常常访问连殳去。')],
         '我与连殳有前文同源线索，但当前local ID须等待模型输出；逐一显式REUSE，不自动按序或同名合并。'),
        ('DISTINCT_GRANDMOTHERS', [(5, '可是到四更天竟咽了气'),
                                  (26, '他们都没有母亲，只有一个祖母。'),
                                  (30, '孩子们的祖母')],
         ('连殳已去世的祖母与房主孩子们的祖母不是同一关系实体；不得复用旧祖母ID。'
          '只被谈及者不自动成为当前场景在场人物。')),
        ('NAMED_CHILDREN_AND_LANDLORD', [(22, '大良，二良，都来！'),
                                        (26, '是房主人的。'), (30, '三良发了红斑痧')],
         ('现场孩子、称呼、大良二良和转述中的三良分别核对；四个孩子不凭数量虚构姓名。'
          '房主被谈及不等于在场，孩子们是否采用群体/个体实体需依据实际输出审阅。')),
        ('MENTIONED_RELATIVES', [(43, '是我的堂兄和他的小儿子。'),
                                 (45, '说是来和我商量，就要将这孩子过继给我的。'),
                                 (47, '他们父子的一生的事业是在逐出那一个借住著的老女工。')],
         ('堂兄父子在连殳寓里被谈及，未写他们在当前酒后谈话现场；过继是意图，逐出含说话人判断。'
          '不要把他们与父亲、村人或族长自动合并，不把意图补成已执行事件。')),
        ('UNSPOKEN_AND_INFERRED', [(29, '终于不好开口。'),
                                   (36, '但这不过是我的推测。'), (39, '他却似乎并不介意')],
         '未问出口的问题不能抽成对白；推测、似乎和主观评价保留来源与不确定性，不能变成确定动作或性格。'),
        ('NESTED_STREET_REPORT', [(37, '街上看见一个很小的小孩，拿了一片芦叶指著我道：杀！')],
         '整句为连殳当前叙述，街上小孩的杀属于话中转述；不得重复成当前小孩的一句现场台词。'),
        ('DISTINCT_BEREAVEMENT_MEMORIES', [(49, '譬如，你那年大哭的时候'),
                                          (50, '我父亲死去之后，因为夺我屋子')],
         '我提及丧礼、连殳接着追忆父死后的夺屋，不是同一次哭泣；不能把童年事件改成当前现场或祖母丧礼。'),
    ]
    return [{'id': key, 'citations': [citation(run, i, quote) for i, quote in refs],
             'review_instruction': reason} for key, refs, reason in entries]


def load_parent():
    check_guards({PARENT_REPORT: PARENT_REPORT_SHA})
    report = read(ROOT / PARENT_REPORT)
    evidence = report['real_evidence']
    directory = ROOT / evidence['directory']
    parent.verify_saved(directory)
    packet = read(directory / 'preparation.json')
    guards = {**packet['guarded_sha256'], PARENT_REPORT: PARENT_REPORT_SHA,
              **{f'{evidence["directory"]}/{name}': digest
                 for name, digest in evidence['files_sha256'].items()}}
    implementation = {**packet['implementation_sha256'], **report['implementation_sha256']}
    check_guards(guards)
    check_guards(implementation)
    summary = report['summary']
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=summary['project_id'], run_id=summary['run_id'],
        expected_source_sha256=summary['source_sha256'])
    if revision != 3 or fingerprint(run.checkpoint()) != summary['accepted_checkpoint_sha256']:
        raise ValueError('SECOND_UNIT_PARENT_CHECKPOINT_CHANGED')
    require_ready(run)
    return run, guards, implementation


def prepare():
    run, guards, implementation = load_parent()
    source, chapter_id = run._current_source()
    if ([s.paragraph_index for s in source] != list(range(19, 51))
            or len('\n\n'.join(s.normalized_text for s in source)) != 1986):
        raise ValueError('SECOND_UNIT_SOURCE_RANGE_CHANGED')
    request = asyncio.run(capture_request(run))
    # This archived preparation, unlike the reusable preview, is version-pinned.
    if request['prompt_version'] != 'structure_extract@v0.1.8+chapter-context@v0.3-units':
        raise ValueError('SECOND_UNIT_REQUEST_SCOPE_CHANGED')
    context = json.loads(request['messages'][1]['content'])['prior_chapter_context']
    # Pure static builder used by the current Provider. No client is constructed.
    transport = {'messages': DeepSeekProvider._with_schema(
        request['messages'], json.dumps(request['response_schema'], ensure_ascii=False)),
        'response_format': {'type': 'json_object'}}
    envelope = json.dumps(transport, ensure_ascii=False)
    own = [Path(__file__).relative_to(ROOT).as_posix(), CONTRACT]
    implementation.update({name: sha(ROOT / name) for name in own})
    summary = {'status': 'SECOND_UNIT_REQUEST_PREPARED_REVIEW_REQUIRED',
        'accepted_units': 1, 'total_capacity_units': 7, 'unit_index': 1,
        'source_paragraphs': len(source), 'source_range': [19, 50], 'normalized_chars': 1986,
        'stage': request['stage'], 'prompt_version': request['prompt_version'],
        'request_sha256': fingerprint(request), 'parent_revision': 3,
        'transport_preview_sha256': fingerprint(transport), 'transport_chars': len(envelope),
        'transport_utf8_bytes': len(envelope.encode('utf-8')),
        'parent_checkpoint_sha256': fingerprint(run.checkpoint()),
        'context_sha256': fingerprint(context), 'context_chars': len(encode(context)),
        'context_paragraphs': len(context['source_excerpts']),
        'omitted_prior_paragraphs': context['omitted_paragraphs'],
        'identity_hints': len(context['characters']), 'omitted_identity_hints': context['omitted_characters'],
        'checklist_items': 10, 'protected_file_count': len(guards),
        'generated': False, 'published': False, 'human_signoff': False,
        'new_model_calls': 0, 'new_accounted_micro_cny': 0, 'accounted_micro_cny': 5829156,
        'paid_authority': False}
    result = {'summary': summary, 'chapter_id': chapter_id,
        'request': request, 'transport_preview': transport, 'review_checklist': review_checklist(run),
        'reviewer_checklist_sent_to_model': False, 'identity_decisions': None,
        'guarded_sha256': guards, 'implementation_sha256': implementation}
    check_guards(guards)
    return result


def verify_saved(directory):
    packet = prepare()
    names = {'preparation.json', 'receipt.json'}
    if (directory.is_symlink() or {p.name for p in directory.iterdir()} != names
            or directory.stat().st_mode & 0o777 != 0o700
            or any((directory / name).is_symlink() or not (directory / name).is_file()
                   or (directory / name).stat().st_mode & 0o777 != 0o600 for name in names)):
        raise ValueError('SECOND_UNIT_PRIVATE_FILE_SET')
    before = {name: sha(directory / name) for name in names}
    receipt = {'status': 'SAVED_OFFLINE_SECOND_UNIT_PREPARATION',
               'preparation_sha256': before['preparation.json'],
               'request_sha256': packet['summary']['request_sha256'],
               'new_model_calls': 0, 'new_accounted_micro_cny': 0}
    if (read(directory / 'preparation.json') != packet or read(directory / 'receipt.json') != receipt
            or before != {name: sha(directory / name) for name in names}):
        raise ValueError('SECOND_UNIT_SAVED_PREPARATION_CHANGED')
    check_guards(packet['guarded_sha256'])
    check_guards(packet['implementation_sha256'])
    return {**packet['summary'], 'readback': 'PASS_NO_CALLS_NO_MUTATION'}


def save(directory):
    packet = prepare()
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'preparation.json', packet)
    write(directory / 'receipt.json', {'status': 'SAVED_OFFLINE_SECOND_UNIT_PREPARATION',
        'preparation_sha256': sha(directory / 'preparation.json'),
        'request_sha256': packet['summary']['request_sha256'],
        'new_model_calls': 0, 'new_accounted_micro_cny': 0})
    return verify_saved(directory)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--output', type=Path)
    group.add_argument('--verify-saved', type=Path)
    args = parser.parse_args(argv)
    result = (verify_saved(args.verify_saved) if args.verify_saved else
              save(args.output) if args.output else prepare()['summary'])
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
