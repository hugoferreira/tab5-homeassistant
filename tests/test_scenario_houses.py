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


STARTED = {}  # house -> its run, started once (conftest.py starts them when the tests are collected)


def start():
    """Every home's run, started together: each is its own process, and they share nothing."""
    for house in HOUSES:
        if house not in STARTED:
            env = dict(os.environ, TAB5_HOUSE=str(ROOT / house), TAB5_FIRMWARE_COMPILER_ONLY='1')
            STARTED[house] = subprocess.Popen(
                [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests/test_transpile.py',
                 '-k', 'matches_python or exercise'], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True)
    return STARTED


@pytest.fixture(scope='module')
def runs():
    yield start()
    for run in STARTED.values():
        if run.poll() is None:
            run.kill()


@pytest.mark.parametrize('house', HOUSES)
def test_the_scenarios_match_in_another_home(runs, house):
    stdout, stderr = runs[house].communicate()
    assert runs[house].returncode == 0, stdout[-4000:] + stderr[-2000:]


@pytest.mark.parametrize('house', HOUSES)
def test_the_panes_lay_out_in_another_home(house):
    """Every pane laid out for another home (CI generates house.example.yaml's). --check writes nothing, and exits 1
    there because the committed files are this home's: a layout error is a traceback."""
    env = dict(os.environ, TAB5_HOUSE=str(ROOT / house))
    run = subprocess.run([sys.executable, 'tools/lay_out_panes.py', '--check'], cwd=ROOT, env=env,
                         capture_output=True, text=True)
    assert 'Traceback' not in run.stderr, run.stderr[-3000:]
