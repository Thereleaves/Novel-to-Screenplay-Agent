import asyncio
from copy import deepcopy

import pytest
from pydantic import BaseModel

from scripts.prepare_holdout_checked_successor import ExactStructureReplay


class Response(BaseModel):
    value: str


def inputs():
    kwargs = {'stage': 'EXTRACT_STRUCTURE', 'prompt_version': 'test',
              'messages': [], 'response_model': Response}
    request = {k: v for k, v in kwargs.items() if k != 'response_model'}
    request['response_schema'] = Response.model_json_schema()
    capture = {'status': 'UNNORMALIZED_MODEL_OUTPUT', 'stage': 'EXTRACT_STRUCTURE',
               'prompt_version': 'test', 'response': {'value': 'original'}}
    return kwargs, request, capture


def test_exact_replay_preserves_capture_and_rejects_repeat():
    kwargs, request, capture = inputs()
    before = deepcopy(capture)
    provider = ExactStructureReplay(request, capture)
    assert asyncio.run(provider.generate_json(**kwargs)).value == 'original'
    assert capture == before
    with pytest.raises(ValueError, match='EXACT_STRUCTURE_REPLAY_REQUIRED'):
        asyncio.run(provider.generate_json(**kwargs))
    assert provider.calls == 1


@pytest.mark.parametrize('field,value', [('stage', 'ATTRIBUTE_DIALOGUE'),
    ('prompt_version', 'changed'), ('messages', [{'role': 'user', 'content': 'different'}])])
def test_changed_request_cannot_consume_replay(field, value):
    kwargs, request, capture = inputs()
    provider = ExactStructureReplay(request, capture)
    kwargs[field] = value
    with pytest.raises(ValueError, match='EXACT_STRUCTURE_REPLAY_REQUIRED'):
        asyncio.run(provider.generate_json(**kwargs))
    assert provider.calls == 0


@pytest.mark.parametrize('field,value', [('status', 'EXPLICITLY_REORDERED_MODEL_OUTPUT'),
    ('stage', 'ATTRIBUTE_DIALOGUE'), ('prompt_version', 'changed')])
def test_modified_capture_metadata_is_rejected(field, value):
    kwargs, request, capture = inputs()
    capture[field] = value
    provider = ExactStructureReplay(request, capture)
    with pytest.raises(ValueError, match='EXACT_STRUCTURE_REPLAY_REQUIRED'):
        asyncio.run(provider.generate_json(**kwargs))
    assert provider.calls == 0
