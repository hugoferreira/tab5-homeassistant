"""The logic modules' decisions, checked against the values they should give. test_transpile.py checks that C++ and
Java give what Python gives; these check that Python gives what the panels should show."""
import pytest

from logic import alerts_logic as A
from logic import comfort_logic as C
from logic import festive_logic as F
from logic import forecast_logic as O
from logic import journeys_logic as J
from logic import panel_logic as P
from logic import power_logic as W
from logic import text_logic as X
from logic import tube_logic as T
from logic import yoshi_logic as Y


# ------------------------------------------------------------------ alerts

def quiet():
    """Every sensor read and well: closed, dry, full, nobody in."""
    a = A.Alerts()
    for i in range(A.CONTACTS):
        a.contacts[i].state = 'off'
    for i in range(A.LEAKS):
        a.leaks[i].state = 'off'
    for i in range(A.BATTERIES):
        a.batteries[i].known = True
        a.batteries[i].level = 100.0
    return a


def test_the_banner_shows_the_most_pressing_problem():
    watched = [i for i in range(A.CONTACTS) if A.CONTACT_BANNERS[i]]
    if not (A.LEAKS and watched and A.BATTERIES):
        pytest.skip('the house needs a leak sensor, a door that raises the banner and a battery')
    a = quiet()
    A.update(a)
    assert a.banner == '' and a.count == 0
    a.leaks[0].state = 'unavailable'
    A.update(a)
    assert a.banner == A.LEAK_OFFLINE[0]
    a.batteries[0].level = A.BATTERY_LOW[0]
    A.update(a)
    assert a.banner == A.BATTERY_BANNERS[0]
    a.contacts[watched[0]].state = 'on'
    A.update(a)
    assert a.banner == A.CONTACT_BANNERS[watched[0]] and A.watched(a) == watched[0] and A.watched_open(a)
    a.leaks[0].state = 'on'
    A.update(a)
    assert a.banner == A.LEAK_BANNERS[0]
    assert a.count == 3 and a.count_text == '3 need attention'


def change(day, minute, mday=3, month=12):
    c = A.Change()
    c.day, c.minute, c.mday, c.month = day, minute, mday, month
    return c


def test_a_change_reads_as_a_time_today_and_a_date_before():
    assert A.when(change(-1, 0), 20000) == ''
    assert A.when(change(20000, 8 * 60 + 5), 20000) == '08:05'
    assert A.when(change(19999, 8 * 60 + 5, 3, 12), 20000) == '3 Dec'
    assert A.when(change(19990, 0, 13, 9), 20000) == '13 Sep'


def test_a_presence_counts_minutes_for_a_day():
    assert A.minutes_since(change(20000, 600), 20000, 645) == 45
    assert A.minutes_since(change(19999, 23 * 60 + 50), 20000, 10) == 20  # over midnight
    assert A.minutes_since(change(19999, 600), 20000, 600) == -1          # a day or more: no duration
    assert A.minutes_since(change(20000, 700), 20000, 600) == 0           # ahead of the clock
    assert A.minutes_since(change(-1, 0), 20000, 600) == -1
    assert A.minutes_since(change(20000, 0), -1, 600) == -1
    assert A.duration(-1) == '' and A.duration(45) == ' · 45 min' and A.duration(75) == ' · 1 h'


# ------------------------------------------------------------------ the Tube

