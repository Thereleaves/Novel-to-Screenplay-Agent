"""Run explicitly reviewed remaining units, never accept or publish automatically."""
import argparse
import asyncio
from pathlib import Path

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_direct_generation_holdout import PROJECT, RUN, FirstResponseRecorder
from scripts.run_holdout_third_attribution import execute
from scripts.run_natural_10k_final import ROOT, read


async def run(unit, *, live=False, destination=None):
    if unit not in (3, 4): raise ValueError('REMAINING_UNIT_REQUIRED')
    parent = ROOT / f'data/real_acceptance/direct-generation-unit{unit}-reviewed-20261204'
    expected = read(parent / 'snapshot.json')
    session, _ = ChapterCheckpointStore(parent / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=expected['source_sha256'])
    if session.snapshot() != expected or expected['analysis_units']['accepted_units'] != unit:
        raise ValueError('SOURCE_BOUNDARY_CHANGED')
    context = expected['structure_source_checks']['current']
    risks = context['report']['risks']
    if risks and unit == 3:
        if [(r['code'], r['scene_index'], r['candidate_value']) for r in risks] != [
            ('CAST_LITERAL_ANCHOR_MISSING', 1, '祥林嫂'), ('CAST_ONLY_IN_QUOTES', 4, '祥林嫂')]:
            raise ValueError('UNEXPECTED_SOURCE_RISK')
        spans = {s.paragraph_index: s for s in session._current_source()[0]}
        decisions = []
        for risk, indexes, reason in zip(risks, [(65, 67, 68), (74, 78, 80, 83)], [
            '65祥林嫂说、67大家仍然叫她祥林嫂，68这一回她上工承接同一人物；不把间接告诫转成直接台词。',
            '74明确祥林嫂向大家讲故事，78她开首说、80她看孩子并说、83当面呼语连续；祥林嫂是参与者而非缺席谈论对象。'], strict=True):
            decisions.append({'risk_id': risk['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'AGENT',
                'reason': reason, 'citations': [{'span_id': spans[i].id, 'start': 0,
                    'end': len(spans[i].normalized_text), 'quote': spans[i].normalized_text} for i in indexes]})
        session.review_source_checks(expected_fingerprint=session.snapshot()['fingerprint'],
            review={'context_sha256': context['context_sha256'], 'decisions': decisions})
    elif unit == 4:
        from scripts.review_holdout_fifth_unit import review_source
        review_source(session)
    elif risks:
        raise ValueError('SOURCE_REVIEW_REQUIRED')
    limit = len(session._candidate.structure_core.structure.scenes)

    class Limited(FirstResponseRecorder):
        async def generate_json(self, **kwargs):
            if kwargs.get('stage') != 'ATTRIBUTE_DIALOGUE' or self.calls >= limit:
                raise ValueError('REMAINING_UNIT_CALL_LIMIT')
            return await super().generate_json(**kwargs)

    return await execute(live=live, parent=parent, prepared_run=session,
        destination=destination or ROOT / f'data/real_acceptance/direct-generation-unit{unit}-attribution-20261204',
        provider_class=Limited, maximum_requests=limit)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unit', type=int, choices=[3, 4])
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--destination', type=Path)
    args = parser.parse_args()
    print(asyncio.run(run(args.unit, live=args.live, destination=args.destination)))
