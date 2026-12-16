"""Behaviour both panels run, written once in the subset (subset.py) and transpiled by transpile.py.

Every `*_logic.py` here is a logic module: the firmware gets each as generated/logic/<name>.h, the Tab M8 as
build/generated/<Name>.java (transpile.py's command line). Nothing else lists them.
"""
import importlib
from pathlib import Path

NAMES = sorted(p.stem for p in Path(__file__).parent.glob('*_logic.py'))


def modules():
    """The logic modules, imported."""
    return [importlib.import_module(f'{__name__}.{name}') for name in NAMES]


def short_name(module):
    """A module's name without its package: logic.festive_logic is festive_logic."""
    return module.__name__.rsplit('.', 1)[-1]


def class_name(module):
    """A module's Java class: festive_logic is FestiveLogic."""
    return ''.join(part.capitalize() for part in short_name(module).split('_'))
