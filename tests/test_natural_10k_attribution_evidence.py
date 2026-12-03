"""Opt-in readback of the seven paid responses; never send or accept a request."""
import json
import os

import pytest

from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_natural_10k_attribution as trial

pytestmark = pytest.mark.skipif(
    os.environ.get('NATURAL_10K_ATTRIBUTION_EVIDENCE') != '1',
    reason='private saved seven-attribution-response evidence opt-in',
)


def forbidden(*args, **kwargs):
    raise AssertionError('SAVED_ATTRIBUTION_MUST_NOT_CALL_PROVIDER')


@pytest.fixture
def saved(monkeypatch):
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    directory = trial.OUTPUT
    before = {path: trial.sha(path) for path in directory.iterdir()}
    frozen = trial.read(directory / 'plan.json')
    _, packet = trial.prepare()
    assert frozen['preparation'] == packet
    assert len(packet['guarded_sha256']) == 55
    results = [trial.verify_result(directory, packet, index) for index in range(1, 8)]
    yield directory, frozen, packet, results
    trial.check_guards(packet['guarded_sha256'])
    assert {path: trial.sha(path) for path in directory.iterdir()} == before


def test_all_seven_results_have_explicit_source_review_not_human_signoff(saved):
    directory, _, packet, results = saved
    verified = trial.verify_saved(directory, packet)
    assert verified['status'] == 'READBACK_VERIFIED_NO_CALLS'
    assert verified['stopped'] is False
    assert len(verified['scenes']) == 7
    assert all(scene['review'] == 'PASS' for scene in verified['scenes'])
    assert [len(result['normalized']['dialogue_lines']) for result in results] == [0, 1, 0, 3, 0, 0, 1]
    assert all(not result['normalized']['pending_review_ids'] for result in results)
    for index in range(1, 8):
        review = trial.read(directory / f'review-scene-{index}.json')
        assert review['reviewer'] == 'AGENT' and review['human_signoff'] is False
        assert review['result_sha256'] == trial.sha(directory / f'result-scene-{index}.json')
        assert review['reason'].strip()


def test_four_character_lines_match_prespecified_source_quotes_without_oracle(saved):
    _, _, packet, results = saved
    audit = trial.read(trial.ROOT / 'data/real_acceptance/natural-10k-content-draft-20261129/speech_audit.json')
    assert audit['oracle_sent_to_provider'] is False
    actual = [line for result in results for line in result['normalized']['dialogue_lines']
              if line['speaker_type'] == 'CHARACTER']
    expected = audit['expected_direct_speech']
    assert len(actual) == len(expected) == 4
    assert [(line['scene_id'], line['speaker_id'], line['text']) for line in actual] == [
        (item['scene_id'], item['expected_speaker_id'], item['citation']['quote']) for item in expected]
    spans = {span['id']: span for span in packet['source_spans']}
    for line, item in zip(actual, expected, strict=True):
        citation = item['citation']
        assert citation['span_id'] in line['source_span_ids']
        assert spans[citation['span_id']]['normalized_text'][citation['start']:citation['end']] == line['text']
    assert not ({item['citation']['quote'] for item in audit['not_separate_lines']} & {line['text'] for line in actual})
    assert actual[2]['speaker_id'].endswith(':0005')  # Whole nested quotation belongs to the group.
    for request in packet['requests']:
        payload = json.loads(request['messages'][1]['content'])
        assert not ({'expected_direct_speech', 'speech_audit', 'narrative_reviews', 'traits', 'role_type'} & payload.keys())
        assert all(not ({'traits', 'role_type', 'review_answer'} & cast.keys()) for cast in payload['cast'])


def test_extra_narrator_source_is_not_a_fifth_character_quote_or_voiceover_approval(saved):
    directory, _, packet, results = saved
    extra = [line for result in results for line in result['normalized']['dialogue_lines']
             if line['speaker_type'] != 'CHARACTER']
    assert len(extra) == 1
    line = extra[0]
    assert line['speaker_type'] == 'NARRATOR' and line['speaker_id'] is None
    assert line['scene_id'] == packet['story']['scenes'][3]['id']
    span = packet['source_spans'][10]
    assert line['source_span_ids'] == [span['id']]
    assert line['text'] in span['normalized_text']
    assert line['text'].startswith('都可以就是照旧')
    assert line['text'].endswith('便欣欣然聚满了一堂前。')
    raw = trial.read(directory / 'structured-scene-4-001.json')['response']['lines'][2]
    assert '需确认是否应保留为叙述声音' in raw['review_reason']
    review = trial.read(directory / 'review-scene-4.json')
    assert '不批准口播或画外音' in review['reason']
    assert '区分解释与事件' in review['reason']


