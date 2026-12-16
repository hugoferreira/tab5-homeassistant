"""Yoshi's behaviour: the state machine in yoshi.yaml, checked and turned into the tables yoshi_logic.py runs and
into generated/docs/yoshi-behaviour.md, its diagram and step lists. golden.py draws the poses and the visitors; yoshi_logic.py
is the machine, transpiled for the firmware (generated/logic/yoshi_logic.h, drawn by scene.h) and the Android panel.
"""
import math
from pathlib import Path

import yaml

from . import festive, golden

SPEC = yaml.safe_load((Path(__file__).parent / 'yoshi.yaml').read_text())
STEP_MS = festive.TICK_MS * festive.ANNIVERSARY_TICKS

SENSES = ['always', 'leak', 'entrance_open', 'arrived', 'woke', 'in_bed', 'anniversary', 'home']
OPS = ['walk', 'run', 'zoom', 'leap', 'hold', 'visit', 'leave']
FACES = {None: 0, 'left': -1, 'right': 1, 'random': 2, 'night': 3}
NEEDS = {'day': 1, 'dry': 2, 'full': 4}
GO = ['walk', 'jump', 'script']
SPECIAL_PLACES = ['here', 'spot']  # where he is; tonight's spot
SPECIAL_POSES = {'rest': -2, 'night': -3}
DEFAULT_POSE = {'walk': 'walking', 'run': 'running_tongue', 'zoom': 'running_tongue'}
EVENTS = ['rain_stopped']


class SpecError(ValueError):
    pass


def _xy(v):
    """A place: [x, y] or {at: [x, y], ...}. Returns (x, y, extras)."""
    if isinstance(v, list):
        return v[0], v[1], {}
    x, y = v['at']
    return x, y, {k: w for k, w in v.items() if k != 'at'}


def places():
    """Place name -> (x, y, right, y2, full, box); 'here' and 'spot' first, resolved by scene.h."""
    out = {name: (0, 0, 0, 0, False, False) for name in SPECIAL_PLACES}
    for name, v in SPEC['places'].items():
        x, y, extra = _xy(v)
        box = 'right' in extra
        out[name] = (x, y, extra.get('right', 0), extra.get('y2', y), bool(extra.get('full')), box)
    return out


def spots():
    return [(*_xy(v)[:2], bool(_xy(v)[2].get('full'))) for v in SPEC['spots']]


def visitors():
    """Visitor name -> its numbers: (from_x, from_y, x, y, up_x, up_y, flees_at)."""
    out = {}
    for name, v in SPEC['visitors'].items():
        fx, fy = v.get('from', [0, 0])
        x, y = v.get('at', v.get('tree', [0, 0]))
        ux, uy = v.get('up', [0, 0])
        out[name] = (fx, fy, x, y, ux, uy, v.get('flees_at', 0))
    return out


def _steps_of(pose):
    """`steps: circling`: as long as the pose plays once."""
    _, _, order, ms = golden.POSES[pose]
    return math.ceil(ms * len(order) / STEP_MS)


def expand(steps, values):
    """A script's steps, `repeat` unrolled and {name} filled in: a list of (op, pose, arg, steps, face)."""
    out = []
    for step in steps:
        step = {k: (v.format(**values) if isinstance(v, str) else v) for k, v in step.items()}
        if 'repeat' in step:
            for _ in range(step['repeat']):
                out += expand(step['steps'], values)
            continue
        op = next((o for o in OPS if o in step), None)
        if op is None:
            raise SpecError(f'a step with no move: {step}')
        arg = step[op]
        pose = step.get('pose', DEFAULT_POSE.get(op))
        if op == 'hold':
            pose, arg = arg, None
        n = step.get('steps', 0)
        if n == 'circling':
            n = _steps_of(pose)
        out.append((op, pose, arg, n, step.get('face')))
    return out


def activities():
    """Activity name -> (steps, weight, needs); `vary` spreads one into several. Reactions come last, weight 0."""
    out = {}
    for name, a in SPEC['activities'].items():
        vary = a.get('vary')
        if vary:
            (key, values), = vary.items()
            for v in values:
                out[f'{name}_{v}'] = (expand(a['steps'], {key: v}), a['weight'] / len(values), a.get('needs', []))
        else:
            out[name] = (expand(a['steps'], {}), a['weight'], a.get('needs', []))
    for name, a in SPEC.get('reactions', {}).items():
        out[name] = (expand(a['steps'], {}), 0, a.get('needs', []))
    return out


