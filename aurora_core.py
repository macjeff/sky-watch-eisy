"""Aurora and space weather numbers, shared by Aurora Watch and the Aurora nodes inside Sky Watch.
One function, snapshot(), returns everything. It keeps its own short cache so it can be called often."""
import datetime
import json
import logging
import math
import re
import threading
import time
import urllib.request

LOGGER = logging.getLogger('udi_interface')
BASE = 'https://services.swpc.noaa.gov/'
KP = BASE + 'products/noaa-planetary-k-index-forecast.json'
MAP = BASE + 'json/ovation_aurora_latest.json'
WIND_MAG = BASE + 'products/summary/solar-wind-mag-field.json'
WIND_SPEED = BASE + 'products/summary/solar-wind-speed.json'
XRAY = BASE + 'json/goes/primary/xrays-6-hour.json'
SCALES = BASE + 'products/noaa-scales.json'
POINTS = 'https://api.weather.gov/points/%.4f,%.4f'
POLE = (80.8, -72.7)          # north geomagnetic pole
L1_KM = 1500000.0             # distance from the solar wind satellite to Earth
AGENT = 'eisy-plugin'
LOCK = threading.RLock()
CACHE = {}
WIND = []                     # [(time, bz, speed)] readings kept while the plugin runs


def fetch_json(url, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read(20000000).decode('utf-8', 'replace'))


def cached(key, seconds, loader):
    """Value of loader(), reused for this many seconds. An old value is kept if a reload fails."""
    now = time.time()
    hit = CACHE.get(key)
    if hit and now - hit[0] < seconds:
        return hit[1]
    try:
        value = loader()
    except Exception as ex:
        if hit:
            LOGGER.warning('Aurora: %s: %s (using older data)', key, ex)
            return hit[1]
        raise
    CACHE[key] = (now, value)
    return value


def stamp(text):
    """ISO time -> seconds. A time with no offset is UTC."""
    when = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    return when.timestamp()


# ---------------------------------------------------------------- aurora outlook

def magnetic_latitude(here):
    lat, lon, plat, plon = map(math.radians, (here[0], here[1], POLE[0], POLE[1]))
    s = math.sin(lat) * math.sin(plat) + math.cos(lat) * math.cos(plat) * math.cos(lon - plon)
    return math.degrees(math.asin(max(-1.0, min(1.0, s))))


def edge(kp):
    """Magnetic latitude of the aurora's southern edge at this Kp."""
    return 66.5 - 2.05 * kp


def outlook(mlat, kp):
    """0 not likely, 1 possible low in the north (seen from up to 5 degrees south of the edge), 2 likely."""
    if mlat >= edge(kp):
        return 2
    return 1 if mlat >= edge(kp) - 5 else 0


def kp_needed(mlat):
    return round(max(0.0, min(9.0, (66.5 - 5 - mlat) / 2.05)), 1)


def storm(kp):
    """NOAA G scale: Kp 5 is G1 ... Kp 9 is G5."""
    return max(0, min(5, int(kp + 0.34) - 4))


def worth(chance, clouds):
    """0 no aurora expected, 1 no too cloudy, 2 maybe, 3 yes."""
    if chance == 0:
        return 0
    if clouds is None:
        return 2
    if clouds > 70:
        return 1
    return 3 if chance == 2 and clouds <= 40 else 2


def kp_rows(data):
    out = []
    for row in data:
        try:
            out.append((stamp(row['time_tag']), float(row['kp'])))
        except (KeyError, TypeError, ValueError):
            continue
    if not out:
        raise RuntimeError('no Kp numbers')
    return sorted(out)


def nights(now):
    """[(begin, end)] seconds for the next three nights, 6 PM to 6 AM local time."""
    local = datetime.datetime.fromtimestamp(now)
    first = local.date() - datetime.timedelta(days=1 if local.hour < 6 else 0)
    out = []
    for n in range(3):
        begin = datetime.datetime.combine(first + datetime.timedelta(days=n), datetime.time(18))
        out.append((begin.timestamp(), begin.timestamp() + 12 * 3600))
    return out


def highest(rows, begin, end):
    return max([kp for start, kp in rows if start < end and start + 10800 > begin], default=0.0)


def kp_at(rows, when):
    for start, kp in rows:
        if start <= when < start + 10800:
            return kp
    return None


def current(rows, now):
    past = [kp for start, kp in rows if start <= now]
    return past[-1] if past else rows[0][1]


def overhead(data, here):
    lon, lat = int(round(here[1])) % 360, int(round(here[0]))
    for x, y, value in data.get('coordinates') or []:
        if x == lon and y == lat:
            return int(value)
    return 0


def hours_of(duration):
    m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?)?', duration)
    return max(1, int(m.group(1) or 0) * 24 + int(m.group(2) or 0)) if m else 1


def sky_rows(values):
    """National Weather Service sky cover values -> [(start, end, percent)]."""
    out = []
    for v in values:
        if v.get('value') is None:
            continue
        start, duration = v['validTime'].split('/')
        start = stamp(start)
        out.append((start, start + 3600 * hours_of(duration), float(v['value'])))
    return out


