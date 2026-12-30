"""UD Mobile and Alexa alerts for passes, meteor showers, launches and the daily report."""
import datetime
import logging
import re
import threading
import time

import ns_nodes
import phone_alerts
import say_alerts
import skydata

LOGGER = logging.getLogger('udi_interface')
LOCK = threading.Lock()
TITLE = 'Sky Watch'
DIRS = ('north', 'north northeast', 'northeast', 'east northeast', 'east', 'east southeast', 'southeast', 'south southeast',
        'south', 'south southwest', 'southwest', 'west southwest', 'west', 'west northwest', 'northwest', 'north northwest')
THINGS = ('nothing special', 'the Moon', 'Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn', 'a Space Station pass',
          'a Tiangong pass', 'a meteor shower', 'a rocket launch', 'an eclipse', 'a moon or planet pairing', 'bright stars',
          'the northern lights')
SHOWERS = ('', 'Quadrantid', 'Lyrid', 'Eta Aquariid', 'Delta Aquariid', 'Perseid', 'Orionid', 'Leonid', 'Geminid', 'Ursid')
CHANCE = ('unknown', 'good', 'fair', 'poor')
PHASES = ('new moon', 'waxing crescent', 'first quarter', 'waxing gibbous', 'full moon', 'waning gibbous', 'last quarter',
          'waning crescent')