def test_the_train_to_catch_is_the_first_after_the_walk():
    card = next((c for c in range(T.CARDS) if T.STOP_WALK[T.CARD_STOP[c]] > 0), None)
    if card is None:
        pytest.skip('the house has no stop with a walk')
    walk = T.STOP_WALK[T.CARD_STOP[card]]
    t = T.Tube()
    T.setup(t)
    stop, line, way = T.STOP_KEYS[T.CARD_STOP[card]], T.LINE_KEYS[T.CARD_LINE[card]], T.CARD_DIR[card]
    for minutes in (walk - 1, walk, walk + 4):
        assert T.add(t, stop, line, way, 'To ' + str(minutes), 'At Leyton', '', minutes * 60 + 30)
    T.received(t, 9 * 60)
    T.pick(t, card)
    T.update(t, 0)
    v = t.views[0]
    assert T.catch_row(t, v, t.cards[card], 0) == 1 == v.catching
    assert v.rows[0].note == T.TOO_SOON
    assert v.rows[1].note == T.LEAVE_NOW and v.rows[1].fill == A.theme.SAGE
    assert v.rows[2].note == 'At Leyton'  # where it is, as TfL says
    T.update(t, 60)  # a minute on: the one that fitted is too soon now, and the next is the one
    assert t.views[0].catching == 2 and t.views[0].rows[1].note == T.TOO_SOON
    assert t.views[0].rows[2].note == 'Leave in 3 min'
    T.update(t, 30 * 60)  # all gone
    assert t.views[0].catching == -1


# ------------------------------------------------------------------ the panel's settings

def test_the_rotation_starts_after_ten_minutes_and_alternates():
    r = P.Rotation()
    forecast = 1
    assert P.rotate(r, True, P.ROTATE_AFTER_MS - 1, 3, forecast) == -1 and r.phase == -1 and not r.began
    assert P.rotate(r, True, P.ROTATE_AFTER_MS, 3, forecast) == P.HOME_PAGE and r.began and r.phase == 0
    assert P.rotate(r, True, P.ROTATE_AFTER_MS + 1000, P.HOME_PAGE, forecast) == -1 and not r.began
    assert P.rotate(r, True, P.ROTATE_AFTER_MS + P.ROTATE_EVERY_MS, P.HOME_PAGE, forecast) == forecast
    assert r.phase == 1 and not r.began
    assert P.rotate(r, True, P.ROTATE_AFTER_MS + 2 * P.ROTATE_EVERY_MS, forecast, forecast) == P.HOME_PAGE
    assert P.rotate(r, True, 1000, P.HOME_PAGE, forecast) == -1 and r.phase == -1  # a touch starts over
    r2 = P.Rotation()
    assert P.rotate(r2, True, P.ROTATE_AFTER_MS, forecast, forecast) == -1 and r2.began  # Forecast shows: it stays
    assert P.rotate(P.Rotation(), False, P.ROTATE_AFTER_MS * 3, 3, forecast) == -1


def test_a_sleep_choice_made_by_hand_holds_until_the_schedules_next_moment():
    s = P.Sleep()
    assert P.schedule_sleep(s, False) is False and s.scheduled == 0 and not s.on
    s.on = True  # by hand, by day
    assert P.schedule_sleep(s, False) is False and s.on  # the schedule has not moved: the choice holds
    assert P.schedule_sleep(s, True) is False and s.on and s.scheduled == 1  # 02:00, already on
    s.on = False  # by hand, at night
    assert P.schedule_sleep(s, True) is False and not s.on
    assert P.schedule_sleep(s, False) is False and s.scheduled == 0  # dawn: already off
    assert P.schedule_sleep(s, True) is True and s.on  # the next 02:00


def test_sleep_mode_unmutes_only_what_it_muted():
    m = P.Mute()
    assert P.sleep_mute(m, True) is True and m.on and m.by_sleep
    assert P.sleep_mute(m, False) is True and not m.on and not m.by_sleep
    m.on = True  # muted by hand
    assert P.sleep_mute(m, True) is False and not m.by_sleep
    assert P.sleep_mute(m, False) is False and m.on  # stays muted
    m = P.Mute(on=True, by_sleep=True)  # a restart during sleep mode
    assert P.sleep_mute(m, True) is False and m.by_sleep
    assert P.sleep_mute(m, False) is True and not m.on


