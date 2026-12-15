"""Turn TfL Journey Planner and Waze replies into one Tab5 journeys snapshot, without Home Assistant.

home-assistant/tab5-journeys.yaml does the same in Jinja (journey_feed.jinja); tests/test_home_assistant.py checks
that the two agree. Run from the repository root with python -m tools.dashboard.journey_feed to ask TfL for the
transit routes in house.yaml (Waze is reached only through Home Assistant):

    python3 -m tools.dashboard.journey_feed --home 51.53,-0.12 --work mafalda=51.50,-0.13 --capture /tmp/j.json
    python3 -m tools.dashboard.journey_feed --replay tests/fixtures/journeys.json
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote
from zoneinfo import ZoneInfo

from .tfl_feed import API, DEST_SUFFIX

LONDON = ZoneInfo('Europe/London')
# The modes a transit route may use: TfL's Journey Planner `mode` parameter.
MODES = 'tube,dlr,elizabeth-line,overground,national-rail,walking'
# TfL's statusSeverity values that mean no trouble: Good Service, No Issues, Information. Lower numbers are worse.
FINE_SERVICE = (10, 18, 19)
ROAD = r'^[ABM][0-9]+'  # a road number at the start of a stretch's name ("M11 to J8"): named in the drive's row
OPTION_FIELDS = ('person', 'dir', 'name', 'note', 'alert', 'caption', 'segs')
SEGMENT_FIELDS = ('kind', 'mins', 'label', 'usual')
# The panel_journeys action's arguments, field by field (journeys.py).
ACTION_FIELDS = dict(zip(OPTION_FIELDS, ('opt_people', 'opt_dirs', 'opt_names', 'opt_notes', 'opt_alerts',
                                         'opt_captions', 'opt_segs')))
ACTION_FIELDS.update(zip(SEGMENT_FIELDS, ('seg_kinds', 'seg_mins', 'seg_labels', 'seg_usual')))


def sources(journeys, keys=None):
    """Each request a snapshot reads, by the name of its reply: `<person>_<route>` for TfL, `<person>_<stretch>_now`
    and `<person>_<stretch>_usual` for Waze, stretches counted in the direction of travel. `keys`: only these people."""
    plan = {}
    for person in journeys['people']:
        if keys is not None and person['key'] not in keys:
            continue
        key = person['key']
        for i, route in enumerate(person.get('transit', [])):
            plan[f'{key}_{i}'] = dict(kind='transit', person=key, name=route['name'], via=route['via'])
        for j in range(len(person.get('drive', []))):
            for when in ('now', 'usual'):
                plan[f'{key}_{j}_{when}'] = dict(kind='drive', person=key, stretch=j, when=when)
    return plan


def transit_path(origin, destination, via):
    return (f'Journey/JourneyResults/{quote(origin, safe=",.-")}/to/{quote(destination, safe=",.-")}'
            f'?via={via}&mode={MODES}&journeyPreference=leasttime')


def stamp(text):
    """TfL's local times ("2026-12-15T08:21:00") as a POSIX timestamp."""
    if not isinstance(text, str):
        return None
    try:
        at = datetime.fromisoformat(text)
    except ValueError:
        return None
    return (at if at.tzinfo else at.replace(tzinfo=LONDON)).timestamp()


