"""Two bounded v0.1.6 probes: empty trailing cue and real speech control.

Does not mutate or accept a checkpoint; stops at the first failing probe.
"""
import argparse
import asyncio
import os

from packages.agent.dialogue_normalization import RawDialogueSet, normalize_dialogue_set
from packages.prompts import dialogue_attribute_v0_1 as prompt
from scripts.run_direct_generation_holdout import FirstResponseRecorder
from scripts.run_holdout_third_attribution import PARENT, prepare
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, FinalProvider, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-empty-speech-probe-20261204'
EXPECTED = '既是她的婆婆要她回去，那有甚么话可说的呢？'


class ProbeOnly(FirstResponseRecorder):
    async def generate_json(self, **kwargs):
        if kwargs.get('stage') != 'ATTRIBUTE_DIALOGUE' or self.calls >= 2:
            raise ValueError('PROBE_SCOPE_OR_LIMIT')
        return await super().generate_json(**kwargs)


def check_result(result, *, empty, expected_speaker=None):
    lines = result.dialogue_lines
    if empty:
        if lines:
            raise ValueError('EMPTY_CUE_PRODUCED_LINES')
    elif (len(lines) != 1 or lines[0].text != EXPECTED
          or lines[0].speaker_id != expected_speaker
          or lines[0].speaker_type.value != 'CHARACTER'
          or result.pending_review_ids):
        raise ValueError('COMPLETE_SPEECH_CONTROL_FAILED')


async def execute(*, live=False):
    run = prepare()
    snapshot = run.snapshot()
    structure = run._candidate.structure_core.structure
    spans = run._current_source()[0]
    if spans[0].paragraph_index != 39 or spans[-1].paragraph_index != 63:
        raise ValueError('PROBE_SOURCE_CHANGED')
    parents = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if before['new_attempts'] != before['settled_attempts']:
        raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
    if not live:
        return {'status': 'PREFLIGHT_NO_CALLS', 'maximum_requests': 2, 'budget': before}
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'start.json', {'parent_sha256': parents, 'budget_before': before,
        'maximum_requests': 2, 'automatic_retry': False, 'prompt_version': prompt.PROMPT_VERSION,
        'runner_sha256': sha(ROOT / 'scripts/probe_holdout_empty_speech.py'),
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
                                  for p in sorted((ROOT / 'packages').rglob('*.py'))},
        'pricing_checked_date': '2026-12-04',
        'pricing_source': 'https://api-docs.deepseek.com/zh-cn/quick_start/pricing/'})
    provider = ProbeOnly(FinalProvider(budget, key, capture_prefix=DEST / 'http'), DEST, 'probe')
    try:
        outcomes = []
        for scene_index in (6, 0):
            scene = structure.scenes[scene_index]
            local = [s for s in spans if s.id in scene.source_span_ids]
            cast = [c for c in structure.characters if c.id in scene.cast_ids]
            raw = await provider.generate_json(stage='ATTRIBUTE_DIALOGUE',
                messages=prompt.build_messages(scene, cast, local), response_model=RawDialogueSet,
                model_tier=prompt.MODEL_TIER, prompt_version=f'{prompt.PROMPT_ID}@{prompt.PROMPT_VERSION}')
            result = normalize_dialogue_set(raw, scene, structure.characters, local)
            write(DEST / f'normalized-{scene_index}.json', result.model_dump(mode='json'))
            speaker = next((c.id for c in cast if c.canonical_name == '四叔'), None)
            check_result(result, empty=scene_index == 6, expected_speaker=speaker)
            outcomes.append({'scene_index': scene_index, 'lines': len(result.dialogue_lines), 'passed': True})
        if run.snapshot() != snapshot or parents != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
            raise ValueError('PARENT_STATE_CHANGED')
        report = {'outcome': 'BOUNDED_PROBES_PASSED', 'cases': outcomes, 'model_requests': provider.calls,
            'budget_after': budget.status(), 'accepted_units': 2, 'full_text_generated': False,
            'published': False, 'semantic_fidelity_certified': False}
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': report['outcome'], 'automatic_continuation': False})
        return report
    except BaseException as exc:
        write(DEST / 'STOP.json', {'reason': type(exc).__name__, 'budget': budget.status(),
                                  'automatic_continuation': False})
        raise
    finally:
        await provider.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    print(asyncio.run(execute(live=parser.parse_args().live)))