def states():
    """State name -> its row, in priority order."""
    out = {}
    for name, st in SPEC['states'].items():
        go = st.get('go', 'script' if 'arrive' in st else 'walk')
        out[name] = dict(when=st.get('when', 'always'), for_s=st.get('for', 0), at=st['at'], pose=st['pose'], go=go,
                         arrive=expand(st.get('arrive', []), {}), do=expand(st.get('do', []), {}),
                         loop=bool(st.get('loop')), idle=bool(st.get('idle')))
    return out


def check():
    """Every name the machine uses exists; the last state always holds."""
    ps, vs, acts, sts = places(), visitors(), activities(), states()
    poses = set(golden.POSES) | set(SPECIAL_POSES)
    problems = []
    scripts = [(f'activity {n}', s) for n, (s, _, _) in acts.items()] + \
        [(f'state {n}', st[k]) for n, st in sts.items() for k in ('arrive', 'do')]
    for where, script in scripts:
        for op, pose, arg, n, face in script:
            if pose is not None and pose not in poses:
                problems.append(f'{where}: no pose {pose!r}')
            if op in ('visit', 'leave') and arg not in vs:
                problems.append(f'{where}: no visitor {arg!r}')
            if op not in ('hold', 'visit', 'leave') and arg not in ps:
                problems.append(f'{where}: no place {arg!r}')
            if op == 'hold' and not n:
                problems.append(f'{where}: hold {pose} for no steps')
            if face not in FACES:
                problems.append(f'{where}: face {face!r}')
            if op == 'leap' and golden.POSES[pose][1] != 1 and pose not in golden.STEPPED:
                problems.append(f'{where}: leap in {pose}, which is neither one frame nor stepped')
    for n, st in sts.items():
        if st['when'] not in SENSES:
            problems.append(f'state {n}: no sense {st["when"]!r}')
        if st['at'] not in ps:
            problems.append(f'state {n}: no place {st["at"]!r}')
        if st['pose'] not in poses:
            problems.append(f'state {n}: no pose {st["pose"]!r}')
        if st['go'] not in GO:
            problems.append(f'state {n}: go {st["go"]!r}')
    if list(sts.values())[-1]['when'] != 'always':
        problems.append('the last state must have no `when`')
    for a, (_, _, needs) in acts.items():
        problems += [f'activity {a}: no need {x!r}' for x in needs if x not in NEEDS]
    for ev, a in SPEC.get('events', {}).items():
        if ev not in EVENTS:
            problems.append(f'no event {ev!r}')
        if a not in acts:
            problems.append(f'event {ev}: no activity {a!r}')
    for pose in SPEC['night_poses']:
        if pose not in golden.POSES:
            problems.append(f'night pose {pose!r}')
    if problems:
        raise SpecError('yoshi.yaml: ' + '; '.join(problems))


def max_script():
    return max([len(s) for s, _, _ in activities().values()] +
               [len(st[k]) for st in states().values() for k in ('arrive', 'do')])


# ------------------------------------------------------------------ C++
def cpp(pose_index):
    """Names for dashboard-scene.h: the machine itself is tools/logic/yoshi_logic.py, transpiled into yoshi_logic.h. scene.h
    logs these and debug_outing takes them. `pose_index`: pose name -> its index, which must be golden.POSES order."""
    check()
    assert list(pose_index) == list(golden.POSES), 'poses out of golden.POSES order'
    acts, sts = list(activities()), list(states())
    quoted = lambda names: ', '.join(f'"{n}"' for n in names)
    return f'''// ---- Yoshi's behaviour: yoshi_logic.h runs the machine (tools/logic/yoshi_logic.py, from yoshi.yaml); these are its names
inline constexpr const char *ACTIVITY_NAMES[] = {{{quoted(acts)}}};
inline constexpr int ACTIVITY_COUNT = {len(acts)};
inline constexpr const char *STATE_NAMES[] = {{{quoted(sts)}}};
inline constexpr int STATE_COUNT = {len(sts)};
'''


# ------------------------------------------------------------------ the documentation
DOC = 'generated/docs/yoshi-behaviour.md'
NOTICE = '<!-- Generated by tools/lay_out_panes.py from tools/dashboard/yoshi.yaml: do not edit. -->'
WHEN = {'always': 'otherwise', 'leak': 'a leak', 'entrance_open': 'an entrance open',
        'arrived': 'someone arrived', 'woke': 'got up', 'in_bed': 'bed hours', 'anniversary': 'the anniversary',
        'home': 'someone home'}
