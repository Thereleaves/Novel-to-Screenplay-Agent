"""Resume two accepted units for one structure request; never generate a screenplay."""
import argparse
import asyncio

from scripts.run_holdout_second_unit import execute
from scripts.run_natural_10k_final import ROOT

PARENT = ROOT / 'data/real_acceptance/direct-generation-unit1-accepted-20261203'
DEST = ROOT / 'data/real_acceptance/direct-generation-unit2-structure-20261203'
PINS = {
    'chapters.sqlite': '2093e0f0611729c96bc0ba74a4ee611acc51711f668559d4a73721b3f542ce96',
    'snapshot.json': '93e4eb1d8242161fea6297ad619478d3574ad604904d845517e9ff4c71aa8477',
}


async def run(*, live=False):
    return await execute(live=live, parent=PARENT, dest=DEST, pins=PINS, accepted_units=2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    print(asyncio.run(run(live=parser.parse_args().live)))