def test_the_screensaver_starts_after_its_delay():
    for i, minutes in enumerate(P.SCREENSAVER_MINUTES):
        assert P.screensaver_of(P.SCREENSAVER_NAMES[i]) == i
        if minutes == 0:
            assert not P.screensaver_due(i, 10 ** 9)  # Off: only a double tap
        else:
            assert not P.screensaver_due(i, minutes * 60000 - 1) and P.screensaver_due(i, minutes * 60000)
    assert P.screensaver_of('Never') == P.SCREENSAVER_DEFAULT


def test_the_brightness_level():
    assert P.brightness_level(False, True, False) == P.LEVEL_ACTIVE
    assert P.brightness_level(False, False, False) == P.LEVEL_IDLE
    assert P.brightness_level(True, True, False) == P.LEVEL_NIGHT_ACTIVE
    assert P.brightness_level(True, False, False) == P.LEVEL_NIGHT
    for night in (False, True):
        for used in (False, True):
            assert P.brightness_level(night, used, True) == P.LEVEL_SLEEP


# ------------------------------------------------------------------ Power and text

def test_a_plug_on_a_locked_plugs_relay_asks_first():
    locked = [i for i in range(W.PLUGS) if W.PLUG_LOCKED[i]]
    free = [i for i in range(W.PLUGS) if not W.PLUG_LOCKED[i]]
    if not (locked and free):
        pytest.skip('the house needs a locked plug and another')
    pw = W.Power()
    for i in range(W.PLUGS):
        pw.plugs[i].state = 'on'
        pw.plugs[i].relay = f'switch.plug_{i}'
    assert W.tap(pw, free[0], False) == W.SWITCH
    pw.plugs[free[0]].relay = pw.plugs[locked[0]].relay
    assert W.tap(pw, free[0], False) == W.HINT
    assert W.tap(pw, free[0], True) == W.CONFIRM and pw.ok == W.TURN_OFF
    assert pw.title == f'Turn off the {W.PLUG_NOUNS[free[0]]}?'


def test_text():
    assert [X.round_half(x) for x in (-1.5, -0.5, 0.49, 0.5, 2.5)] == [-1, 0, 0, 1, 3]
    assert X.clock(0) == '00:00' and X.clock(23 * 60 + 59) == '23:59' and X.clock(-1) == '23:59'
    assert X.clock(25 * 60 + 5) == '01:05'
    assert X.date(3, 12) == '3 Dec' and X.date(1, 0) == '1 Jan' and X.date(1, 13) == '1 Dec'
    assert X.no_update(185) == 'No update for 3 min'
    assert X.date_line(2, 3, 12) == 'Wednesday, 3 December' and X.date_line(6, 21, 6) == 'Sunday, 21 June'
    assert X.tenths(0.25) == '0.3' and X.tenths(12.34) == '12.3' and X.tenths(-1.04) == '-1.0' and X.tenths(-0.04) == '0.0'
    assert X.percent(45.4) == '45%' and X.humidity(45.5, True) == '46%' and X.humidity(0.0, False) == '--'
    # Both panels write a reading alike: halves up (Java's String.format and printf would not agree), never "-0".
    assert X.degrees(21.25, True, True) == '21.3°' and X.degrees(-0.4, True, False) == '0°'
    assert X.degrees(-0.5, True, False) == '0°' and X.degrees(-0.6, True, False) == '-1°' and X.degrees(2.5, True, False) == '3°'
    assert X.degrees(0.0, False, True) == '--°' and X.degrees(-0.04, True, True) == '0.0°'
    assert X.hundredths(1.125) == '1.13' and X.hundredths(-0.004) == '0.00' and X.hundredths(12.0) == '12.00'
    assert X.brightness(255.0, True) == '100%' and X.brightness(127.5, True) == '50%' and X.brightness(0.0, False) == '--'
    assert X.level(45) == '45 %'
    assert X.fan('on', 45.0, True, True) == 'On · 45%' and X.fan('off', 45.0, True, True) == 'Off'
    assert X.fan('on', 0.0, False, True) == 'On' and X.fan('', 0.0, False, False) == 'Offline'
    assert X.lower('Approaching KING\'S Cross') == "approaching king's cross" and X.lower('ÉCOLE') == 'École'
    assert X.readable('not_home') == 'Not home' and X.readable('partly-cloudy') == 'Partly cloudy'
    assert X.state_text('on', False) == 'On' and X.state_text('unavailable', True) == 'Unavailable'
    assert X.state_text('', False) == 'Offline'