def test_seven_actual_traces_settle_against_bound_ledger_under_all_limits(saved):
    directory, frozen, _, results = saved
    config, rows = trial.ledger_rows(directory / 'budget.sqlite')
    assert config[0] == trial.CARRY == 5790336
    assert len(rows) == frozen['authority']['max_new_requests'] == 7
    assert frozen['max_output_tokens'] == 4096
    assert frozen['sdk_retries'] == 0 and frozen['automatic_json_repair'] is False
    assert [row[1] for row in rows] == frozen['request_reservations_micro_cny']
    for index, (row, result) in enumerate(zip(rows, results, strict=True), 1):
        trace, = result['traces']
        assert trace['stage'] == 'ATTRIBUTE_DIALOGUE' and trace['model'] == 'deepseek-flash'
        assert trace['prompt_version'] == 'dialogue_attribute@v0.1.4'
        assert trace['ok'] is True and trace['repaired'] is False and trace['finish_reason'] == 'stop'
        assert trace['latency_ms'] > 0 and trace['request_id']
        assert trace['total_tokens'] == trace['prompt_tokens'] + trace['completion_tokens']
        assert 0 < trace['completion_tokens'] <= 4096 and trace['prompt_tokens'] <= row[3]
        assert row[0] == index and row[4] == 1
        assert row[2] == trace['prompt_tokens'] * 2 + trace['completion_tokens'] * 8
        assert result['budget']['new_attempts'] == result['budget']['settled_attempts'] == index
        assert result['budget']['accounted_cny'] == (config[0] + sum(r[2] for r in rows[:index])) / 1000000
    assert sum(row[2] for row in rows) == 38820 < trial.LIMIT
    assert config[0] + sum(row[2] for row in rows) == 5829156 < min(trial.ROUND_CEILING, trial.TOTAL_CEILING)
    assert results[-1]['budget']['actual_invoice_verified'] is False


@pytest.mark.asyncio
async def test_attribution_evidence_does_not_accept_or_generate_stored_candidate(saved):
    directory, frozen, packet, results = saved
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=packet['project_id'], run_id=packet['run_id'], expected_source_sha256=packet['source_sha256'])
    before = run.checkpoint()
    snapshot = run.snapshot()
    assert revision == 1 and snapshot['require_structure_review'] is True
    assert len(snapshot['analysis_units']['units']) == 7 and snapshot['analysis_units']['accepted_units'] == 0
    assert snapshot['candidate']['dialogue_results'] == [] and snapshot['receipts'] == []
    assert run.generation_result() is None and not snapshot['publication_allowed']
    assert all(not result['applied_to_session'] and not result['published'] for result in results)
    assert all(frozen[key] is False for key in ('acceptance_allowed', 'generation_allowed', 'publication_allowed'))
    assert sum(len(character['traits']) for character in packet['story']['characters']) == 9
    with pytest.raises(ValueError, match='LOCAL_REVIEW_REQUIRED'):
        run.accept_current({}, expected_fingerprint=snapshot['fingerprint'])
    with pytest.raises(ValueError, match='ALL_CHAPTERS_MUST_BE_ACCEPTED'):
        await run.generate_candidate(None, expected_fingerprint=snapshot['fingerprint'], target_format='STAGE')
    assert run.checkpoint() == before


@pytest.mark.parametrize('index', [1, 7, 8])
@pytest.mark.asyncio
async def test_readback_cannot_repeat_a_scene_or_start_an_eighth_request(saved, index):
    directory, _, packet, _ = saved
    with pytest.raises(ValueError, match='NO_REPEAT_OR_RETRY|ONLY_FIRST_UNIT_SEVEN_SCENES_ALLOWED'):
        await trial.run_scene(directory, packet, index, factory=forbidden)


def test_all_private_records_and_frozen_implementation_remain_bound(saved):
    directory, frozen, packet, _ = saved
    assert directory.stat().st_mode & 0o777 == 0o700
    assert len(list(directory.iterdir())) == 32
    assert all(path.stat().st_mode & 0o777 == 0o600 for path in directory.iterdir())
    assert not (directory / 'STOP.json').exists()
    assert frozen['authority']['granted'] is True and frozen['authority']['first_failure_stop'] is True
    assert frozen['authority']['parent_ledger_sha256'] == trial.LEDGER_HASH
    assert all(trial.sha(trial.ROOT / name) == digest for name, digest in packet['implementation'].items())
