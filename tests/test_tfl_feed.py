"""Offline replay of TfL's feeds and edge cases for the Tab5 data contract."""
from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import unittest

from tools.dashboard.house import HOUSE
from tools.dashboard.tfl_feed import ACTION_FIELDS, snapshot, sources

FIXTURE = Path(__file__).with_name('fixtures') / 'tfl-stratford.json'
CAPTURE = json.loads(FIXTURE.read_text())
NOW = datetime.fromisoformat(CAPTURE['now'])
PLAN = sources(HOUSE['tube'])
JOURNEY = 'stratford_journey_jubilee'


def trains(payload):
    return [dict(zip(ACTION_FIELDS, values)) for values in zip(*payload.values(), strict=True)]


def response(key, content):
    """Use a single fixture feed to test its parsing without the other feeds."""
    return {key: PLAN[key]}, {key: dict(status=200, content=content)}


class TubeFeedTest(unittest.TestCase):
    def test_live_capture_exercises_every_card(self):
        rows = trains(snapshot(PLAN, CAPTURE['replies'], NOW))
        counts = Counter((a['stops'], a['lines'], a['dirs']) for a in rows)
        self.assertEqual(counts, {
            ('stratford', 'central', 'W'): 4, ('stratford', 'central', 'E'): 4,
            ('bank', 'central', 'W'): 4, ('bank', 'central', 'E'): 4,
            ('stratford_el', 'elizabeth', 'W'): 4, ('stratford_el', 'elizabeth', 'E'): 4,
            ('stratford_intl', 'dlr', 'S'): 3,
            ('stratford', 'jubilee', 'W'): 3, ('stratford', 'jubilee', 'E'): 4,
        })
        self.assertEqual([a['secs'] for a in rows], sorted(a['secs'] for a in rows))
        for a in rows:
            if a['lines'] == 'elizabeth':
                self.assertEqual(a['dirs'], 'E' if a['dests'] == 'Shenfield' else 'W')
            if a['lines'] in ('elizabeth', 'dlr'):
                self.assertEqual(a['wheres'], '')
            if a['lines'] == 'jubilee':
                if a['dirs'] == 'W':
                    self.assertTrue(a['dests'].endswith(' (plan)'))
                    self.assertEqual(a['wheres'], 'TfL Journey Planner')
                else:
                    self.assertTrue(a['wheres'])
                    self.assertEqual(a['dests'], 'Stratford')
        inbound = [a['vehicles'] for a in rows if a['lines'] == 'jubilee' and a['dirs'] == 'E']
        self.assertEqual(len(set(inbound)), len(inbound))

    def test_elizabeth_uses_departure_and_ignores_misleading_direction(self):
        at = NOW.replace(microsecond=0) + timedelta(seconds=120)
        paddington = {
            'naptanId': '910GSTFD', 'destinationNaptanId': '910GPADTLL',
            'destinationName': 'Paddington', 'platformName': 'Platform Unknown',
            'direction': 'outbound', 'estimatedTimeOfArrival': NOW.isoformat(),
            'estimatedTimeOfDeparture': at.isoformat(), 'scheduledTimeOfDeparture': at.isoformat(),
        }
        data = [
            paddington, dict(paddington, platformName='Platform 5'),
            dict(paddington, departureStatus='Cancelled'),
            dict(paddington, destinationNaptanId='910GSTFD'),
            dict(paddington, estimatedTimeOfDeparture=(NOW - timedelta(seconds=1)).isoformat()),
            dict(paddington, destinationNaptanId='unknown'),
            dict(paddington, destinationNaptanId='heathrow', platformName='Platform 5',
                 destinationName='Heathrow', estimatedTimeOfDeparture=None),
        ]
        plan, replies = response('stratford_el', data)
        rows = trains(snapshot(plan, replies, NOW))
        self.assertEqual([(a['dests'], a['dirs'], a['secs']) for a in rows],
                         [('Paddington', 'W', int((at - NOW).total_seconds())),
                          ('Heathrow (plan)', 'W', int((at - NOW).total_seconds()))])

    def test_live_tube_counts_down_from_absolute_tfl_timestamp(self):
        p = deepcopy(next(p for p in CAPTURE['replies']['bank']['content'] if p['expectedArrival'] > CAPTURE['now']))
        p['expectedArrival'] = (NOW + timedelta(seconds=60)).isoformat()
        p['timeToStation'] = 600
        plan, replies = response('bank', [p])
        self.assertEqual(snapshot(plan, replies, NOW)['secs'], [60])
        self.assertEqual(snapshot(plan, replies, NOW + timedelta(seconds=30))['secs'], [30])
        self.assertEqual(snapshot(plan, replies, NOW + timedelta(seconds=61))['secs'], [])

    def test_journey_time_is_london_local_and_can_cross_midnight(self):
        trip = deepcopy(CAPTURE['replies'][JOURNEY]['content']['journeys'][0])
        trip['legs'][0]['departureTime'] = '2026-07-08T00:01:30'
        walk = deepcopy(trip)
        walk['legs'][0]['mode'] = {'id': 'walking'}
        wrong_stop = deepcopy(trip)
        wrong_stop['legs'][0]['arrivalPoint'] = {'naptanId': 'elsewhere'}
        disrupted = deepcopy(trip)
        disrupted['legs'][0]['isDisrupted'] = True
        bad_leg = {'legs': [None]}
        bad_point = deepcopy(trip)
        bad_point['legs'][0]['departurePoint'] = None
        bad_options = deepcopy(trip)
        bad_options['legs'][0]['routeOptions'] = [None, {'lineIdentifier': None}]
        plan, replies = response(JOURNEY, {'journeys': [
            trip, trip, walk, wrong_stop, disrupted, bad_leg, bad_point, bad_options,
        ]})
        summer = datetime(2026, 7, 7, 22, 59, 30, tzinfo=timezone.utc)
        self.assertEqual(snapshot(plan, replies, summer)['secs'], [120])

    def test_failed_feed_does_not_suppress_healthy_lines(self):
        for bad in ({}, {'status': 429, 'content': []}, {'status': 200, 'content': 'error'}):
            with self.subTest(bad=bad):
                rows = trains(snapshot(PLAN, dict(CAPTURE['replies'], bank=bad), NOW))
                self.assertNotIn('bank', {a['stops'] for a in rows})
                self.assertEqual({a['lines'] for a in rows}, {'central', 'dlr', 'elizabeth', 'jubilee'})
        replies = dict(CAPTURE['replies'], **{JOURNEY: {'status': 200, 'content': []}})
        rows = trains(snapshot(PLAN, replies, NOW))
        self.assertFalse(any(a['lines'] == 'jubilee' and a['dirs'] == 'W' for a in rows))

    def test_all_feeds_unavailable_leaves_previous_snapshot_to_age(self):
        replies = {key: dict(status=504) for key in PLAN}
        self.assertIsNone(snapshot(PLAN, replies, NOW))

    def test_named_platform_outside_the_map_is_not_treated_as_stratford(self):
        source = PLAN['stratford']
        arrival = next(p for p in CAPTURE['replies']['stratford']['content'] if p['lineId'] == 'jubilee')
        now = datetime.fromisoformat(arrival['expectedArrival']) - timedelta(seconds=60)
        named = dict(arrival, currentLocation='At London Bridge Platform 4', vehicleId='101')
        generic = dict(arrival, currentLocation='At Platform', vehicleId='102')
        plan, replies = response('stratford', [named, generic])
        self.assertEqual(source['naptan'], named['naptanId'])
        self.assertEqual(snapshot(plan, replies, now)['wheres'], ['At London Bridge', 'At Platform'])

    def test_bad_scalar_fields_do_not_abort_other_predictions(self):
        bank = deepcopy(CAPTURE['replies']['bank']['content'])
        bank.insert(0, dict(bank[0], lineId=[], platformName={}, vehicleId=[3]))
        bank[1].update(vehicleId=[3], currentLocation={}, direction=[])
        board = deepcopy(CAPTURE['replies']['stratford_el']['content'])
        board.insert(0, dict(board[0], destinationNaptanId=[], departureStatus=72))
        replies = dict(CAPTURE['replies'], bank=dict(status=200, content=bank),
                       stratford_el=dict(status=200, content=board))
        rows = trains(snapshot(PLAN, replies, NOW))
        self.assertEqual({a['lines'] for a in rows}, {'central', 'elizabeth', 'dlr', 'jubilee'})

    def test_successful_empty_feeds_can_clear_stale_rows(self):
        replies = {key: dict(status=200, content={'journeys': []} if key == JOURNEY else []) for key in PLAN}
        self.assertEqual(snapshot(PLAN, replies, NOW), {field: [] for field in ACTION_FIELDS})


if __name__ == '__main__':
    unittest.main()