# ------------------------------------------------------------------ the weather and the forecast

def test_the_weather_in_words():
    assert O.condition('clear-night', True) == 'Clear' and O.condition('pouring', True) == 'Heavy rain'
    assert O.condition('snowy-rainy', True) == 'Sleet' and O.condition('lightning', True) == 'Thunder'
    assert O.condition('partlycloudy', True) == 'Partly cloudy' and O.condition('windy-variant', True) == 'Windy'
    assert O.condition('unavailable', True) == 'Weather unavailable' and O.condition('sunny', False) == 'Weather offline'
    assert O.condition('dust_storm', True) == 'Dust storm'
    d = O.Dial()
    O.dial(d, 12.4, True, '', 225.0, True, 0.0, False)
    assert (d.speed, d.unit, d.below) == ('12', 'km/h', 'From SW')
    O.dial(d, 5.0, True, 'mph', 350.0, True, 0.0, False)
    assert (d.unit, d.below) == ('mph', 'From N')
    O.dial(d, 0.0, False, 'mph', 0.0, False, 0.0, False)
    assert (d.speed, d.below, d.shown) == ('--', '', False)


def icon(state, night=False):
    return O.ICON_NAMES[O.icon(state, night)]


def test_the_forecast_icons():
    assert set(O.ICON_NAMES) == set(O.panes.WX_ICONS) and O.ICON_NAMES[0] == 'cloud'
    assert icon('windy') == 'cloud' and icon('hail') == 'snow' and icon('exceptional') == 'cloud'
    assert icon('sunny') == 'sun' and icon('sunny', True) == 'moon' and icon('partlycloudy', True) == 'mooncloud'
    assert icon('clear-night') == 'moon' and icon('nonsense') == 'cloud' and icon('lightning-rainy') == 'storm'


def hours(f, start, rain, percent=True):
    f.percent = percent
    f.hour_count = len(rain)
    for i, r in enumerate(rain):
        h = f.hours[i]
        h.minute, h.condition, h.temp, h.temp_known, h.rain, h.rain_known = start + 60 * i, 'sunny', 10.4 + i, True, r, True


def test_the_next_rain_and_the_hours():
    f = O.Forecast()
    f.now, f.sunrise, f.sunset = 9 * 60 + 20, 7 * 60, 18 * 60
    hours(f, 8 * 60, [90, 10, 20, 40, 60])  # 08:00 is over
    O.update(f)
    assert [f.hour[i].time for i in range(4)] == ['Now', '10', '11', '12']
    assert f.hour[0].rain == '10%' and f.hour[0].bar == 10 and f.hour[0].temp == '11°'
    assert f.rain_chip == '40% · 11:00' and f.rain_note == 'Rain at 11:00'
    assert f.hour[4].time == '--' and f.hour[4].temp == '--' and f.hour[4].rain == ''
    assert f.rain_caption == 'Rain chance' and f.updated == 'Updated 09:20'
    hours(f, 9 * 60, [0.25, 0.04, 0.3], percent=False)
    O.update(f)
    assert f.rain_chip == '0.3 mm · now' and f.rain_note == 'Rain now' and f.rain_caption == 'Rain, mm'
    assert f.hour[0].bar == 6 and f.hour[1].rain == '0.0' and f.hour[2].rain == '0.3'
    hours(f, 9 * 60, [0.1, 0.1])
    O.update(f)
    assert f.rain_chip == 'Dry' and f.rain_note == 'Dry'
    hours(f, 17 * 60, [0, 0])
    O.update(f)
    assert O.ICON_NAMES[f.hour[1].icon] == 'moon'  # 18:00, from sunset
    f.sunrise = f.sunset = -1  # the sun unknown: night by the clock, 19:00 to 07:00
    hours(f, 18 * 60, [0, 0])
    O.update(f)
    assert [O.ICON_NAMES[f.hour[i].icon] for i in range(2)] == ['sun', 'moon']


