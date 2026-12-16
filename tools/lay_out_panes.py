"""Generate the Tab5 dashboard into generated/: packages/panes/*.yaml (panes, page list, dialogs), dashboard-ui.yaml
(fonts, images, themed styles), dashboard-theme.h (the palette for C++), dashboard-entities.yaml and
home-assistant/tab5-dashboard.yaml (entity mappings and the automation).

The home (panes, rooms, devices, entities) is house.yaml at the repository root, or the file TAB5_HOUSE names.

Everything under generated/ is this script's: never edit it there. Sources in tools/dashboard/: house.py (loads and checks house.yaml), theme.py (colours, roles), ui.py (grid,
widget builders), panes.py (panes and dialogs), floorplan.py (Doors & Alerts plan), entities.py and automation.yaml (entities), build.py (assets and
file assembly); behaviour both panels run in tools/logic/ (transpiled to generated/logic/).

Usage, from anywhere:  python3 tools/lay_out_panes.py [--check]
--check writes nothing and exits 1 if a committed file is out of date, or a file under generated/ is not one it writes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dashboard.build import files  # noqa: E402

root = Path(__file__).resolve().parent.parent
generated = files()
stale = [path for path, text in generated.items() if not (root / path).exists() or (root / path).read_text() != text]


# Everything it writes is under generated/, and everything under generated/ is its own: a file there that it did not
# write (one it wrote before and no longer does, such as a pane taken out of house.yaml, or one put there by hand) is
# removed when generating and reported by --check.
assert all(path.startswith('generated/') for path in generated), 'the generator writes under generated/ only'
orphans = sorted(str(p.relative_to(root)) for p in (root / 'generated').rglob('*')
                 if p.is_file() and str(p.relative_to(root)) not in generated)
if '--check' in sys.argv:
    for path in stale:
        print(f'out of date: {path}')
    for path in orphans:
        print(f'not written by the generator: {path}')
    sys.exit(1 if stale or orphans else 0)
for path in stale:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(generated[path])
for path in orphans:
    (root / path).unlink()
print(f'generated ({len(stale)} changed' + (f', {len(orphans)} removed)' if orphans else ')'))