def cloud(rows, begin, end):
    """Average sky cover percent over a time span, from [(start, end, percent)], or None."""
    total = hours = 0
    t = begin
    while t < end:
        for start, stop, pct in rows:
            if start <= t < stop:
                total += pct
                hours += 1
                break
        t += 3600
    return int(round(total / hours)) if hours else None


def darkness(here, now):
    """Hours between sunset and sunrise tonight (geometric, close enough for planning)."""
    day = datetime.datetime.fromtimestamp(now).timetuple().tm_yday
    decl = math.radians(23.44 * math.sin(math.radians(360.0 / 365.0 * (284 + day))))
    x = -math.tan(math.radians(here[0])) * math.tan(decl)
    if x >= 1:
        return 24.0
    if x <= -1:
        return 0.0
    return round(24.0 - 2 * math.degrees(math.acos(x)) / 15.0, 1)


def moon_lit(when):
    """Percent of the moon lit at this time (from the 29.53 day cycle)."""
    days = (when - 947182440) / 86400.0
    return int(round((1 - math.cos(2 * math.pi * (days % 29.530588853) / 29.530588853)) / 2 * 100))


def sun_altitude(here, when):
    """Height of the sun in degrees (low precision, good to about a degree)."""
    days = when / 86400.0 + 2440587.5 - 2451545.0
    mean = math.radians((357.5291 + 0.98560028 * days) % 360)
    lon = math.radians((280.459 + 0.98564736 * days + 1.915 * math.sin(mean) + 0.02 * math.sin(2 * mean)) % 360)
    tilt = math.radians(23.439 - 0.0000004 * days)
    decl = math.asin(math.sin(tilt) * math.sin(lon))
    right = math.atan2(math.cos(tilt) * math.sin(lon), math.cos(lon))
    sidereal = math.radians((280.46061837 + 360.98564736629 * days + here[1]) % 360)
    hour = sidereal - right
    lat = math.radians(here[0])
    return math.degrees(math.asin(math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(hour)))


def best_time(here, mlat, rows, sky, now, lit):
    """Start of the best hour tonight (seconds), or None. Needs a dark sky and some aurora chance."""
    begin, end = nights(now)[0]
    best = None
    t = max(begin, math.floor(now / 3600) * 3600 + 3600 if now > begin else begin)
    while t < end:
        mid = t + 1800
        kp = kp_at(rows, mid)
        if kp is not None and sun_altitude(here, mid) < -12:
            out = outlook(mlat, kp)
            if out:
                clouds = cloud(sky, t, t + 3600)
                local = datetime.datetime.fromtimestamp(t)
                from_midnight = abs(((local.hour + 12) % 24) - 12)
                score = out * 100 + kp * 3 + (100 - (50 if clouds is None else clouds)) * 0.5 - lit * 0.1 - from_midnight
                if clouds is not None and clouds > 85:
                    score -= 100
                if best is None or score > best[0]:
                    best = (score, t)
        t += 3600
    return best[1] if best else None


# ---------------------------------------------------------------- solar wind

def read_wind(now):
    """Add the newest solar wind reading to the history and return it as (bz, speed, age in seconds) or None."""
    mag = fetch_json(WIND_MAG)[-1]
    speed = fetch_json(WIND_SPEED)[-1]
    bz, fast = mag.get('bz_gsm'), speed.get('proton_speed')
    if bz is None or fast is None or bz <= -900:
        return None
    when = stamp(mag['time_tag'])
    with LOCK:
        if not WIND or WIND[-1][0] != when:
            WIND.append((when, float(bz), float(fast)))
        del WIND[:-12]
    return float(bz), float(fast), now - when


def wind_state(now):
    """(status, bz, speed, minutes away): 0 quiet, 1 building, 2 surge likely, 3 no data."""
    try:
        latest = cached('wind', 270, lambda: read_wind(now))
    except Exception as ex:
        LOGGER.warning('Aurora: solar wind: %s', ex)
        latest = None
    if not latest:
        return 3, 0.0, 0, 0
    bz, speed, age = latest
    if age > 1800:
        return 3, 0.0, 0, 0
    with LOCK:
        recent = [r for r in WIND if now - r[0] <= 1500][-3:]
    avg = sum(r[1] for r in recent) / len(recent) if recent else bz
    minutes = int(round(L1_KM / max(250.0, speed) / 60.0))
    if (len(recent) >= 2 and avg <= -7) or (len(recent) >= 2 and avg <= -5 and speed >= 600):
        status = 2
    elif avg <= -4 or (bz <= -4 and len(recent) < 2):
        status = 1
    else:
        status = 0
    return status, round(bz, 1), int(round(speed)), minutes


# ---------------------------------------------------------------- flares and scales

FLARE = ('A', 'B', 'C', 'M', 'X')