def test_the_week():
    f = O.Forecast()
    f.now = 600
    f.day_count = 3
    for i, (offset, low, high) in enumerate([(-1, 0.0, 5.0), (0, 4.0, 12.0), (1, 8.0, 8.2)]):
        d = f.days[i]
        d.offset, d.weekday, d.condition, d.low, d.high, d.known = offset, 2 + i, 'rainy', low, high, True
    f.current, f.current_known = 10.0, True
    O.update(f)
    assert [f.day[i].day for i in range(3)] == ['Today', 'Fri', '--']  # yesterday is dropped
    assert f.summary == 'High 12° · Low 4°' and f.home_line == 'High 12° · Low 4°'  # no hours: no rain note
    assert (f.day[0].x, f.day[0].width) == (0, O.TRACK)
    assert f.day[1].width == O.MIN_RANGE and f.day[1].x + f.day[1].width <= O.TRACK
    assert f.marker_shown and f.marker == 227  # 6/8 of 302, halves up
    empty = O.Forecast()
    O.update(empty)
    assert empty.summary == 'Forecast unavailable' and empty.rain_chip == '--' and empty.home_line == 'Forecast unavailable'


# ------------------------------------------------------------------ air quality

def grade(measure, value, known=True):
    a = C.Air()
    a.measure, a.value, a.known = measure, value, known
    C.grade(a)
    return a.reading, a.word


def test_air_quality_grades():
    assert grade(C.PM, 9.0) == ('9.0 µg/m³', 'Clean') and grade(C.PM, 9.1)[1] == 'Moderate'
    assert grade(C.PM, 35.5)[1] == 'Poor' and grade(C.PM, 0.0, False) == ('--', '--')
    assert grade(C.CO2, 799.6) == ('800 ppm', 'Good') and grade(C.CO2, 800.0)[1] == 'Fair'
    assert grade(C.CO2, 1200.0)[1] == 'Stuffy' and grade(C.CO2, 1500.0)[1] == 'Poor'


def test_journeys_card_names_the_place_without_its_address():
    j = J.Journeys()
    for half, words in enumerate(('to ', 'home from ')):  # J.DIRS: to work, then home
        J.set_direction(j, 0, half)
        J.begin(j, 0, J.DIRS[half], 'Funding Circle', '1 Example Street, London', -1)
        J.card(j, 0)
        assert j.cards[0].subtitle == words + 'Funding Circle'


def test_a_rides_block_has_its_minutes_for_when_the_name_does_not_fit():
    """journeys_logic.bar: a wide block's text is the line's name and minutes, `brief` the minutes alone (the hosts
    measure which fits); a narrow block's are the same."""
    row, o = J.RowView(), J.Option()
    o.n = 2
    for i, (kind, mins, label) in enumerate(((J.RIDE, 20, 'hammersmith-city'), (J.RIDE, 40, 'central'))):
        o.segs[i].kind, o.segs[i].mins, o.segs[i].label = kind, mins, label
    J.bar(row, o, 2.0)
    narrow, wide = row.segs[0], row.segs[1]
    assert wide.w >= J.NAMED_W and wide.brief == '40' and wide.text.endswith(' 40') and wide.text != '40'
    assert J.NUMBER_W <= narrow.w < J.NAMED_W and narrow.text == narrow.brief == '20'


