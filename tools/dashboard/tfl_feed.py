"""Turn TfL responses into one Tab5 arrival snapshot, without Home Assistant.

Run from the repo with python -m tools.dashboard.tfl_feed. A saved response
set and an explicit time make the same run reproducible without the network.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from zoneinfo import ZoneInfo

API = 'https://api.tfl.gov.uk'
LONDON = ZoneInfo('Europe/London')
CARD_ROWS = 4
FIELDS = ('stop', 'line', 'dir', 'dest', 'where', 'secs', 'vehicle')
ACTION_FIELDS = ('stops', 'lines', 'dirs', 'dests', 'wheres', 'secs', 'vehicles')
OPTIONAL_FIELDS = ('vehicles',)  # a panel reads the snapshot without them, as trains without a vehicle
CARDINALS = {'westbound': 'W', 'eastbound': 'E', 'northbound': 'N', 'southbound': 'S'}
OPPOSITE = dict(zip('WENS', 'EWSN'))
DEST_SUFFIX = r' (Underground|DLR|Rail) Station$'
PLATFORM_SUFFIX = r'(?i)^((?:at|left|departed|leaving|approaching)\s+.+?)\s+platform(?:\s+\S.*)?$'
CANCELLED = ('cancelled', 'canceled')
PLANNED = ' (plan)'  # after a train's destination when the time is the timetable's or the planner's
PLANNER = 'TfL Journey Planner'  # where a planned train is


def sources(tube):
    """Return each request and the stop-specific information its rows need."""
    lines = {line['key']: line for line in tube['lines']}
    plan = {}
    for stop in tube['stops']:
        key, naptan = stop['key'], stop['naptan']
        line_ids = ','.join(stop['lines'])
        terminal = stop.get('ends', {})
        journeys = stop.get('journeys', {})
        if board := stop.get('departure_board'):
            plan[key] = dict(kind='board', stop=key, naptan=naptan, line=line_ids, **board,
                             path=f'/StopPoint/{naptan}/ArrivalDepartures?lineIds={line_ids}')
        else:
            plan[key] = dict(
                kind='arrivals', stop=key, naptan=naptan,
                lines={line: lines[line]['axis'] for line in stop['lines']},
                directions={line: lines[line].get('directions', {}) for line in stop['lines']},
                terminal=terminal, journeys=list(journeys),
                path=f'/Line/{line_ids}/Arrivals/{naptan}',
            )
        for line, target in journeys.items():
            plan[f'{key}_journey_{line}'] = dict(
                kind='journey', stop=key, naptan=naptan, line=line,
                target=target, direction=terminal[line],
                path=(f'/Journey/JourneyResults/{naptan}/to/{target}?mode=tube'
                      '&calcOneDirection=true&useRealTimeLiveArrivals=true'),
            )
    return plan


def text(value):
    return value if isinstance(value, str) else ''


def timestamp(text, default_zone=None):
    if not isinstance(text, str):
        return None
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        if default_zone is None:
            return None
        stamp = stamp.replace(tzinfo=default_zone)
    return stamp.timestamp()


def row(source, line, direction, dest, where, at, vehicle='', identity=None):
    return (
        at, identity,
        dict(stop=source['stop'], line=line, dir=direction, dest=dest, where=where, vehicle=vehicle),
    )


def arrival_rows(source, predictions):
    for p in predictions:
        if not isinstance(p, dict) or p.get('naptanId') != source['naptan']:
            continue
        line = text(p.get('lineId'))
        if line not in source['lines']:
            continue
        dest = text(p.get('destinationName')) or text(p.get('towards'))
        ending = p.get('destinationNaptanId') == source['naptan']
        end = source['terminal'].get(line)
        # The panel uses a bare "At Platform" as shorthand for the target.
        # A named platform may be at a station outside the schematic.
        where = re.sub(PLATFORM_SUFFIX, r'\1', text(p.get('currentLocation')))
        if line in source['journeys']:
            # Incoming terminus trains can be mapped, but only the Journey
            # Planner contributes rows to the opposite-direction departure card.
            if not ending or not where:
                continue
            direction = OPPOSITE[end]
        elif ending:
            continue
        else:
            platform = text(p.get('platformName')).split(' ', 1)[0].lower()
            direction = end or CARDINALS.get(platform) or source['directions'][line].get(text(p.get('direction')))
        at = timestamp(p.get('expectedArrival'))
        if direction in tuple(source['lines'][line]) and dest and at is not None:
            vehicle = text(p.get('vehicleId'))
            yield row(source, line, direction, re.sub(DEST_SUFFIX, '', dest), where, at,
                      vehicle, vehicle or (dest, at))


def board_rows(source, predictions):
    for p in predictions:
        if not isinstance(p, dict) or p.get('naptanId') != source['naptan']:
            continue
        if text(p.get('departureStatus')).lower() in CANCELLED:
            continue
        dest_id = text(p.get('destinationNaptanId'))
        if not dest_id or dest_id == source['naptan']:
            continue
        # Known destinations take precedence over platforms that can be reassigned.
        direction = source['destinations'].get(dest_id) or source['platforms'].get(text(p.get('platformName')))
        dest = text(p.get('destinationName'))
        estimated = timestamp(p.get('estimatedTimeOfDeparture'))
        scheduled = timestamp(p.get('scheduledTimeOfDeparture'))
        at = estimated if estimated is not None else scheduled
        if direction and dest and at is not None:
            name = re.sub(DEST_SUFFIX, '', dest)
            if estimated is None:
                name += PLANNED
            yield row(source, source['line'], direction, name, '', at,
                      identity=(dest_id, scheduled if scheduled is not None else at))


def journey_rows(source, journeys):
    for trip in journeys:
        legs = trip.get('legs') if isinstance(trip, dict) else None
        if not isinstance(legs, list) or len(legs) != 1 or not isinstance(legs[0], dict):
            continue
        leg = legs[0]
        mode, start, end = (leg.get(field) for field in ('mode', 'departurePoint', 'arrivalPoint'))
        if (not all(isinstance(point, dict) for point in (mode, start, end))
                or mode.get('id') != 'tube'
                or start.get('naptanId') != source['naptan']
                or end.get('naptanId') != source['target']
                or leg.get('isDisrupted')):
            continue
        at = timestamp(leg.get('departureTime'), LONDON)
        options = leg.get('routeOptions')
        if at is None or not isinstance(options, list):
            continue
        for option in options:
            line = option.get('lineIdentifier') if isinstance(option, dict) else None
            if not isinstance(line, dict) or line.get('id') != source['line']:
                continue
            destinations = option.get('directions')
            if not isinstance(destinations, list):
                continue
            dest = next((value for value in destinations if isinstance(value, str) and value), '')
            if dest:
                name = re.sub(DEST_SUFFIX, '', dest)
                yield row(source, source['line'], source['direction'], name + PLANNED,
                          PLANNER, at, identity=at)
                break


def snapshot(plan, responses, now):
    """Return action arrays, or None if every feed failed."""
    candidates = []
    answered = False
    for key, source in plan.items():
        reply = responses.get(key)
        if not isinstance(reply, dict) or reply.get('status') != 200:
            continue
        content = reply.get('content')
        if source['kind'] == 'journey':
            content = content.get('journeys') if isinstance(content, dict) else None
        if not isinstance(content, list):
            continue
        answered = True
        parse = {'arrivals': arrival_rows, 'board': board_rows, 'journey': journey_rows}[source['kind']]
        candidates.extend(parse(source, content))
    if not answered:
        return None
    rows = []
    seen = defaultdict(set)
    now_seconds = now.timestamp()
    for at, identity, train in sorted(candidates, key=lambda candidate: candidate[0]):
        if at < now_seconds:
            continue
        group = train['stop'], train['line'], train['dir']
        if identity in seen[group] or len(seen[group]) >= CARD_ROWS:
            continue
        seen[group].add(identity)
        rows.append(dict(train, secs=int(at - now_seconds)))
    return {name: [train[field] for train in rows] for name, field in zip(ACTION_FIELDS, FIELDS)}


def fetch(source):
    try:
        result = subprocess.run(
            ['curl', '--silent', '--show-error', '--max-time', '10',
             '--write-out', '\n%{http_code}', API + source['path']],
            check=True, capture_output=True, text=True,
        )
        body, status = result.stdout.rsplit('\n', 1)
        return dict(status=int(status), content=json.loads(body))
    except (OSError, subprocess.CalledProcessError, ValueError):
        return dict(status=0)


def main():
    from .house import HOUSE

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay', type=Path, help='read a captured response set')
    parser.add_argument('--capture', type=Path, help='save the response set and clock for replay')
    args = parser.parse_args()
    plan = sources(HOUSE['tube'])
    if args.replay:
        capture = json.loads(args.replay.read_text())
    else:
        with ThreadPoolExecutor(max_workers=min(5, len(plan))) as executor:
            replies = dict(zip(plan, executor.map(fetch, plan.values())))
        capture = dict(now=datetime.now(timezone.utc).isoformat(), replies=replies)
    if args.capture:
        args.capture.write_text(json.dumps(capture, indent=2) + '\n')
    payload = snapshot(plan, capture['replies'], datetime.fromisoformat(capture['now']))
    if payload is None:
        statuses = {key: reply.get('status') for key, reply in capture['replies'].items()}
        parser.exit(1, f'TfL snapshot unavailable. HTTP statuses {statuses}\n')
    print(json.dumps(payload, indent=2))


if __name__ == '__main__':
    main()
