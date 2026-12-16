"""The scenarios in other homes. Some of the logic's branches hang on the shape of the house: no Tube card or a single
one, a line's stop at its path's far end, Yoshi's bedtime after midnight. The logic's tables are worked out from the
house when it is imported, so test_transpile.py's comparisons run again in a process of their own for each home."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOUSES = ['house.example.yaml', 'tests/scenario_house.yaml']  # no Tube or Journeys; scenario_house.yaml's comments


@pytest.mark.parametrize('house', HOUSES)
def test_the_scenarios_match_in_another_home(house):
    env = dict(os.environ, TAB5_HOUSE=str(ROOT / house))
    run = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests/test_transpile.py',
                          '-k', 'matches_python or exercise'], cwd=ROOT, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout[-4000:] + run.stderr[-2000:]