def test_temperature_arc_follows_the_thresholds():
    """house.yaml's defaults: cold 20, ok 25, hot 30 °C; the arc starts 5 °C below cold."""
    arc = lambda t, known=True: C.temperature_arc(t, known)
    assert (C.TEMP_COLD, C.TEMP_OK, C.TEMP_HOT, C.TEMP_LOW) == (20, 25, 30, 15)
    assert arc(25.0, False) == 0 and arc(15.0) == 0 and arc(12.0) == 0
    assert (arc(20.0), arc(25.0), arc(30.0), arc(33.0)) == (C.TEMP_COLD_AT, C.TEMP_OK_AT, C.TEMP_ARC, C.TEMP_ARC)
    assert arc(17.5) == 167 and arc(22.5) == 500 and arc(27.5) == 834
    values = [arc(15 + i / 10) for i in range(160)]
    assert values == sorted(values)  # never back on itself


# ------------------------------------------------------------------ the household's celebrations

def test_celebrations_are_read_and_bad_entries_skipped():
    c = F.Celebrations()
    F.parse_celebrations(c, 'birthday 2020-03-14 Rex;  anniversary 2015-09-05  Our Wedding ; party 2020-01-01 X; '
                            'birthday 2020-13-01 Y; birthday 2020-01-01')
    assert c.count == 2 and c.skipped == 3 and c.bad == 'party 2020-01-01 X'
    assert [c.name[i] for i in range(2)] == ['Rex', 'Our Wedding'] and [c.key[i] for i in range(2)] == ['rex', 'our_wedding']
    F.today(c, True, 2026, 3, 14)
    assert c.fest == F.BIRTHDAY and F.birthday_sign(c, True, 2026) == 'Rex 6'
    F.today(c, True, 2020, 3, 14)
    assert F.birthday_sign(c, True, 2020) == 'Rex'  # born today: no age
    F.today(c, True, 2026, 10, 31)
    assert c.fest == F.HALLOWEEN and c.celebration == -1
    F.override(c, 'our_wedding')
    F.today(c, True, 2026, 1, 2)
    assert c.fest == F.ANNIVERSARY and c.celebration == 1
    F.override(c, 'birthday')  # names nobody
    F.today(c, True, 2026, 1, 2)
    assert c.fest == F.BIRTHDAY and F.birthday_sign(c, True, 2026) == 'Birthday'
    F.override(c, '')
    F.today(c, True, 2026, 12, 31)
    assert c.fest == F.NYE


def test_the_festive_layers_follow_their_names():
    assert [F.L_FIREWORKS, F.L_PETALS] == [1, 1 << (F.LAYERS - 1)] and F.LAYER_NAMES[:F.SKY_LAYERS] == ['fireworks', 'lanterns', 'bats']
    assert [F.bulb_opa(i, True) for i in range(4)] == [255, F.BULB_DIM, 255, F.BULB_DIM]


# ------------------------------------------------------------------ Yoshi's drawing and debug

def test_yoshis_toys_hats_and_debug_outings():
    y = Y.Yoshi()
    assert Y.toy(y) == -1
    y.toy = Y.TOY_FIRST + 1
    assert Y.TOY_NAMES[Y.toy(y)] == 'kong'
    awake = list(Y.golden.POSES).index('awake')
    assert Y.HAT_NAMES[Y.hat(F.HALLOWEEN, awake)] == 'witch' and Y.hat(F.EASTER, awake) == -1 and Y.hat(F.NYE, -1) == -1
    assert Y.hat_y(y, awake) == y.y + Y.POSE_HAT_Y[awake] + Y.HAT_LIFT
    assert Y.hat_deg(awake) == Y.POSE_HAT_DEG[awake] and Y.hat_deg(-1) == 0 and Y.hat_deg(Y.POSE_COUNT) == 0
    Y.debug_outing(y, 'spot')
    assert y.pending == -2
    Y.debug_outing(y, 'play')
    assert Y.ACTIVITY_NAMES[y.pending].startswith('play_')
    y.pending = -1
    Y.debug_outing(y, 'nothing')
    assert y.pending == -1
    Y.elapse(y, 10 * 3600000)
    assert y.pose_ms == Y.ELAPSE_MAX_MS


