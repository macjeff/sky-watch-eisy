"""The nodes and the once-a-minute update."""
import calendar
import datetime
import json
import logging
import os
import threading
import time

import udi_interface

import astro
import skydata
import skyevents

LOGGER = logging.getLogger('udi_interface')
LOCK = threading.RLock()
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'profile.json')) as _f:
    PROFILE = json.load(_f)
EDITORS = {e['id']: e for e in PROFILE['editors']}


def _fill_names():
    times = {str(m): '%d\u2236%02d %s' % ((m // 60) % 12 or 12, m % 60, 'PM' if m >= 720 else 'AM') for m in range(1440)}
    times['1440'] = 'None'
    EDITORS['ns_clock']['ranges'][0]['names'] = times
    dates, d = {}, datetime.date(2028, 1, 1)
    for n in range(366):
        x = d + datetime.timedelta(days=n)
        dates[str(n)] = '%s %d' % (calendar.month_abbr[x.month], x.day)
    dates['366'] = 'None'
    EDITORS['ns_date']['ranges'][0]['names'] = dates
    words = skydata.load('words.json').get('words') or ['None']
    _word_names(words)


def _word_names(words):
    r = EDITORS['ns_word']['ranges'][0]
    r['names'] = {str(i): w for i, w in enumerate(words)}
    r['subset'] = '0-%d' % (len(words) - 1)


def _drivers(nodedef):
    out = []
    for nd in PROFILE['nodedefs']:
        if nd['id'] == nodedef:
            for p in nd['properties']:
                uom = int(EDITORS[p['editor']]['ranges'][0]['uom'])
                start = {'ns_clock': 1440, 'ns_date': 366, 'ns_dir': 16}.get(p['editor'], 0)
                out.append({'driver': p['id'], 'value': start, 'uom': uom, 'name': p['name']})
    return out


class Tonight(udi_interface.Node):
    id = 'tonight'
    drivers = _drivers('tonight')
    commands = {}


class Moon(udi_interface.Node):
    id = 'moon'
    drivers = _drivers('moon')
    commands = {}


class Planet(udi_interface.Node):
    id = 'planet'
    drivers = _drivers('planet')
    commands = {}


class Stars(udi_interface.Node):
    id = 'stars'
    drivers = _drivers('stars')
    commands = {}


class Consts(udi_interface.Node):
    id = 'consts'
    drivers = _drivers('consts')
    commands = {}


class Sat(udi_interface.Node):
    id = 'sat'
    drivers = _drivers('sat')
    commands = {}


class Meteor(udi_interface.Node):
    id = 'meteor'
    drivers = _drivers('meteor')
    commands = {}


class Launch(udi_interface.Node):
    id = 'launch'
    drivers = _drivers('launch')
    commands = {}


class Events(udi_interface.Node):
    id = 'events'
    drivers = _drivers('events')
    commands = {}


class Sun(udi_interface.Node):
    id = 'sun'
    drivers = _drivers('sun')
    commands = {}


class AurNow(udi_interface.Node):
    id = 'aurnow'
    drivers = _drivers('aurnow')
    commands = {}


class AurNight(udi_interface.Node):
    id = 'aurnight'
    drivers = _drivers('aurnight')
    commands = {}


class AurSpace(udi_interface.Node):
    id = 'aurspace'
    drivers = _drivers('aurspace')
    commands = {}


PLANETS = ('Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn')
NODES = ([(Tonight, 'tonight', 'Tonight'), (Moon, 'moon', 'Moon')] + [(Planet, n.lower(), n) for n in PLANETS]
         + [(Stars, 'stars', 'Bright Stars'), (Consts, 'consts', 'Constellations'), (Sat, 'iss', 'ISS Passes'),
            (Sat, 'tiangong', 'Tiangong Passes'), (Meteor, 'meteors', 'Meteor Shower'),
            (Launch, 'launchnear', 'Launch Near You'), (Launch, 'launchany', 'Next Launch'),
            (Events, 'events', 'Sky Events'), (Sun, 'sun', 'Sun'),
            (AurNow, 'aurora', 'Aurora Now'), (AurNight, 'aurora0', 'Aurora Tonight'),
            (AurNight, 'aurora1', 'Aurora Tomorrow Night'), (AurNight, 'aurora2', 'Aurora In 2 Nights'),
            (AurSpace, 'aurspace', 'Space Weather')])


def send_profile(ctl):
    ctl.poly.updateJsonProfile(PROFILE, {'waitResponse': False})
    time.sleep(6)


def setup(ctl):
    _fill_names()
    send_profile(ctl)
    ctl._nodes, ctl._cycles, ctl._cache, ctl._shown = {}, 0, {}, None
    for cls, address, name in NODES:
        ctl._nodes[address] = cls(ctl.poly, ctl.address, address, name)
        ctl.poly.addNode(ctl._nodes[address])
    time.sleep(3)
    ctl._ready = True


def tm(t):
    if t is None:
        return 1440
    x = time.localtime(t + 30)
    return x.tm_hour * 60 + x.tm_min


def dt(value):
    if value is None:
        return 366
    if not isinstance(value, datetime.date):
        value = datetime.date.fromtimestamp(value)
    return datetime.date(2028, value.month, value.day).timetuple().tm_yday - 1


def days_to(t, now):
    return max(0, (datetime.date.fromtimestamp(t) - datetime.date.fromtimestamp(now)).days)


def day_word(t, now):
    if t is None:
        return 0
    n = days_to(t, now)
    if n <= 1:
        return 1 + n
    return 3 + (datetime.date.fromtimestamp(t).weekday() + 1) % 7 if n <= 6 else 10


def point(az):
    return 16 if az is None else int((az + 11.25) // 22.5) % 16


def deg(az):
    return 0 if az is None else int(round(az)) % 360


def chance(cloud):
    if cloud is None:
        return 0
    return 1 if cloud <= 30 else (2 if cloud <= 70 else 3)


def put(ctl, address, values):
    node = ctl._nodes[address]
    force = ctl._cycles < 3
    for driver, value in values.items():
        node.setDriver(driver, value, force=force)


def word(ctl, text):
    """The list number for a launch name or pad; the list only grows so numbers keep their words."""
    text = str(text or 'None').translate(str.maketrans({'!': '.', '#': '', '=': '-', ':': ' -'}))[:80]
    words = skydata.load('words.json').get('words') or ['None']
    if text not in words:
        if len(words) >= 400:
            words = ['None']
        words.append(text)
        skydata.save('words.json', {'words': words})
        _word_names(words)
        send_profile(ctl)
    return words.index(text)


def night(now, here):
    """(start of tonight's darkness, end, time to look)."""
    sun = lambda t: astro.where('Sun', t, here)[0]
    if sun(now) < -6:
        dusk = now
    else:
        dusk = astro.next_cross(sun, now, -6, False) or now
    dawn = astro.next_cross(sun, dusk + 60, -6, True) or dusk + 36000
    view = max(now, min(dusk + 2700, dawn - 1800)) if dusk > now else now
    return dusk, dawn, view


def do_sun(ctl, now, here):
    sun = lambda t: astro.where('Sun', t, here)[0]
    alt = sun(now)
    info = {'sunset': astro.next_cross(sun, now, -0.833, False), 'civil': astro.next_cross(sun, now, -6, False),
            'dark': astro.next_cross(sun, now, -18, False), 'darkend': astro.next_cross(sun, now, -18, True),
            'sunrise': astro.next_cross(sun, now, -0.833, True)}
    put(ctl, 'sun', {'ST': 0 if alt > -0.833 else (1 if alt > -18 else 2), 'GV1': tm(info['sunset']),
                     'GV2': tm(info['civil']), 'GV3': tm(info['dark']), 'GV4': tm(info['darkend']), 'GV5': tm(info['sunrise'])})
    return info


def do_moon(ctl, now, here):
    alt, az = astro.where('Moon', now, here)
    height = lambda t: astro.where('Moon', t, here)[0]
    cache = ctl._cache
    if cache.get('full', 0) < now:
        cache['full'] = astro.next_phase(now, 180)
    if cache.get('new', 0) < now:
        cache['new'] = astro.next_phase(now, 0)
    put(ctl, 'moon', {'ST': astro.phase(now), 'GV1': int(round(astro.lit(now) * 100)), 'GV2': 1 if alt > 0 else 0,
                      'GV3': point(az), 'GV4': deg(az), 'GV5': int(round(alt)),
                      'GV6': tm(astro.next_cross(height, now, -0.6, True)), 'GV7': tm(astro.next_cross(height, now, -0.6, False)),
                      'GV8': dt(cache['full']), 'GV9': days_to(cache['full'], now), 'GV10': dt(cache['new']),
                      'GV11': days_to(cache['new'], now),
                      'GV12': 1 if astro.ecliptic('Moon', cache['full'])[2] * astro.EARTH_KM < 363000 else 0,
                      'GV13': int(astro.ecliptic('Moon', now)[2] * astro.EARTH_KM / 1.609344)})


def do_planets(ctl, now, here, dusk, dawn, sky):
    up = {}
    sun = lambda t: astro.where('Sun', t, here)[0]
    for name in PLANETS:
        height = lambda t: astro.where(name, t, here)[0]
        limit = -3 if name in ('Mercury', 'Venus') else -6
        best = None
        t = now
        while t <= dawn + 1800:
            if sun(t) < limit:
                alt, az = astro.where(name, t, here)
                if alt >= 6 and (best is None or alt > best[1]):
                    best = (t, alt, az)
            t += 600
        alt, az = astro.where(name, now, here)
        if best is None:
            state, spot, when = 0, (alt, az), None
        elif alt >= 6 and sun(now) < limit:
            state, spot, when = 2, (alt, az), best[0]
        else:
            state, spot, when = 1, (best[1], best[2]), best[0]
        cloud = skydata.cloud_at(sky, when if when else max(now, dusk))
        see = 4 if state == 0 else chance(cloud if state != 2 else skydata.cloud_at(sky, now))
        put(ctl, name.lower(), {'ST': state, 'GV1': point(spot[1]), 'GV2': deg(spot[1]), 'GV3': int(round(spot[0])),
                                'GV4': tm(when), 'GV5': tm(astro.next_cross(height, now, -0.5, True)),
                                'GV6': tm(astro.next_cross(height, now, -0.5, False)), 'GV7': see,
                                'GV8': cloud if cloud is not None else 0})
        if state:
            up[name] = (when, spot, see, cloud)
    return up


def do_stars(ctl, view, here):
    for address, table in (('stars', skyevents.STARS), ('consts', skyevents.PATTERNS)):
        found = skyevents.best_of(table, view, here)
        values = {'GV12': tm(view)}
        for i in range(3):
            number, alt, az = found[i] if i < len(found) else (0, 0, None)
            keys = ['ST' if i == 0 else 'GV%d' % (i * 4)] + ['GV%d' % (i * 4 + k) for k in (1, 2, 3)]
            values.update(zip(keys, (number, point(az), deg(az), int(round(alt)))))
        put(ctl, address, values)


def do_passes(ctl, now, here, sky):
    cache = ctl._cache
    data = skydata.orbits()
    stamp = (here, tuple(sorted(data.values())))
    if cache.get('pass_stamp') != stamp or now - cache.get('pass_at', 0) > 3 * 3600:
        cache['passes'] = {n: skydata.passes(text, here, now) for n, text in data.items()}
        cache['pass_stamp'], cache['pass_at'] = stamp, now
    out = {}
    for name in ('iss', 'tiangong'):
        coming = [p for p in cache.get('passes', {}).get(name, []) if p['z'][0] > now]
        values = {'ST': 0, 'GV1': 0, 'GV2': 1440, 'GV3': 16, 'GV4': 0, 'GV5': 1440, 'GV6': 16, 'GV7': 0, 'GV8': 0,
                  'GV9': 1440, 'GV10': 16, 'GV11': 0, 'GV12': 0, 'GV13': 4 if name in data else 0, 'GV14': 0,
                  'GV15': 0, 'GV16': 1440}
        if coming:
            p = coming[0]
            a, m, z = p['a'], p['m'], p['z']
            cloud = skydata.cloud_at(sky, m[0])
            see = chance(cloud) if p['see'] == 1 else p['see']
            state = 4 if a[0] <= now else (3 if a[0] - now <= 900 else (2 if days_to(a[0], now) == 0 else 1))
            values.update({'ST': state, 'GV1': day_word(a[0], now), 'GV2': tm(a[0]), 'GV3': point(a[2]), 'GV4': deg(a[2]),
                           'GV5': tm(m[0]), 'GV6': point(m[2]), 'GV7': deg(m[2]), 'GV8': int(round(m[1])), 'GV9': tm(z[0]),
                           'GV10': point(z[2]), 'GV11': deg(z[2]), 'GV12': max(1, int(round((z[0] - a[0]) / 60))),
                           'GV13': see, 'GV14': cloud if cloud is not None else 0})
        shown = next((p for p in coming if p['see'] == 1), None)
        if shown:
            a, m, z = shown['a'], shown['m'], shown['z']
            cloud = skydata.cloud_at(sky, m[0])
            values.update({'GV15': day_word(a[0], now), 'GV16': tm(a[0])})
            out[name] = {'t': a[0], 'a': a, 'm': m, 'z': z, 'cloud': cloud, 'chance': chance(cloud)}
        put(ctl, name, values)
    return out


def do_meteors(ctl, now, here, sky):
    today = datetime.date.fromtimestamp(now - 8 * 3600)
    row, peak = skyevents.next_shower(today)
    start = time.mktime(datetime.datetime.combine(peak, datetime.time(18)).timetuple())
    best = None
    for k in range(0, 25):
        t = start + k * 1800
        if t < now or astro.where('Sun', t, here)[0] > -12:
            continue
        alt, az = astro.altaz(row[4], row[5], t, here[0], here[1])
        glare = astro.lit(t) if astro.where('Moon', t, here)[0] > 0 else 0
        score = astro.S(max(0, alt)) * (1 - 0.7 * glare)
        if best is None or score > best[0]:
            best = (score, t, alt, az, glare)
    values = {'ST': row[0], 'GV1': dt(peak), 'GV2': max(0, (peak - today).days), 'GV8': row[6]}
    info = {'number': row[0], 'peak': peak, 't': None, 'chance': 0, 'cloud': None, 'moon': 0, 'az': None}
    if best:
        _, t, alt, az, glare = best
        cloud = skydata.cloud_at(sky, t)
        moon = 0 if glare < 0.25 else (1 if glare < 0.6 else 2)
        see = chance(cloud)
        if moon == 2 and see in (1, 2):
            see += 1
        values.update({'GV3': tm(t), 'GV4': point(az), 'GV5': deg(az), 'GV6': int(round(alt)), 'GV7': moon, 'GV9': see,
                       'GV10': cloud if cloud is not None else 0})
        info.update(t=t, chance=see, cloud=cloud, moon=moon, az=az)
    put(ctl, 'meteors', values)
    return info


def do_launch(ctl, address, item, now, here, sky):
    if not item:
        put(ctl, address, {'ST': 0, 'GV1': 0, 'GV2': 0, 'GV3': 366, 'GV4': 1440, 'GV5': 0, 'GV6': 0, 'GV7': 16,
                           'GV8': 16, 'GV9': 0, 'GV10': 0, 'GV11': 0, 'GV12': 0})
        return None
    going, fly, heading, seen, far = skydata.flight(item, here)
    state = {'Go': 1, 'TBC': 2, 'TBD': 3, 'Hold': 4}.get(item['status'], 2)
    if item['delayed'] and state != 4:
        state = 5
    cloud = skydata.cloud_at(sky, item['net'])
    dated = item['precision'] in ('SEC', 'MIN', 'HR', 'DAY')
    put(ctl, address, {'ST': state, 'GV1': word(ctl, item['name']), 'GV2': word(ctl, item['pad']),
                       'GV3': dt(item['net']) if dated else 366, 'GV4': tm(item['net']) if item['exact'] else 1440,
                       'GV5': days_to(item['net'], now), 'GV6': going, 'GV7': point(fly), 'GV8': point(heading),
                       'GV9': deg(heading), 'GV10': int(far), 'GV11': seen, 'GV12': cloud if cloud is not None else 0})
    return dict(item, seen=seen, state=state, heading=heading, far=far, cloud=cloud)


def do_events(ctl, now, here):
    cache = ctl._cache
    if now - cache.get('events_at', 0) > 3600 or cache.get('events_here') != here:
        cache['eclipse'] = skyevents.next_eclipse(now, here)
        cache['pair'] = skyevents.pairing(now, here)
        cache['events_at'], cache['events_here'] = now, here
    ecl, pair = cache.get('eclipse'), cache.get('pair')
    values = {'ST': 0, 'GV1': 366, 'GV2': 0, 'GV3': 1440, 'GV4': 2, 'GV5': 0, 'GV6': 0, 'GV7': 366, 'GV8': 1440,
              'GV9': 16, 'GV10': 0, 'GV11': 0, 'GV12': 0}
    if ecl:
        values.update({'ST': ecl[0], 'GV1': dt(ecl[1]), 'GV2': days_to(ecl[1], now), 'GV3': tm(ecl[1]), 'GV4': int(ecl[2])})
    if pair:
        values.update({'GV5': skyevents.THING[pair['a']], 'GV6': skyevents.THING[pair['b']], 'GV7': dt(pair['t']),
                       'GV8': tm(pair['t']), 'GV9': point(pair['az']), 'GV10': deg(pair['az']),
                       'GV11': int(round(pair['alt'])), 'GV12': int(round(pair['gap']))})
    put(ctl, 'events', values)
    return ecl, pair


def do_aurora(ctl, now, here, sky):
    """Aurora and space weather nodes. Never lets a problem here stop the rest of the sky update."""
    try:
        import aurora_core
        a = aurora_core.snapshot(here, now, [(x[0], x[1], x[2]) for x in sky])
    except ValueError:
        return None       # southern hemisphere: the aurora nodes keep their last values
    except Exception as ex:
        LOGGER.warning('Aurora update failed: %s', ex)
        return None
    put(ctl, 'aurora', {'ST': a['out'], 'GV1': a['chance'] or 0, 'GV2': round(a['kp'], 2), 'GV3': a['storm'],
                        'GV4': a['needed'], 'GV5': a['worth'], 'GV6': a['best_night'], 'GV7': a['dark_hours'],
                        'GV8': a['moon'], 'GV9': 1440 if a['best_time'] is None else a['best_time'],
                        'GV10': a['speed'], 'GV11': a['bz'], 'GV12': a['surge'],
                        'GV13': a['minutes'] if a['surge'] in (1, 2) else 0})
    for n, found in enumerate(a['nights']):
        values = {'ST': found['out'], 'GV1': round(found['kp'], 2), 'GV2': found['storm']}
        if found['clouds'] is not None:
            values['GV3'] = found['clouds']
        put(ctl, 'aurora%d' % n, values)
    sp = a['space']
    put(ctl, 'aurspace', {'ST': sp['r'], 'GV1': sp['s'], 'GV2': sp['flare'], 'GV3': sp['flare_n'], 'GV4': sp['big'],
                          'GV5': sp['big_n'], 'GV6': sp['g_now'], 'GV7': sp['g1'], 'GV8': sp['g2']})
    return a


def update(ctl, params):
    now = time.time()
    here = skydata.location(params)
    sky = skydata.clouds(here)
    dusk, dawn, view = night(now, here)
    sun = do_sun(ctl, now, here)
    do_moon(ctl, now, here)
    planets = do_planets(ctl, now, here, dusk, dawn, sky)
    do_stars(ctl, view, here)
    passes = do_passes(ctl, now, here, sky)
    meteor = do_meteors(ctl, now, here, sky)
    us, anywhere = skydata.launches()
    ahead = lambda rows: [x for x in rows if x['net'] > now - 900]
    visible = [x for x in ahead(us) if skydata.miles(here, (x['lat'], x['lon'])) <= 1000]
    near = do_launch(ctl, 'launchnear', visible[0] if visible else None, now, here, sky)
    every = ahead(anywhere)
    do_launch(ctl, 'launchany', every[0] if every else None, now, here, sky)
    ecl, pair = do_events(ctl, now, here)
    aurora = do_aurora(ctl, now, here, sky)

    cloud = skydata.cloud_at(sky, view)
    tonight = lambda t: t is not None and now - 900 <= t <= dawn
    order = ('Venus', 'Jupiter', 'Mars', 'Saturn', 'Mercury')
    bright = next((n for n in order if n in planets), None)
    if near and near['seen'] in (1, 2) and tonight(near['net']):
        best = 10
    elif meteor['t'] and tonight(meteor['t']) and meteor['moon'] < 2:
        best = 9
    elif ecl and ecl[2] and tonight(ecl[1]):
        best = 11
    elif aurora and aurora['worth'] == 3 and aurora['best_at']:
        best = 14
    elif 'iss' in passes and tonight(passes['iss']['t']):
        best = 7
    elif 'tiangong' in passes and tonight(passes['tiangong']['t']):
        best = 8
    elif bright:
        best = skyevents.THING[bright]
    elif astro.where('Moon', view, here)[0] > 10:
        best = 1
    else:
        best = 13
    # Cloud and chance belong to the hour of the thing named as best, not just to early evening.
    when = {7: passes.get('iss', {}).get('t'), 8: passes.get('tiangong', {}).get('t'), 9: meteor['t'],
            10: near['net'] if near else None, 14: aurora['best_at'] if aurora else None}.get(best)
    if when:
        cloud = skydata.cloud_at(sky, when)
    coming = []
    for kind, name in ((7, 'iss'), (8, 'tiangong')):
        if name in passes:
            coming.append((passes[name]['t'], kind, passes[name]['a'][2]))
    if meteor['t']:
        coming.append((meteor['t'], 9, meteor['az']))
    if near and near['seen'] in (1, 2) and near['exact']:
        coming.append((near['net'], 10, near['heading']))
    if aurora and aurora['worth'] >= 2 and aurora['best_at']:
        coming.append((aurora['best_at'], 14, 0.0))
    if ecl and ecl[2]:
        coming.append((ecl[1], 11, None))
    if pair:
        coming.append((pair['t'], 12, pair['az']))
    coming = sorted([c for c in coming if c[0] > now], key=lambda c: c[0])
    first = coming[0] if coming else (None, 0, None)
    put(ctl, 'tonight', {'ST': best, 'GV1': chance(cloud), 'GV2': cloud if cloud is not None else 0, 'GV3': first[1],
                         'GV4': day_word(first[0], now), 'GV5': tm(first[0]), 'GV6': point(first[2]), 'GV7': deg(first[2]),
                         'GV8': tm(sun['sunset']), 'GV9': tm(sun['dark'])})
    return {'now': now, 'best': best, 'cloud': cloud, 'view': view, 'dawn': dawn, 'passes': passes, 'meteor': meteor,
            'near': near, 'aurora': aurora, 'planets': planets, 'phase': astro.phase(view), 'lit': int(round(astro.lit(view) * 100))}


def notice(ctl, text):
    if text == ctl._shown:
        return
    try:
        ctl.poly.Notices.clear()
        if text:
            ctl.poly.Notices['msg'] = text
        ctl._shown = text
    except Exception as ex:
        LOGGER.warning('Notice failed: %s', ex)


def cycle(ctl):
    if not getattr(ctl, '_ready', False) or not LOCK.acquire(blocking=False):
        return
    try:
        params = getattr(ctl, '_params', {}) or {}
        try:
            data = update(ctl, params)
        except ValueError as ex:
            ctl._fails += 1
            notice(ctl, 'Sky Watch: %s.' % ex)
            LOGGER.warning('Update: %s', ex)
        except Exception as ex:
            ctl._fails += 1
            LOGGER.warning('Update failed: %s', ex, exc_info=True)
            if ctl._fails >= 3:
                notice(ctl, 'Sky Watch could not update. Values may be old.')
        else:
            ctl._fails = 0
            ctl._cycles += 1
            ctl._last = data
            notice(ctl, '')
            with open(os.path.join(ctl.persist_dir, 'last_poll_ok'), 'w') as f:
                f.write(str(int(time.time())))
    finally:
        LOCK.release()
