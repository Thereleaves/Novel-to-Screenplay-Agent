"""Read-only saved live tail/composite; assertions are not human signoff."""
import os

import pytest

from packages.agent.narrative_output_review import build_output_review
from packages.agent.single_scene_execution import _validate
from packages.agent.validation import derive_rolebook
from packages.domain import CanonicalScreenplay
from packages.infra.llm import DeepSeekProvider
from scripts import run_kong_yiji_generation_tail as tail
from scripts.serve_fresh_workflow import ledger_rows

pytestmark = pytest.mark.skipif(os.environ.get('KONG_ASSEMBLY_EVIDENCE') != '1',
                               reason='private completed seven-scene composite opt-in')


@pytest.fixture
def evidence(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('READBACK_MUST_NOT_CREATE_PROVIDER')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    report = tail.read(tail.ROOT / 'notes/reviews/A_KONG_YIJI_GENERATION_TAIL_2026-11-29.json')
    paths = {tail.OUTPUT / name: digest for name, digest in report['frozen_sha256'].items()}
    parent = tail.read(tail.REPORT)
    paths.update({tail.PARENT / name: digest for name, digest in parent['frozen_sha256'].items()})
    assert {p: tail.sha(p) for p in paths} == paths
    run, packet, parent_plan, prefix = tail.inputs()
    frozen = tail.read(tail.OUTPUT / 'plan.json')
    assert frozen == tail.plan(run, packet, parent_plan, prefix)
    saved = tail.read(tail.OUTPUT / 'assembled-result.json')
    yield run, packet, frozen, prefix, saved
    assert {p: tail.sha(p) for p in paths} == paths


def test_all_seven_original_candidates_revalidate_without_rebinding_or_calls(evidence):
    run, packet, frozen, prefix, saved = evidence
    records = [*prefix, *[tail.validate_record(tail.OUTPUT, i, frozen, run, packet,
        prompt_version='v0.1.16') for i in (5, 6, 7)]]
    assert saved['origins'] == [origin for _, origin in records]
    assert saved['screenplay']['scenes'] == [c.screenplay.scenes[0].model_dump(mode='json') for c, _ in records]
    assert [o['screenplay_prompt_version'] for o in saved['origins']] == ['v0.1.15'] * 4 + ['v0.1.16'] * 3
    assert saved['assembly_model_calls'] == 0
    assert run.generation_result() is None and saved['not_a_current_prompt_cache_or_published_session']
    assert saved['human_signoff'] is saved['publication_allowed'] is saved['performance_export_ready'] is False


def test_whole_rolebooks_validation_and_narrative_packets_rebuild_identically(evidence):
    run, packet, _, _, saved = evidence
    screenplay = CanonicalScreenplay.model_validate(saved['screenplay'])
    books = [derive_rolebook(screenplay, b['character_id']) for b in saved['rolebooks']]
    assert len(books) == 4 and [b.model_dump(mode='json') for b in books] == saved['rolebooks']
    report = _validate(run._accepted, run._spans, screenplay, books)
    assert report.passed and report.model_dump(mode='json') == saved['validation']
    assert {'SOURCE_ORDER_PARTIAL', 'SOURCE_ORDER_SCOPE_LIMITED'} <= {i.issue_code for i in report.issues}
    packets = [build_output_review(s, [p for p in run._spans if p.id in s.source_span_ids],
        packet['narrative_reviews'][s.id], output)
        for s, output in zip(run._accepted.scenes, screenplay.scenes, strict=True)]
    assert packets == saved['output_review_packets']
    assert all(p['semantic_approval'] is False for p in packets)


def test_full_paragraph_and_line_coverage_keeps_repeated_lines_and_uncertainty(evidence):
    run, _, _, _, saved = evidence
    scenes = saved['screenplay']['scenes']
    blocks = [b for s in scenes for b in s['blocks']]
    assert len(scenes) == 7 and len(run._spans) == 13
    assert {p for b in blocks for p in b['source_span_ids']} == {s.id for s in run._spans}
    bound = [b for b in blocks if b['line_id']]
    assert [b['line_id'] for b in bound] == [d.id for d in run._accepted.dialogues]
    assert len(bound) == len({b['line_id'] for b in bound}) == 37
    assert sum(b['block_type'] == 'DIALOGUE' for b in bound) == 35
    assert sum(b['block_type'] == 'ACTION' for b in bound) == 2
    assert [b['text'] for b in bound] == [d.text for d in run._accepted.dialogues]
    # Pin the concrete saved response regression; no guarantee for unseen inputs.
    assert scenes[4]['blocks'][4]['text'] == '一个喝酒的人说道，'
    assert scenes[4]['blocks'][4]['transformation_type'] == 'QUOTE'
    assert sum(b['text'] == '温一碗酒。' for b in scenes[5]['blocks']) == 2
    assert sum(b['text'] == '孔乙己还欠十九个钱呢！' for b in scenes[6]['blocks']) == 2
    assert scenes[6]['blocks'][-1]['text'] == '我到现在终于没有见——大约孔乙己的确死了。'


def test_three_settled_calls_complete_marker_and_old_stop_are_preserved(evidence):
    config, rows = ledger_rows(tail.OUTPUT / 'budget.sqlite')
    assert config[0] == 5675598 and len(rows) == 3 and all(row[4] == 1 for row in rows)
    assert [row[2] for row in rows] == [27094, 26316, 15224]
    assert config[0] + sum(row[2] for row in rows) == 5744232
    complete = tail.read(tail.OUTPUT / 'COMPLETE.json')
    assert complete['assembled_result_sha256'] == tail.sha(tail.OUTPUT / 'assembled-result.json')
    assert complete['new_paid_requests'] == 3 and complete['assembly_model_calls'] == 0
    assert not (tail.OUTPUT / 'STOP.json').exists()
    assert (tail.PARENT / 'STOP.json').exists()
    with pytest.raises(ValueError, match='TRIAL_ALREADY_COMPLETE'):
        tail.ready()