def test_yoshi_wears_the_weathers_coat():
    poses = list(Y.golden.POSES)
    y = Y.Yoshi()
    Y.set_pose(y, poses.index('lying'))
    Y.set_sky(y, False, True, False, False, False)  # rain: the pose playing changes at once
    assert poses[y.pose] == 'lying_rain'
    Y.set_sky(y, False, False, True, False, False)
    assert poses[y.pose] == 'lying_snow'
    Y.set_sky(y, False, False, False, True, False)  # a storm is rain too
    assert poses[y.pose] == 'lying_rain'
    y.facing = 1
    Y.set_pose(y, poses.index('asleep'))
    assert poses[y.pose] == 'asleep_rain_back'
    Y.set_pose(y, poses.index('happy'))  # no coat for this one
    assert poses[y.pose] == 'happy'
    Y.set_sky(y, False, False, False, False, True)  # fog is dry
    Y.set_pose(y, poses.index('awake'))
    assert poses[y.pose] == 'awake' and y.coat == Y.COAT_NONE


def test_yoshis_coats_follow_yoshi_yaml():
    """The first coat whose weather holds; a coat without outings holds off activities and ends one under way."""
    coats = Y.behaviour.coats()
    assert list(Y.COAT_NAMES) == list(coats)
    for c, (weather, outings) in enumerate(coats.values()):
        assert Y.COAT_OUTINGS[c] == outings
        for w in weather:
            y = Y.Yoshi()
            Y.set_sky(y, False, w == 'rain', w == 'snow', w == 'storm', w == 'fog')
            assert y.coat == next(i for i, (ws, _) in enumerate(coats.values()) if w in ws)
    y = Y.Yoshi()
    Y.set_sky(y, False, True, True, False, False)  # rain and snow: the first listed of the two
    assert Y.COAT_NAMES[y.coat] == next(n for n, (ws, _) in coats.items() if 'rain' in ws or 'snow' in ws)


def test_no_outings_in_a_coat_without_them():
    y = Y.Yoshi()
    Y.set_view(y, False, 640)
    Y.set_sky(y, False, False, False, False, False)
    Y.set_animating(y, True)
    Y.sense(y, True, False, False, False, True)
    Y.refresh(y)
    Y.start_activity(y, Y.ACTIVITY_NAMES.index('zoomies'))
    for _ in range(10):
        Y.elapse(y, 160)
        Y.step(y)
    assert y.activity >= 0
    Y.set_sky(y, False, True, False, False, False)  # rain: the raincoat, which has no outings
    assert not Y.COAT_OUTINGS[y.coat] and y.activity < 0 and not y.arrived
    assert not any(Y.allowed(y, a) for a in range(Y.ACTIVITIES))
    assert Y.pick_activity(y) == -1
    Y.set_sky(y, False, False, False, False, False)  # dry again: the shake, then activities as before
    assert y.coat == Y.COAT_NONE and any(Y.allowed(y, a) for a in range(Y.ACTIVITIES))


def test_the_tube_lowers_where_and_sizes_its_marks():
    t = T.Tube()
    T.setup(t)
    if T.CARDS == 0:
        pytest.skip('no Tube cards')
    T.add(t, T.STOP_KEYS[0], T.LINE_KEYS[0], 'W', 'Somewhere', 'Approaching LEYTON', '', 60)
    T.add(t, T.STOP_KEYS[0], T.LINE_KEYS[0], 'W', 'Somewhere', 'approaching leyton', '', 60)
    a, b = t.trains[0], t.trains[1]  # located once, as it comes, whatever the case of TfL's words
    assert (a.on_map, a.along, a.forward) == (b.on_map, b.along, b.forward)
    T.update(t, 0)
    assert t.dot_h[0] == T.DOT_ACTIVE and all(t.dot_h[i] == T.DOT for i in range(1, T.CARDS))
    v = t.views[0]
    assert (v.bar_w, v.bar_radius) == ((T.TWIN_BAR_W, 0) if v.twin else (T.BAR_W, T.BAR_RADIUS))