NEED = {'day': 'by day', 'dry': 'dry', 'full': 'full screen'}


def _step_text(op, pose, arg, n, face):
    turn = f', facing {face}' if face else ''
    if op == 'hold':
        return f'{pose} for {n} steps{turn}'
    if op in ('visit', 'leave'):
        return f'{op} the {arg.replace("_", " ")}'
    return f'{op} to {arg.replace("_", " ")}' + (f' ({pose})' if pose != DEFAULT_POSE.get(op) else '')


def doc():
    check()
    sts, acts = states(), activities()
    idle = [n for n, st in sts.items() if st['idle']]
    lo, hi = SPEC['idle_every']
    groups = {}  # activities with their variants together, their weights summed
    for name, (_, w, needs) in acts.items():
        base = name.rsplit('_', 1)[0] if name not in SPEC['activities'] and w else name
        groups[base] = (groups.get(base, (0, needs))[0] + w, needs)
    lines = ['stateDiagram-v2', '    direction LR', '    [*] --> senses', '    state senses <<choice>>',
             '    state "States: the first that holds" as states {']
    lines += [f'        {name}' for name in sts]
    lines += ['    }']
    for i, (name, st) in enumerate(sts.items(), 1):
        label = WHEN[st['when']] + (f' ({st["for_s"]} s)' if st['for_s'] else '')
        lines.append(f'    senses --> {name}: {i}. {label}')
    lines += ['    states --> senses: the senses change', '    state "Activities, by weight" as activity {']
    for name, (w, needs) in groups.items():
        cond = f' ({", ".join(NEED[x] for x in needs)})' if needs else ''
        label = f'{name}: {w:g}{cond}' if w else f'{name}: on an event'
        lines.append(f'        state "{label}" as act_{name}')
    lines += ['    }']
    for name in idle:
        lines.append(f'    {name} --> activity: every {lo}-{hi} min')
        lines += [f'    {name} --> act_{a}: {ev.replace("_", " ")}' for ev, a in SPEC.get('events', {}).items()]
    lines.append('    activity --> senses: done')
    body = [NOTICE, '', "# Yoshi's behaviour", '',
            'Generated from [`tools/dashboard/yoshi.yaml`](../../tools/dashboard/yoshi.yaml), which is the place to change it; '
            '[`tools/logic/yoshi_logic.py`](../../tools/logic/yoshi_logic.py) is the machine, transpiled for both '
            'panels. The [Home scene](../../docs/home-scene.md) describes what '
            'the poses look like.', '',
            'He is in the first state, top to bottom, whose condition holds; a state that becomes current interrupts '
            'whatever he was doing. From an idle state he goes on an activity every so often, picked at random by '
            'weight among those allowed at the time, and returns to the state when it ends. A step is one frame, '
            f'{STEP_MS} ms.', '', '```mermaid', *lines, '```', '', '## States', '',
            '| State | When | Where | Pose | On arrival |', '| --- | --- | --- | --- | --- |']
    for name, st in sts.items():
        when = WHEN[st['when']] + (f', for {st["for_s"]} s' if st['for_s'] else '')
        arrive = '; '.join(_step_text(*s) for s in st['arrive']) or ('at once' if st['go'] == 'jump' else 'walks')
        do = '; '.join(_step_text(*s) for s in st['do'])
        pose = st['pose'] + (' (idle)' if st['idle'] else '')
        body.append(f'| {name} | {when} | {st["at"].replace("_", " ")} | {pose} | {arrive}'
                    + (f'; then {"loops " if st["loop"] else ""}{do}' if do else '') + ' |')
    body += ['', '## Activities', '', '| Activity | Weight | Needs | Steps |', '| --- | --- | --- | --- |']
    for name, (steps, w, needs) in acts.items():
        text = []
        for s in steps:  # runs of the same step, once with a count
            t = _step_text(*s)
            if text and text[-1][0] == t:
                text[-1][1] += 1
            else:
                text.append([t, 1])
        steps_text = '; '.join(t + (f' (×{k})' if k > 1 else '') for t, k in text)
        body.append(f'| {name} | {w:g} | {", ".join(NEED[x] for x in needs) or "-"} | {steps_text} |')
    return '\n'.join(body) + '\n'
