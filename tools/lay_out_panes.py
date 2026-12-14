"""Generate the Tab5 dashboard layout: packages/panes/*.yaml (panes, page list, dialogs), dashboard-ui.yaml
(fonts, images, themed styles), dashboard-theme.h (the palette for C++), dashboard-entities.yaml and
home-assistant/tab5-dashboard.yaml (entity mappings and the automation).

The home (panes, rooms, devices, entities) is house.yaml at the repository root, or the file TAB5_HOUSE names.

Sources in tools/dashboard/: house.py (loads and checks house.yaml), theme.py (colours, roles), ui.py (grid,
widget builders), panes.py (panes and dialogs), floorplan.py (Doors & Alerts plan), entities.py and automation.yaml (entities), build.py (assets and
file assembly).

Usage, from anywhere:  python3 tools/lay_out_panes.py [--check]
--check writes nothing and exits 1 if a committed file is out of date.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dashboard.build import files  # noqa: E402

root = Path(__file__).resolve().parent.parent
generated = files()
stale = [path for path, text in generated.items() if not (root / path).exists() or (root / path).read_text() != text]
if '--check' in sys.argv:
    for path in stale:
        print(f'out of date: {path}')
    sys.exit(1 if stale else 0)
for path in stale:
    (root / path).write_text(generated[path])
print(f'generated ({len(stale)} changed)')