@pytest.mark.parametrize('state, active', [('playing', True), ('paused', True), ('idle', False), ('off', False),
                                           ('unavailable', False), ('', False)])
def test_play_pause_acts_only_while_playing_or_paused(state, active):
    assert X.media_active(state) is active


def test_the_preset_nearest_a_reading():
    from logic import controls_logic as L, text_logic as X
    assert L.level(0.0, False) == L.NONE  # a light that is off has no brightness
    assert [L.level(b, True) for b in (0.0, 96.0, 160.0, 255.0)] == [0, 1, 2, 3]  # 25, 50, 75, 100 %
    assert [L.tone(k, True) for k in (2000.0, 2800.0, 3600.0, 6500.0)] == [0, 1, 2, 2]
    assert L.speed('on', 60.0, True) == 1 and L.speed('on', 50.0, True) == 0 and L.speed('off', 50.0, True) == L.NONE and L.speed('on', 0, False) == L.NONE
    assert L.fan_off('off') and not L.fan_off('unavailable')
    assert L.fan_spins('on') and not L.fan_spins('off') and not L.fan_spins('unavailable')
    assert X.kelvin(3099.5, True) == '3100 K' and X.kelvin(0.0, False) == '--'


def test_the_winds_compass_and_the_suns_arc():
    from logic import forecast_logic as O
    d = O.Dial()
    O.dial(d, 19.4, True, 'km/h', 315.0, True, 0.0, False)
    assert (d.speed, d.unit, d.below, d.shown, d.rotation) == ('19', 'km/h', 'From NW', True, 3150)
    O.dial(d, 19.4, True, '', -45.0, True, 31.0, True)
    assert d.below == 'Gusts 31 km/h' and d.rotation == 3150  # a bearing below zero turns the same way
    s = O.Sun()
    O.sun(s, 481, 950, 600, 188, 34)  # 08:01 to 15:50, at 10:00
    assert (s.title, s.time, s.other) == ('Sunset', '15:50', 'Sunrise 08:01')
    assert s.dot_y < s.horizon  # above the horizon by day
    O.sun(s, 481, 950, 1290, 188, 34)
    assert s.title == 'Sunrise' and s.dot_y > s.horizon
    O.sun(s, -1, 950, 600, 188, 34)
    assert not s.shown and s.time == '--'


def test_the_last_24_hours_of_energy():
    hs = W.History()
    for i in range(W.HOURS):
        hs.kwh[i], hs.known[i] = 0.1 * i, i != 5
    hs.first = 14
    W.history(hs)
    assert hs.bar[23] == 100 and hs.bar[0] == 0 and hs.bar[5] == 0 and hs.bar[10] == 43
    assert hs.tick == ['14', '20', '02', '08'] and hs.title == 'Last 24 hours'
    assert hs.total == '27.1 kWh'  # every hour but the unknown one
    W.history(W.History())
    empty = W.History()
    W.history(empty)
    assert (empty.total, empty.title) == ('--', 'No energy history')


def test_a_rooms_air_over_the_last_24_hours():
    from logic import comfort_logic as C
    h = C.History()
    h.measure, h.first = C.PM, 7
    for i in range(C.HOURS):
        h.value[i], h.known[i] = (2.0 if i < 20 else 18.0), i != 3
    C.history(h)
    assert h.bar[0] == 11 and h.bar[20] == 100 and h.bar[3] == 0  # scaled to the peak, 18
    assert h.peak == 'Peak 18.0 µg/m³' and h.tick == ['07', '13', '19', '01']
    clean = C.History()
    clean.measure = C.CO2
    for i in range(C.HOURS):
        clean.value[i], clean.known[i] = 500.0, True
    C.history(clean)
    assert clean.bar[0] == 50 and clean.peak == 'Peak 500 ppm'  # a good day stays half the fair limit
    empty = C.History()
    C.history(empty)
    assert empty.peak == 'No history yet' and empty.bar == [0] * 24
