"""Opt-in read-only check of the two newly saved real responses; zero API calls."""
import json
import os

import pytest

from packages.agent.dialogue_normalization import RawDialogueSet, normalize_dialogue_set
from scripts.run_kong_yiji_attribution_probe import OUTPUT, inputs, sha
from scripts.serve_fresh_workflow import ledger_rows


@pytest.mark.skipif(os.environ.get('KONG_ATTRIBUTION_PROBE_EVIDENCE') != '1', reason='private live probe opt-in')
def test_two_saved_real_responses_and_budget_are_unchanged():
    core, spans = inputs()
    paths = [OUTPUT / name for name in ['budget.sqlite', 'plan.json', 'COMPLETE.json',
        'result-scene-1.json', 'result-scene-2.json', 'structured-scene-1-001.json',
        'structured-scene-2-001.json', 'review-scene-1.json', 'review-scene-2.json']]
    before = {path: sha(path) for path in paths}
    # Subsequent offline implementation changes must not rewrite the frozen
    # historical plan or pretend it was made with today's implementation.
    assert sha(OUTPUT / 'plan.json') == '65a82b696e493a22a24f3cfaa0b074a452724582198c24830944456afe716c5f'
    frozen_plan = json.loads((OUTPUT / 'plan.json').read_text())
    assert frozen_plan['scene_ids'] == [s.id for s in core.scenes[:2]]
    assert frozen_plan['prompt_version'] == 'v0.1.4' and frozen_plan['max_new_requests'] == 2
    for index in (1, 2):
        raw = RawDialogueSet.model_validate(json.loads(
            (OUTPUT / f'structured-scene-{index}-001.json').read_text())['response'])
        result = json.loads((OUTPUT / f'result-scene-{index}.json').read_text())
        actual = normalize_dialogue_set(raw, core.scenes[index - 1], core.characters, spans)
        assert actual.model_dump(mode='json') == result['normalized']
        assert not actual.pending_review_ids
        review = json.loads((OUTPUT / f'review-scene-{index}.json').read_text())
        assert review['result_sha256'] == sha(OUTPUT / f'result-scene-{index}.json')
        assert review['status'] == 'PASS' and not review['publication_allowed']
        assert not result['published'] and not result['applied_to_session']
        if index == 1:
            assert not actual.dialogue_lines
        else:
            assert len(actual.dialogue_lines) == 8
            assert [line.speaker_id.rsplit(':', 1)[-1] for line in actual.dialogue_lines] == [
                '0004', '0002', '0004', '0002', '0004', '0002', '0004', '0004']
            assert all(line.speaker_type.value == 'CHARACTER' and any(
                s.id in line.source_span_ids and '『' + line.text + '』' in s.normalized_text
                for s in spans) for line in actual.dialogue_lines)
    config, calls = ledger_rows(OUTPUT / 'budget.sqlite')
    assert config[0] == 5537440 and len(calls) == 2 and all(c[4] == 1 for c in calls)
    assert sum(c[2] for c in calls) == 19424
    assert {path: sha(path) for path in paths} == before
