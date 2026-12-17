"""Turn TfL Journey Planner and Waze replies into one Tab5 journeys snapshot, without Home Assistant.

generated/home-assistant/tab5-journeys.yaml does the same in Jinja (journey_feed.jinja); tests/test_home_assistant.py checks
that the two agree. Run from the repository root with python -m tools.dashboard.journey_feed to ask TfL for the
transit routes in house.yaml (Waze is reached only through Home Assistant):

    python3 -m tools.dashboard.journey_feed --home 51.53,-0.12 --work mafalda=51.50,-0.13 --via mafalda=940GZZLUBNK --capture /tmp/j.json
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
# A row's words, which journey_feed.jinja takes as `words`.
WORDS = dict(via='via ', by_road='by road', walk_to=' min walk to ', walk_from=' min walk from ', change_at='change at ',
             leaves_from='from ')
ROAD = r'^[ABM][0-9]+'  # a road number at the start of a stretch's name ("M11 to J8"): named in the drive's row
OPTION_FIELDS = ('person', 'dir', 'name', 'note', 'alert', 'caption', 'segs')
SEGMENT_FIELDS = ('kind', 'mins', 'label', 'usual')
# The panel_journeys action's arguments, field by field (journeys.py).
ACTION_FIELDS = dict(zip(OPTION_FIELDS, ('opt_people', 'opt_dirs', 'opt_names', 'opt_notes', 'opt_alerts',
                                         'opt_captions', 'opt_segs')))
ACTION_FIELDS.update(zip(SEGMENT_FIELDS, ('seg_kinds', 'seg_mins', 'seg_labels', 'seg_usual')))


def sources(journeys, keys=None):
    """Each request a snapshot reads, by the name of its reply: `<person>_trips` for TfL's fastest trips and
    `<person>_via_<n>` for those through each of the person's `via` stops, `<person>_<stretch>_now`
    and `<person>_<stretch>_usual` for Waze, stretches counted in the direction of travel, and `<person>_whole_now`
    for the whole drive. `keys`: only these people."""
    plan = {}
    for person in journeys['people']:
        if keys is not None and person['key'] not in keys:
            continue
        key = person['key']
        if 'transit' in person:
            routes = person['transit']['routes']
            plan[f'{key}_trips'] = dict(kind='transit', person=key, routes=routes)
            for n in range(person['transit'].get('via', 0)):
                plan[f'{key}_via_{n}'] = dict(kind='transit', person=key, routes=routes, via=n)
        for j in range(person['drive']['stretches'] if 'drive' in person else 0):
            for when in ('now', 'usual'):
                plan[f'{key}_{j}_{when}'] = dict(kind='drive', person=key, stretch=j, when=when)
        if 'drive' in person:
            plan[f'{key}_whole_now'] = dict(kind='drive', person=key, stretch=None, when='now')
    return plan


def transit_path(origin, destination, via=None):
    """TfL's few fastest trips (usually three, often two of them the same way at different times); `via` a stop's
    NaPTAN ID that the trips must pass through."""
    return (f'Journey/JourneyResults/{quote(origin, safe=",.-")}/to/{quote(destination, safe=",.-")}'
            f'?mode={MODES}&journeyPreference=leasttime' + (f'&via={quote(via)}' if via else ''))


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


def line_of(leg):
    """A leg's TfL line id ('central'), or '' for a walk or an unknown leg."""
    options = leg.get('routeOptions') if isinstance(leg, dict) else None
    option = options[0] if isinstance(options, list) and options and isinstance(options[0], dict) else {}
    ident = option.get('lineIdentifier')
    return ident.get('id') or '' if isinstance(ident, dict) else ''


def ridden(legs):
    """The lines a trip rides, in order: its legs other than walks."""
    return [line_of(leg) for leg in legs
            if isinstance(leg, dict) and ((leg.get('mode') if isinstance(leg.get('mode'), dict) else {}).get('id')
                                          != 'walking')]


def statuses_of(content):
    """Line id -> the worst of its statuses that is trouble, in lower case ('minor delays')."""
    statuses = {}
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
    return statuses


def transit(routes, contents, direction, now, line_names):
    """Up to `routes` rows from TfL's replies to one person's searches: the soonest arrival of each different way (the
    lines ridden, in order), soonest first, each laid out from now. A row on a line with trouble says so in its note."""
    found, statuses = [], {}
    for content in contents:
        trips = content.get('journeys')
        for trip in trips if isinstance(trips, list) else []:
            legs = trip.get('legs') if isinstance(trip, dict) else None
            arrive = stamp(trip.get('arrivalDateTime')) if isinstance(trip, dict) else None
            if isinstance(legs, list) and legs and arrive is not None:
                found.append((arrive, [leg for leg in legs if isinstance(leg, dict)]))
        statuses.update(statuses_of(content))
    found.sort(key=lambda trip: trip[0])  # stable: a tie keeps the order of the searches
    rows, ways = [], []
    for _, legs in found:
        way = ridden(legs)
        if way in ways:
            continue
        ways.append(way)
        row = trip_row(legs, statuses, direction, now, line_names)
        if row:
            rows.append(row)
        if len(rows) == routes:
            break
    return rows


