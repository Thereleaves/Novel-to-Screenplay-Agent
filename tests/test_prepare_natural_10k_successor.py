import copy
import json
import os

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.agent.vs1a import VS1AExecutionError
from packages.infra.llm import DeepSeekProvider
from scripts import prepare_natural_10k_successor as prep
from scripts.run_capacity_200k import PRICING


def text():
    # Synthetic engineering fixture, not literary-quality evidence.
    return '\n\n'.join(f'第{i}处，甲停在门前。' + '风吹过庭院，树影摇动。' * 8 for i in range(130))


def test_complete_input_coverage_identical_source_no_fake_scenes_or_authority():
    source = text()
    run, packet = prep.input_plan(source)
    old = prep.fresh(source, max_chars=6000)
    assert packet['non_whitespace_characters'] >= 10000
    assert run._spans == old._spans
    assert packet['source_sha256'] == old.snapshot()['source_sha256']
    assert len(run._units) > len(old._units)
    assert [sid for u in run._units for sid in u.source_span_ids] == [s.id for s in run._spans]
    assert all(u.normalized_chars <= 2000 for u in run._units)
    assert packet['accepted_units'] == packet['model_calls'] == 0
    assert not packet['old_analysis_reused'] and not packet['old_scene_cache_reused']
    assert not packet['generated_screenplay'] and not packet['paid_execution_authorized']
    assert not packet['later_analysis_requests_frozen']
    assert run.generation_result() is None


def test_multiline_quote_remains_atomic_and_oversize_is_not_truncated():
    source = '背景。' * 430 + '\n\n“' + '甲' * 200 + '\n\n“' + '乙' * 200 + '”\n\n结尾。'
    run, _ = prep.input_plan(source)
    assert any(run._spans[1].id in u.source_span_ids and run._spans[2].id in u.source_span_ids for u in run._units)
    with pytest.raises(ValueError, match='ATOMIC_GROUP_TOO_LARGE'):
        prep.input_plan('“' + '甲' * 2100 + '”')
    with pytest.raises(ValueError, match='QUOTE_BOUNDARY_AMBIGUOUS'):
        prep.input_plan('“' + '甲' * 2100)


@pytest.mark.asyncio
async def test_first_request_matches_real_runtime_without_model_call():
    run, packet = prep.input_plan(text())
    seen = []

    class CaptureOnly:
        async def generate_json(self, **kwargs):
            seen.append(kwargs)
            raise ValueError('CAPTURE_NO_PROVIDER')

    with pytest.raises(VS1AExecutionError, match='VS1A_STRUCTURE_RAW_VALIDATION_FAILED'):
        await run.analyze_next(CaptureOnly())
    assert len(seen) == 1
    request = packet['first_analysis_request']
    assert seen[0]['messages'] == request['messages']
    assert fingerprint({'messages': seen[0]['messages']}) == request['messages_sha256']
    assert seen[0]['stage'] == request['stage']
    assert seen[0]['prompt_version'] == request['prompt_version']


def test_save_reopen_is_pending_without_budget_and_cannot_overwrite(tmp_path):
    run, packet = prep.input_plan(text())
    destination = tmp_path / 'new-preparation'
    prep.save(destination, run, packet)
    before = {p.name: p.read_bytes() for p in destination.iterdir()}
    prep.verify_saved(destination, run, packet)
    assert {p.name: p.read_bytes() for p in destination.iterdir()} == before
    assert not (destination / 'budget.sqlite').exists()
    with pytest.raises(FileExistsError):
        prep.save(destination, run, packet)
    assert {p.name: p.read_bytes() for p in destination.iterdir()} == before


@pytest.mark.parametrize('damage', ['source', 'unit_limit', 'model_calls', 'authorized', 'db', 'receipt_bool', 'extra_receipt'])
def test_saved_preparation_tamper_rejected(tmp_path, damage):
    run, packet = prep.input_plan(text())
    output = tmp_path / 'new'
    prep.save(output, run, packet)
    if damage in ('source', 'unit_limit', 'model_calls', 'authorized'):
        changed = copy.deepcopy(packet)
        key, value = {'source': ('source_sha256', '0' * 64), 'unit_limit': ('max_unit_chars', 6000),
                      'model_calls': ('model_calls', 1), 'authorized': ('paid_execution_authorized', True)}[damage]
        changed[key] = value
        (output / 'preparation.json').write_text(json.dumps(changed))
    elif damage == 'db':
        with (output / 'chapters.sqlite').open('ab') as stream:
            stream.write(b'changed')
    else:
        receipt = prep.read(output / 'receipt.json')
        receipt['revision' if damage == 'receipt_bool' else 'extra'] = True
        (output / 'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match='SUCCESSOR_'):
        prep.verify_saved(output, run, packet)


@pytest.mark.parametrize('damage', ['carry', 'price', 'pending', 'missing', 'sum'])
def test_cannot_reuse_older_or_unsettled_budget(damage):
    config = [5675598, json.dumps(PRICING, sort_keys=True)]
    rows = [[1, 100000, 27094, 100, 1], [2, 100000, 26316, 100, 1], [3, 100000, 15224, 100, 1]]
    prep.verify_balance(config, rows)
    if damage == 'carry':
        config[0] = 5348624
    elif damage == 'price':
        config[1] = '{}'
    elif damage == 'pending':
        rows[-1][-1] = 0
    elif damage == 'missing':
        rows.pop()
    else:
        rows[-1][2] -= 1
    with pytest.raises(ValueError, match='LATEST_SETTLED_LEDGER_REQUIRED'):
        prep.verify_balance(config, rows)


@pytest.mark.skipif(os.environ.get('NATURAL_10K_SUCCESSOR_EVIDENCE') != '1', reason='private full natural-text evidence opt-in')
def test_actual_full_source_pending_sqlite_roundtrip_and_old_evidence_unchanged(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_PROVIDER_FOR_OFFLINE_PREPARATION')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    run, packet = prep.prepare()
    assert packet['paragraphs'] == 152
    assert packet['non_whitespace_characters'] == 11893
    assert packet['cjk_unified_ideographs'] == 10237
    assert [u['normalized_chars'] for u in packet['analysis_units']] == [1974, 1986, 1949, 1889, 1808, 1738, 839]
    assert packet['largest_atomic_group_chars'] == 1008
    output = tmp_path / 'literary-source-preparation'
    prep.save(output, run, packet)
    prep.verify_saved(output, run, packet)
    assert all(prep.sha(prep.ROOT / name) == digest for name, digest in packet['original_evidence_sha256'].items())