def minutes(seconds):
    return int((seconds + 30) // 60)


def place(point):
    name = point.get('commonName') if isinstance(point, dict) else None
    return re.sub(DEST_SUFFIX, '', name) if isinstance(name, str) else ''


def listed(names):
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


def transit(source, content, direction, now, line_names):
    """One row from TfL's reply: its fastest trip, laid out from now."""
    trips = content.get('journeys') if isinstance(content, dict) else None
    best = None
    for trip in trips if isinstance(trips, list) else []:
        legs = trip.get('legs') if isinstance(trip, dict) else None
        arrive = stamp(trip.get('arrivalDateTime')) if isinstance(trip, dict) else None
        if isinstance(legs, list) and legs and arrive is not None and (best is None or arrive < best[0]):
            best = (arrive, [leg for leg in legs if isinstance(leg, dict)])
    if best is None:
        return None
    statuses = {}  # line id -> its worst status that is trouble
    for line in content.get('lines') or []:
        listed_statuses = line.get('lineStatuses') if isinstance(line, dict) else None
        worst = None
        for status in listed_statuses if isinstance(listed_statuses, list) else []:
            severity = status.get('statusSeverity') if isinstance(status, dict) else None
            if isinstance(severity, int) and not isinstance(severity, bool) and severity not in FINE_SERVICE \
                    and (worst is None or severity < worst['statusSeverity']):
                worst = status
        if worst is not None:
            statuses[line.get('id')] = str(worst.get('statusSeverityDescription', '')).lower()
    legs = best[1]
    rides = [i for i, leg in enumerate(legs) if (leg.get('mode') or {}).get('id') != 'walking']
    segs, at = [], now
    names, alert, first_walk, last_walk = [], '', 0, 0

    def add(kind, mins, label='', usual=0):
        if mins <= 0:
            return
        if kind == 'gap' and segs and segs[-1]['kind'] == 'gap':
            segs[-1]['mins'] += mins
        else:
            segs.append(dict(kind=kind, mins=mins, label=label, usual=usual))

    for i, leg in enumerate(legs):
        duration = leg.get('duration')
        duration = duration if isinstance(duration, int) and not isinstance(duration, bool) else 0
        if i not in rides:
            outside = not rides or i < rides[0] or i > rides[-1]
            add('walk' if outside else 'gap', duration)
            first_walk += duration if rides and i < rides[0] else 0
            last_walk += duration if rides and i > rides[-1] else 0
            at += duration * 60
            continue
        depart, arrive = stamp(leg.get('departureTime')), stamp(leg.get('arrivalTime'))
        if depart is not None and depart > at:
            add('gap', minutes(depart - at))
            at = depart
        ride = minutes(arrive - depart) if depart is not None and arrive is not None and arrive > depart else duration
        options = leg.get('routeOptions') or [{}]
        option = options[0] if isinstance(options[0], dict) else {}
        ident = option.get('lineIdentifier') if isinstance(option.get('lineIdentifier'), dict) else {}
        key = ident.get('id') or (leg.get('mode') or {}).get('id') or ''
        name = line_names.get(key) or ident.get('name') or option.get('name') or key
        add('ride', ride, key)
        at += ride * 60
        if name not in names:
            names.append(name)
        if key in statuses and not alert:
            alert = f'{name}: {statuses[key]}'
    if not segs:
        return None
    changes = []
    for i in rides[:-1]:
        stop = place(legs[i].get('arrivalPoint'))
        if stop and stop not in changes:
            changes.append(stop)
    parts = []
    if direction == 'H' and first_walk:
        parts.append(f'{first_walk} min walk to {place(legs[rides[0]].get("departurePoint"))}')
    if changes:
        parts.append('change at ' + listed(changes))
    if direction == 'W' and last_walk:
        parts.append(f'{last_walk} min walk from {place(legs[rides[-1]].get("arrivalPoint"))}')
    caption = ' · '.join(parts)
    return dict(name=source['name'], note=alert or ' · '.join(names), alert=1 if alert else 0,
                caption=caption[:1].upper() + caption[1:], segments=segs)


def fastest(reply):
    """The quickest of Waze's routes, in minutes."""
    routes = reply.get('routes') if isinstance(reply, dict) else None
    times = [r['duration'] for r in routes if isinstance(r, dict) and isinstance(r.get('duration'), (int, float))
             and not isinstance(r.get('duration'), bool)] if isinstance(routes, list) else []
    return min(times) if times else None


def drive(person, replies, names):
    """One row: a block per stretch, now and as usual; None unless every stretch has a time now."""
    segs = []
    for j, name in enumerate(names):
        now = fastest(replies.get(f"{person['key']}_{j}_now"))
        if now is None:
            return None
        usual = fastest(replies.get(f"{person['key']}_{j}_usual"))
        segs.append(dict(kind='road', mins=max(1, int(now + 0.5)), label=name,
                         usual=max(1, int((now if usual is None else usual) + 0.5))))
    roads = []
    for name in names:
        road = re.match(ROAD, name)
        if road and road[0] not in roads:
            roads.append(road[0])
    return dict(name='via ' + listed(roads) if roads else 'by road', note='', alert=0, caption='', segments=segs)


def answered(source, reply):
    if source['kind'] == 'transit':
        return isinstance(reply, dict) and reply.get('status') == 200 and isinstance(reply.get('content'), dict)
    return isinstance(reply, dict) and isinstance(reply.get('routes'), list)


def snapshot(journeys, replies, now, directions, keys=None):
    """The panel_journeys action's arrays, or None if no request was answered. `directions`: person key -> 'W' (to
    work) or 'H' (home); `now` a datetime; `keys`: only these people (one automation's), default all."""
    plan = sources(journeys, keys)
    if not any(answered(source, replies.get(key)) for key, source in plan.items()):
        return None
    line_names = {line['key']: line['name'] for line in journeys['all_lines']}
    options = []
    for person in journeys['people']:
        if keys is not None and person['key'] not in keys:
            continue
        direction = directions[person['key']]
        found = []
        if 'drive' in person:
            names = [s['name'] for s in person['drive']]
            found.append(drive(person, replies, names if direction == 'W' else names[::-1]))
        for key, source in plan.items():
            if source['kind'] == 'transit' and source['person'] == person['key']:
                reply = replies.get(key)
                if answered(source, reply):
                    found.append(transit(source, reply['content'], direction, now.timestamp(), line_names))
        options += [dict(o, person=person['key'], dir=direction) for o in found if o]
    out = {ACTION_FIELDS[f]: [] for f in (*OPTION_FIELDS, *SEGMENT_FIELDS)}
    for o in options:
        for f in OPTION_FIELDS:
            out[ACTION_FIELDS[f]].append(len(o['segments']) if f == 'segs' else o[f])
        for s in o['segments']:
            for f in SEGMENT_FIELDS:
                out[ACTION_FIELDS[f]].append(s[f])
    return out


def fetch(path):
    try:
        result = subprocess.run(['curl', '--silent', '--show-error', '--max-time', '15', '--write-out', '\n%{http_code}',
                                 f'{API}/{path}'], check=True, capture_output=True, text=True)
        body, status = result.stdout.rsplit('\n', 1)
        return dict(status=int(status), content=json.loads(body))
    except (OSError, subprocess.CalledProcessError, ValueError):
        return dict(status=0)


def main():
    from .house import HOUSE

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--home', help='home as latitude,longitude')
    parser.add_argument('--work', action='append', default=[], help='person=latitude,longitude, once per person')
    parser.add_argument('--direction', choices='WH', default='W', help='W: to work, H: home')
    parser.add_argument('--replay', type=Path, help='read a captured response set')
    parser.add_argument('--capture', type=Path, help='save the response set and clock for replay')
    args = parser.parse_args()
    journeys = HOUSE['journeys']
    if args.replay:
        capture = json.loads(args.replay.read_text())
    else:
        if not args.home:
            parser.error('--home is needed to ask TfL')
        work = dict(w.split('=', 1) for w in args.work)
        replies = {}
        for key, source in sources(journeys).items():
            if source['kind'] == 'transit' and source['person'] in work:
                ends = (args.home, work[source['person']])[::1 if args.direction == 'W' else -1]
                replies[key] = fetch(transit_path(*ends, source['via']))
        capture = dict(now=datetime.now(timezone.utc).isoformat(),
                       directions={p['key']: args.direction for p in journeys['people']}, replies=replies)
    if args.capture:
        args.capture.write_text(json.dumps(capture, indent=2, ensure_ascii=False) + '\n')
    payload = snapshot(journeys, capture['replies'], datetime.fromisoformat(capture['now']), capture['directions'])
    if payload is None:
        parser.exit(1, 'No journeys: every request failed\n')
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
