"""Offline budget and sequencing checks; no environment credentials or API."""
import pytest

from scripts.run_kong_yiji_attribution_probe import CARRY, ProbeBudget, ensure_next, sha
from scripts.run_last_ferry import write


def reserve(budget, messages=None):
    return budget.reserve(model='deepseek-flash', messages=messages or [], response_format={})


def test_two_request_limit_and_unsettled_stop(tmp_path):
    budget = ProbeBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY)
    first = reserve(budget)
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)
    budget.settle(first, 100, 100)
    budget.settle(reserve(budget), 100, 100)
    with pytest.raises(ValueError, match='REQUEST_LIMIT'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 2
    assert budget.status()['accounted_cny'] == (CARRY + 2000) / 1000000


def test_budget_ceiling_keeps_reservation_and_rejects_next_request(tmp_path):
    budget = ProbeBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY)
    first = reserve(budget, [{'role': 'user', 'content': '天' * 4000}])
    budget.settle(first, 27000, 4096)
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 1


@pytest.mark.parametrize('input_tokens,output_tokens', [(0, 0), (None, None), (100, 4097)])
def test_unknown_or_excessive_usage_never_releases_reserved_budget(tmp_path, input_tokens, output_tokens):
    budget = ProbeBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY)
    first = reserve(budget)
    before = budget.status()
    if output_tokens == 4097:
        with pytest.raises(ValueError, match='USAGE_EXCEEDS_PROFILE'):
            budget.settle(first, input_tokens, output_tokens)
    else:
        budget.settle(first, input_tokens, output_tokens)
    assert budget.status() == before
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)


def test_wrong_carry_or_unpriced_model_cannot_reserve(tmp_path):
    budget = ProbeBudget(tmp_path / 'budget.sqlite')
    budget.create(CARRY - 1)
    with pytest.raises(ValueError, match='LEDGER_CHANGED'):
        reserve(budget)
    with pytest.raises(ValueError, match='UNPRICED'):
        budget.reserve(model='other', messages=[], response_format={})
    assert budget.status()['new_attempts'] == 0


def test_scene_two_requires_explicit_bound_content_review_and_no_stop(tmp_path):
    ensure_next(tmp_path, 1)
    with pytest.raises(ValueError, match='PREVIOUS_CONTENT_REVIEW'):
        ensure_next(tmp_path, 2)
    result = tmp_path / 'result-scene-1.json'
    write(result, {'status': 'NORMALIZED_REQUIRES_CONTENT_REVIEW'})
    with pytest.raises(ValueError, match='PREVIOUS_CONTENT_REVIEW'):
        ensure_next(tmp_path, 2)
    write(tmp_path / 'review-scene-1.json', {'status': 'PASS', 'reviewer': 'AGENT',
        'result_sha256': sha(result), 'reason': 'Explicit test-only content review'})
    ensure_next(tmp_path, 2)
    write(tmp_path / 'started-scene-2.json', {})
    with pytest.raises(ValueError, match='NO_REPEAT'):
        ensure_next(tmp_path, 2)
    write(tmp_path / 'STOP.json', {})
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        ensure_next(tmp_path, 1)


@pytest.mark.parametrize('status', ['PENDING_REVIEW_STOP', 'FAILED'])
def test_pass_review_cannot_override_failed_normalization(tmp_path, status):
    result = tmp_path / 'result-scene-1.json'
    write(result, {'status': status})
    write(tmp_path / 'review-scene-1.json', {'status': 'PASS', 'reviewer': 'AGENT',
        'result_sha256': sha(result), 'reason': 'Cannot override failure'})
    with pytest.raises(ValueError, match='PREVIOUS_REVIEW_INVALID'):
        ensure_next(tmp_path, 2)


@pytest.mark.parametrize('index', [0, 3, 7])
def test_no_other_scene_is_allowed(tmp_path, index):
    with pytest.raises(ValueError, match='ONLY_FIRST_TWO_SCENES'):
        ensure_next(tmp_path, index)