def flare_class(flux):
    """(class number 0-4 for A B C M X, strength such as 2.3)."""
    if flux is None or flux <= 0:
        return 0, 0.0
    for n, floor in ((4, 1e-4), (3, 1e-5), (2, 1e-6), (1, 1e-7)):
        if flux >= floor:
            return n, round(min(99.9, flux / floor), 1)
    return 0, round(max(0.1, flux / 1e-8), 1)


def radio_scale(flux):
    """NOAA R scale from the flare flux: M1 R1, M5 R2, X1 R3, X10 R4, X20 R5."""
    if flux is None:
        return 0
    for n, floor in ((5, 2e-3), (4, 1e-3), (3, 1e-4), (2, 5e-5), (1, 1e-5)):
        if flux >= floor:
            return n
    return 0


def read_xrays():
    rows = []
    for r in fetch_json(XRAY):
        if r.get('energy') == '0.1-0.8nm' and r.get('flux') is not None:
            try:
                rows.append((stamp(r['time_tag']), float(r['flux'])))
            except (KeyError, TypeError, ValueError):
                continue
    if not rows:
        raise RuntimeError('no X-ray numbers')
    rows.sort()
    return rows


def space_state(now):
    """Flares and NOAA scales. Keys: r, s, g_now, g1, g2, flare, flare_n, big, big_n, big_flux, big_time."""
    out = {'r': 0, 's': 0, 'g_now': 0, 'g1': 0, 'g2': 0, 'flare': 0, 'flare_n': 0.0, 'big': 0, 'big_n': 0.0,
           'big_flux': 0.0, 'big_time': 0}
    try:
        rows = cached('xray', 540, read_xrays)
        recent = [r for r in rows if now - r[0] <= 900] or rows[-3:]
        flux = sorted(f for _, f in recent)[len(recent) // 2]     # median of the last few minutes
        out['flare'], out['flare_n'] = flare_class(flux)
        top = max(rows, key=lambda r: r[1])
        out['big'], out['big_n'] = flare_class(top[1])
        out['big_flux'], out['big_time'] = top[1], top[0]
        out['r'] = radio_scale(flux)
    except Exception as ex:
        LOGGER.warning('Aurora: flares: %s', ex)
    try:
        sc = cached('scales', 540, lambda: fetch_json(SCALES))
        out['s'] = int(sc['0']['S']['Scale'] or 0)
        out['r'] = max(out['r'], int(sc['0']['R']['Scale'] or 0))
        out['g_now'] = int(sc['0']['G']['Scale'] or 0)
        out['g1'] = int(sc['1']['G']['Scale'] or 0)
        out['g2'] = int(sc['2']['G']['Scale'] or 0)
    except Exception as ex:
        LOGGER.warning('Aurora: NOAA scales: %s', ex)
    return out


# ---------------------------------------------------------------- everything at once

def snapshot(here, now=None, sky=None):
    """All the numbers for this spot. sky is [(start, end, percent)] cloud cover if the caller already has it.
    Raises ValueError south of the equator and RuntimeError with no Kp numbers."""
    now = now or time.time()
    if here[0] < 0:
        raise ValueError('this plugin covers the northern half of the world only')
    key = '%.3f,%.3f' % here
    rows = kp_rows(cached('kp', 840, lambda: fetch_json(KP)))
    mlat = magnetic_latitude(here)
    kp = current(rows, now)
    try:
        chance = overhead(cached('map', 840, lambda: fetch_json(MAP)), here)
    except Exception as ex:
        chance = None
        LOGGER.warning('Aurora: map: %s', ex)
    if sky is None:
        try:
            props = cached('points' + key, 86400, lambda: fetch_json(POINTS % here))['properties']
            sky = sky_rows(cached('sky' + key, 1500, lambda: fetch_json(props['forecastGridData']))['properties']['skyCover']['values'])
        except Exception as ex:
            sky = []
            LOGGER.warning('Aurora: clouds: %s', ex)
    found = []
    for n, (begin, end) in enumerate(nights(now)):
        top = highest(rows, begin, end)
        clouds = cloud(sky, begin, end)
        out = outlook(mlat, top)
        found.append({'out': out, 'kp': top, 'storm': storm(top), 'clouds': clouds, 'score': worth(out, clouds)})
    best = max(range(len(found)), key=lambda i: (found[i]['score'], -(found[i]['clouds'] if found[i]['clouds'] is not None else 50), -i))
    lit = moon_lit(nights(now)[0][0] + 5 * 3600)
    best_at = best_time(here, mlat, rows, sky, now, lit)
    status, bz, speed, minutes = wind_state(now)
    return {
        'now': now, 'kp': kp, 'mlat': mlat, 'out': outlook(mlat, kp), 'chance': chance, 'storm': storm(kp),
        'needed': kp_needed(mlat), 'nights': found, 'worth': found[0]['score'],
        'best_night': best + 1 if found[best]['score'] > 0 else 0, 'dark_hours': darkness(here, now), 'moon': lit,
        'best_at': best_at, 'best_time': None if best_at is None else datetime.datetime.fromtimestamp(best_at).hour * 60,
        'surge': status, 'bz': bz, 'speed': speed, 'minutes': minutes,
        'space': space_state(now),
    }