def trip_row(legs, statuses, direction, now, line_names):
    """One trip as a row: named by its lines, its note when and where it leaves (or a line's trouble), its bar."""
    rides = [i for i, leg in enumerate(legs) if (leg.get('mode') or {}).get('id') != 'walking']
    segs, at = [], now
    names, alert, first_walk, last_walk = [], '', 0, 0

    def add(kind, mins, label='', usual=0):
        if mins <= 0:
            return
        if kind in ('gap', 'walk') and segs and segs[-1]['kind'] == kind:  # one block per wait or walk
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
        parts.append(f'{first_walk}{WORDS["walk_to"]}{place(legs[rides[0]].get("departurePoint"))}')
    if changes:
        parts.append(WORDS['change_at'] + listed(changes))
    if direction == 'W' and last_walk:
        parts.append(f'{last_walk}{WORDS["walk_from"]}{place(legs[rides[-1]].get("arrivalPoint"))}')
    caption = ' · '.join(parts)
    leaves = ''
    if rides:
        first = legs[rides[0]]
        when = first.get('departureTime')
        stop = place(first.get('departurePoint'))
        leaves = ((when[11:16] + ' ' if isinstance(when, str) and len(when) >= 16 else '') +
                  (WORDS['leaves_from'] + stop if stop else '')).strip()
    return dict(name=' + '.join(names) if names else 'Walk', note=alert or leaves, alert=1 if alert else 0,
                caption=caption[:1].upper() + caption[1:], segments=segs)


def fastest(reply):
    """The quickest of Waze's routes, in minutes."""
    routes = reply.get('routes') if isinstance(reply, dict) else None
    times = [r['duration'] for r in routes if isinstance(r, dict) and isinstance(r.get('duration'), (int, float))
             and not isinstance(r.get('duration'), bool)] if isinstance(routes, list) else []
    return min(times) if times else None


def usual_for(mins, now, usual):
    """A block's usual minutes beside its `mins` now (rounded, maybe scaled): Waze's ratio of `now` to `usual`, nudged
    so that the panels' test in whole minutes (journeys_logic.traffic) gives the colour Waze's own times give. A short
    stretch scaled down can otherwise turn 1.06 into 5 over 4, slow."""
    from logic.journeys_logic import QUEUE_PERCENT, SLOW_PERCENT
    up = lambda a, b: (a + b - 1) // b  # a over b, rounded up
    want = max(1, int(mins * usual / now + 0.5))
    if now * 100 > usual * QUEUE_PERCENT:
        lo, hi = 1, up(mins * 100, QUEUE_PERCENT) - 1
    elif now * 100 > usual * SLOW_PERCENT:
        lo, hi = up(mins * 100, QUEUE_PERCENT), up(mins * 100, SLOW_PERCENT) - 1
    else:
        lo, hi = up(mins * 100, SLOW_PERCENT), want
    return max(lo, min(want, hi)) if lo <= hi else want


def drive(person, replies, names):
    """One row: a block per stretch, now and as usual; None unless every stretch has a time now. Waze's times for the
    stretches add up to more than its time for the whole drive (each request starts and ends at a point, where the
    drive does not stop), so when the whole drive has a time, every stretch's times now and as usual are scaled by
    the whole over the stretches' sum: the blocks add up to the whole, and each keeps its traffic. Minutes are
    rounded as they add up, so that the rounding does not add up too."""
    nows, usuals = [], []
    for j in range(len(names)):
        now = fastest(replies.get(f"{person['key']}_{j}_now"))
        if now is None:
            return None
        usual = fastest(replies.get(f"{person['key']}_{j}_usual"))
        nows.append(now)
        usuals.append(now if usual is None else usual)
    whole, total = fastest(replies.get(f"{person['key']}_whole_now")), sum(nows)
    scale = whole / total if whole is not None and total > 0 else 1
    segs, added, done = [], 0, 0
    for name, now, usual in zip(names, nows, usuals):
        added += now * scale
        upto = int(added + 0.5)
        mins = max(1, upto - done)
        segs.append(dict(kind='road', mins=mins, label=name, usual=usual_for(mins, now, usual)))
        done = upto
    roads = []
    for name in names:
        road = re.match(ROAD, name)
        if road and road[0] not in roads:
            roads.append(road[0])
    return dict(name=WORDS['via'] + listed(roads) if roads else WORDS['by_road'], note='', alert=0, caption='', segments=segs)


def answered(source, reply):
    if source['kind'] == 'transit':
        return isinstance(reply, dict) and reply.get('status') == 200 and isinstance(reply.get('content'), dict)
    return isinstance(reply, dict) and isinstance(reply.get('routes'), list)


def snapshot(journeys, replies, now, directions, keys=None, stretches=None):
    """The panel_journeys action's arrays, or None if no request was answered. `directions`: person key -> 'W' (to
    work) or 'H' (home); `now` a datetime; `keys`: only these people (one automation's), default all; `stretches`:
    person key -> the names of their drive's stretches, home first (kept with the places in Home Assistant's
    secrets), default "Stretch 1", "Stretch 2"..."""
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
            names = (stretches or {}).get(person['key']) or \
                [f'Stretch {j + 1}' for j in range(person['drive']['stretches'])]
            found.append(drive(person, replies, names if direction == 'W' else names[::-1]))
        searches = [(source, replies.get(key)) for key, source in plan.items()
                    if source['kind'] == 'transit' and source['person'] == person['key']]
        if searches:
            found += transit(searches[0][0]['routes'],
                             [reply['content'] for source, reply in searches if answered(source, reply)],
                             direction, now.timestamp(), line_names)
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
    parser.add_argument('--via', action='append', default=[], help="person=NaPTAN ID, once per stop, in house.yaml's order")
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
        stops = {}
        for v in args.via:
            who, stop = v.split('=', 1)
            stops.setdefault(who, []).append(stop)
        replies = {}
        for key, source in sources(journeys).items():
            if source['kind'] == 'transit' and source['person'] in work:
                ends = (args.home, work[source['person']])[::1 if args.direction == 'W' else -1]
                via = source.get('via')
                if via is not None and via >= len(stops.get(source['person'], [])):
                    continue
                replies[key] = fetch(transit_path(*ends, None if via is None else stops[source['person']][via]))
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
