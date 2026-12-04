"""Exact-request replay of five successful calls; at most two new requests."""
import argparse
import asyncio

from packages.agent.chapter_analysis import fingerprint
from scripts.run_holdout_third_attribution import AttributionOnly, execute
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

CAPTURE = ROOT / 'data/real_acceptance/direct-generation-unit2-attribution-v016-20261204'
DEST = ROOT / 'data/real_acceptance/direct-generation-unit2-recovered-20261204'
PIN = '585e41451c8bbbf5a42beec7effd0290c928a59d6dde0f021a33156a16a51a17'


class PrefixReplay(AttributionOnly):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        files = [CAPTURE / f'{kind}-{i:03d}.json' for i in range(1, 6)
                 for kind in ('input', 'structured-unit2')]
        if fingerprint({p.name: sha(p) for p in files}) != PIN:
            raise ValueError('SUCCESSFUL_PREFIX_CHANGED')
        self.saved = [(read(CAPTURE / f'input-{i:03d}.json'),
                       read(CAPTURE / f'structured-unit2-{i:03d}.json')) for i in range(1, 6)]
        self.replayed_calls = self.live_calls = 0

    async def generate_json(self, **kwargs):
        if self.calls < 5:
            request = {k: v for k, v in kwargs.items() if k not in {'response_model', 'trace'}}
            request['response_schema'] = kwargs['response_model'].model_json_schema()
            expected, captured = self.saved[self.calls]
            if (request != expected or captured['status'] != 'UNNORMALIZED_MODEL_OUTPUT'
                    or captured['stage'] != kwargs.get('stage')
                    or captured['prompt_version'] != kwargs.get('prompt_version')):
                raise ValueError('REPLAY_REQUEST_CHANGED')
            result = kwargs['response_model'].model_validate(captured['response'])
            self.calls += 1
            self.replayed_calls += 1
            write(self.directory / f'input-{self.calls:03d}.json', request)
            write(self.directory / f'structured-unit2-{self.calls:03d}.json', captured)
            write(self.directory / f'replay-{self.calls:03d}.json', {
                'source': str(CAPTURE), 'prefix_sha256': PIN, 'model_calls': 0})
            return result
        if self.live_calls >= 2:
            raise ValueError('RECOVERY_LIVE_LIMIT')
        self.live_calls += 1
        return await super().generate_json(**kwargs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    print(asyncio.run(execute(live=parser.parse_args().live, destination=DEST, provider_class=PrefixReplay)))
