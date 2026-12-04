import pytest

from packages.agent.structure_normalization import RawStoryStructure
from scripts.replay_holdout_third_unit import ReviewedReplay


@pytest.mark.parametrize('damage', ['none', 'stage', 'messages', 'version', 'schema'])
async def test_exact_request_binding_and_single_replay(damage):
    raw = RawStoryStructure(characters=[], scenes=[])
    request = {'stage': 'EXTRACT_STRUCTURE', 'messages': [{'role': 'user', 'content': 'source'}],
               'prompt_version': 'v1', 'response_schema': RawStoryStructure.model_json_schema()}
    provider = ReviewedReplay(raw, request)
    args = {k: v for k, v in request.items() if k != 'response_schema'}
    args['response_model'] = RawStoryStructure
    if damage == 'stage': args['stage'] = 'ATTRIBUTE_DIALOGUE'
    if damage == 'messages': args['messages'] = []
    if damage == 'version': args['prompt_version'] = 'v2'
    if damage == 'schema': provider.request = request | {'response_schema': {}}
    if damage != 'none':
        with pytest.raises(ValueError, match='REPLAY_REQUEST_OR_SCOPE_CHANGED'):
            await provider.generate_json(**args)
        assert provider.calls == 0
    else:
        assert await provider.generate_json(**args) == raw
        with pytest.raises(ValueError, match='REPLAY_REQUEST_OR_SCOPE_CHANGED'):
            await provider.generate_json(**args)
        assert provider.calls == 1
