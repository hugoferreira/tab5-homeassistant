import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))


def pytest_collection_finish(session):
    """The other homes' scenario runs (test_scenario_houses.py) are processes of their own: start them as soon as
    the tests are collected, so they run while this process runs the rest."""
    if any(item.module.__name__.endswith('test_scenario_houses') for item in session.items):
        import test_scenario_houses
        test_scenario_houses.start()