def face(az):
    return '%s, %d degrees' % (DIRS[int((az + 11.25) // 22.5) % 16], round(az) % 360)


def clock(t):
    return time.strftime('%I:%M %p', time.localtime(t + 30)).lstrip('0')


def send(ctl, p, body, group=''):
    if phone_alerts.enabled(p):
        phone_alerts.send(ctl, TITLE, body, dict(p, alert_group=group or p.get('alert_group', '')))
    if say_alerts.enabled(p):
        wording = str(p.get('alexa_message', '')).strip()
        text, device, announce = say_alerts.parse(wording if '{what}' in wording else '{what}', say_alerts._device(p))
        say_alerts.drop(TITLE, text.replace('{what}', '%s. %s' % (TITLE, body)), device, announce)


def minutes(p, key, default):
    try:
        return max(0, int(float(str(p.get(key, default)).strip() or 0)))
    except ValueError:
        return default


def report(data):
    parts = ['Tonight look for %s.' % THINGS[data['best']]]
    if data['cloud'] is not None:
        parts.append('Clouds %d percent.' % data['cloud'])
    parts.append('Moon: %s, %d percent lit.' % (PHASES[data['phase']], data['lit']))
    if data['planets']:
        parts.append('Planets: %s.' % ', '.join(data['planets']))
    au = data.get('aurora')
    if au and au['worth'] >= 2:
        parts.append('Northern lights: %s%s.' % (('worth going out' if au['worth'] == 3 else 'maybe'),
                                                 ', best about %s' % clock(au['best_at']) if au['best_at'] else ''))
    p = data['passes'].get('iss')
    if p and p['t'] <= data['dawn']:
        parts.append('Space Station at %s, look %s.' % (clock(p['t']), face(p['a'][2])))
    n = data['near']
    if n and n['seen'] in (1, 2) and n['exact'] and n['net'] <= data['dawn']:
        parts.append('Launch at %s.' % clock(n['net']))
    return ' '.join(parts)


def report_due(p, now):
    m = re.fullmatch(r'\s*(\d{1,2})(?::(\d\d))?\s*([ap]\.?m\.?)?\s*', str(p.get('report_time', '')), re.I)
    if not m:
        return False
    hour, minute = int(m.group(1)), int(m.group(2) or 0)
    if m.group(3):
        hour = hour % 12 + (12 if m.group(3)[0].lower() == 'p' else 0)
    x = datetime.datetime.fromtimestamp(now)
    past = (x.hour * 60 + x.minute) - (hour * 60 + minute)
    return 0 <= past < 30


def check(ctl, params, data):
    p = phone_alerts.local(ctl, params)
    if not (phone_alerts.enabled(p) or say_alerts.enabled(p)):
        return
    now = data['now']
    sent = skydata.load('sent.json')
    skip = {x.strip().lower() for x in str(p.get('alert_skip', '')).split(',') if x.strip()}

    def once(key, body, group=''):
        if key in sent:
            return
        send(ctl, p, body, group)
        sent[key] = now

    lead = minutes(p, 'pass_alert_minutes', 10)
    daytime = str(p.get('alert_daytime_passes', 'no')).strip().lower() in ('yes', 'on', 'true', '1')
    coming = getattr(ctl, '_cache', {}).get('passes', {})
    for name, label in (('iss', 'The Space Station'), ('tiangong', 'The Chinese space station Tiangong')):
        if name in skip or not lead:
            continue
        for s in coming.get(name, []):
            t = s['a'][0]
            if not 0 < t - now <= lead * 60 or (s['see'] != 1 and not daytime):
                continue
            if s['see'] == 1:
                seen = data['passes'].get(name)
                chance = seen['chance'] if seen and seen['t'] == t else 0
                if chance == 3:
                    continue
                note = 'Chance %s.' % CHANCE[chance]
            elif s['see'] == 5:
                note = 'It is daylight, so you probably will not see it.'
            else:
                note = 'It will be in shadow, so you will not see it.'
            once('%s%d' % (name, t // 1800),
                 '%s appears at %s. Look %s. It climbs to %d degrees and is up for %d minutes. %s' %
                 (label, clock(t), face(s['a'][2]), round(s['m'][1]), max(1, round((s['z'][0] - t) / 60)), note))
    m = data['meteor']
    today = datetime.date.fromtimestamp(now)
    if 'meteor' not in skip and m['peak'] == today and m['t'] and 17 <= time.localtime(now).tm_hour:
        once('meteor%s' % today,
             'The %s meteor shower peaks tonight. Best about %s, face %s. Chance %s%s.' %
             (SHOWERS[m['number']], clock(m['t']), face(m['az']), CHANCE[m['chance']],
              ', but the moon is bright' if m['moon'] == 2 else ''))
    n = data['near']
    lead = minutes(p, 'launch_alert_minutes', 60)
    if 'launch' not in skip and lead and n and n['seen'] in (1, 2) and n['exact'] and n['state'] in (1, 5):
        if 0 < n['net'] - now <= lead * 60:
            once('launch%s%d' % (n['id'], n['net'] // 3600),
                 'A rocket launch is set for %s. Look low %s. This is an estimate and launches often slip.' %
                 (clock(n['net']), face(n['heading'])))
    au = data.get('aurora')
    ag = str(p.get('aurora_group', '')).strip()
    if au:
        if getattr(ctl, '_au_stale', False):
            ctl._au_stale = False
            if 'aurora data' not in skip:
                once('aurdata%d' % now, 'Aurora data is back. Space weather data is coming in again.', ag)
        ctl._au_ok = now
    elif getattr(ctl, '_au_ok', None) is None:
        ctl._au_ok = now
    elif now - ctl._au_ok >= 24 * 3600 and not getattr(ctl, '_au_stale', False) and 'aurora data' not in skip:
        ctl._au_stale = True
        once('aurstale%d' % (now // 86400), 'Aurora data stopped. No new space weather data for %d hours.' % ((now - ctl._au_ok) / 3600), ag)
    try:
        want = int(float(str(p.get('storm_level', '')).strip()))
    except ValueError:
        want = 0
    if au and 1 <= want <= 5 and 'solar storm' not in skip:
        top = max([n['storm'] for n in au['nights']], default=0)
        if top >= want:
            once('aurstorm%s:%d' % (datetime.date.fromtimestamp(now).isoformat(), top),
                 'A %s geomagnetic storm is forecast in the next three nights.' % ('', 'minor G1', 'moderate G2', 'strong G3', 'severe G4', 'extreme G5')[min(top, 5)], ag)
    local = datetime.datetime.fromtimestamp(now)
    dark = local.hour >= 16 or local.hour < 6
    night = (local.date() - datetime.timedelta(days=1 if local.hour < 6 else 0)).isoformat()
    if au and 'aurora' not in skip and dark:
        tonight = au['nights'][0]
        sky = '' if tonight['clouds'] is None else ' Clouds %d percent.' % tonight['clouds']
        if au['worth'] == 3:
            when = ' Best about %s, look north.' % clock(au['best_at']) if au['best_at'] else ' Look north.'
            once('aurora%s' % night, 'The northern lights are likely tonight, highest Kp %.1f.%s%s' % (tonight['kp'], sky, when), ag)
        if au['out'] == 2:
            once('aurnow%s' % night, 'The northern lights may be visible right now, Kp %.1f. Look north.%s' % (au['kp'], sky), ag)
    if au and 'surge' not in skip and au['surge'] == 2 and dark:
        top = max(au['kp'], au['nights'][0]['kp']) + 2.0
        cl = au['nights'][0]['clouds']
        if au['needed'] <= top and (cl is None or cl <= 80):
            once('surge%d' % (now // 10800), 'Solar wind is strong and pointing south (%s nT, %s km per second). The northern lights may brighten in about %d minutes. Look north.' % (au['bz'], au['speed'], au['minutes']), ag)
    sp = au['space'] if au else None
    if sp and 'flare' not in skip and sp['big_time'] and now - sp['big_time'] <= 3 * 3600:
        low = 5e-5 if str(p.get('flare_alert', 'x')).strip().lower() == 'm' else 1e-4
        if sp['big_flux'] >= low:
            once('flare%d' % sp['big_time'], '%s %s%.1f solar flare was seen. Radio blackout level R%d.' % ('An' if 'ABCMX'[sp['big']] in 'AMX' else 'A', 'ABCMX'[sp['big']], sp['big_n'], sp['r']), ag)
    if 'report' not in skip and report_due(p, now):
        once('report%s' % today, report(data), str(p.get('report_group', '')).strip())
    skydata.save('sent.json', {k: v for k, v in sent.items() if now - v < 3 * 86400})


def run(ctl):
    """Update the nodes, then send any alert that is due."""
    ns_nodes.cycle(ctl)
    data = getattr(ctl, '_last', None)
    if not data or time.time() - data['now'] > 600 or not LOCK.acquire(blocking=False):
        return
    try:
        check(ctl, getattr(ctl, '_params', {}) or {}, data)
    except Exception as ex:
        LOGGER.warning('Alert check failed: %s', ex)
    finally:
        LOCK.release()


def test(ctl):
    p = phone_alerts.local(ctl, getattr(ctl, '_params', {}) or {})
    body = 'Test alert. ' + (report(ctl._last) if getattr(ctl, '_last', None) else 'Alerts are working.')
    phone_alerts.send(ctl, TITLE, body, p)
    if say_alerts.enabled(p):
        send(ctl, dict(p, phone_alerts='no'), body)
