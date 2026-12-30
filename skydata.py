"""Location, cloud forecast, satellite passes and rocket launches. Everything fetched is cached in
persist/ so restarts do not fetch again."""
import datetime
import io
import json
import logging
import math
import os
import re
import time
import urllib.parse
import urllib.request

import astro

LOGGER = logging.getLogger('udi_interface')
HERE = os.path.dirname(os.path.abspath(__file__))
PERSIST = os.path.join(HERE, 'persist')
AGENT = 'eisy-sky-watch/1.0'
ZIP_URL = 'https://api.zippopotam.us/us/%s'
ADDRESS_URL = ('https://geocoding.geo.census.gov/geocoder/locations/onelineaddress'
               '?benchmark=Public_AR_Current&format=json&address=%s')
SAT_URL = 'https://celestrak.org/NORAD/elements/gp.php?CATNR=%d&FORMAT=csv'
SATS = {'iss': 25544, 'tiangong': 48274}
LL = 'https://ll.thespacedevs.com/2.3.0/launches/upcoming/?mode=normal&limit=15&hide_recent_previous=true'
PADS = '&location__ids=11,12,21,27,143'  # Vandenberg, Cape Canaveral, Wallops, Kennedy, Starbase


def fetch(url, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(8000000).decode('utf-8', 'replace')


def load(name):
    try:
        with open(os.path.join(PERSIST, name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(name, data):
    try:
        os.makedirs(PERSIST, exist_ok=True)
        with open(os.path.join(PERSIST, name), 'w') as f:
            json.dump(data, f)
    except OSError as ex:
        LOGGER.warning('Could not save %s: %s', name, ex)


def cached(name, every, retry, get, key=''):
    """Data from the file, fetched again when older than every seconds. A failure waits retry seconds."""
    box = load(name)
    if box.get('key', '') != key:
        box = {'key': key}
    now = time.time()
    if now - box.get('at', 0) < every or now - box.get('failed', 0) < retry:
        return box.get('data'), box.get('at', 0)
    try:
        box.update(data=get(), at=now, failed=0)
    except Exception as ex:
        LOGGER.warning('%s could not be read: %s', name, type(ex).__name__)
        box['failed'] = now
    save(name, box)
    return box.get('data'), box.get('at', 0)


def location(params):
    """(lat, lon) or raises ValueError with words for the plugin page."""
    lat, lon = str(params.get('latitude') or '').strip(), str(params.get('longitude') or '').strip()
    if lat and lon:
        return float(lat), float(lon)
    address = ' '.join(str(params.get('address') or '').split())
    zip_code = str(params.get('zip_code') or '').strip()[:5]
    place = load('location.json')
    key = '%s|%s' % (address, zip_code)
    if place.get('key') == key:
        return place['lat'], place['lon']
    found = None
    if address:
        try:
            matches = json.loads(fetch(ADDRESS_URL % urllib.parse.quote(address)))['result']['addressMatches']
            if matches:
                found = (matches[0]['coordinates']['y'], matches[0]['coordinates']['x'])
        except Exception as ex:
            LOGGER.warning('Address lookup failed: %s', type(ex).__name__)
    if not found and re.fullmatch(r'\d{5}', zip_code):
        spot = json.loads(fetch(ZIP_URL % zip_code))['places'][0]
        found = (spot['latitude'], spot['longitude'])
    if not found:
        raise ValueError('enter your street address or 5 digit ZIP code on the Configuration page')
    place = {'key': key, 'lat': round(float(found[0]), 4), 'lon': round(float(found[1]), 4)}
    save('location.json', place)
    return place['lat'], place['lon']


def iso(text):
    when = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    return when.timestamp()


def clouds(here):
    """[(start, end, percent)] from the National Weather Service."""
    def get():
        point = json.loads(fetch('https://api.weather.gov/points/%.4f,%.4f' % here))
        grid = json.loads(fetch(point['properties']['forecastGridData']))
        out = []
        for v in grid['properties']['skyCover']['values']:
            start, length = v['validTime'].split('/')
            m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?)?', length)
            hours = int(m.group(1) or 0) * 24 + int(m.group(2) or 0) if m else 1
            if v.get('value') is not None:
                out.append((iso(start), iso(start) + 3600 * max(1, hours), v['value']))
        return out
    data, at = cached('clouds.json', 3600, 900, get, '%.4f,%.4f' % here)
    return data if data and time.time() - at < 36 * 3600 else []


def cloud_at(rows, t):
    for start, end, value in rows:
        if start <= t < end:
            return int(round(value))
    return None


def orbits():
    """{'iss': csv text, ...} from CelesTrak, read at most twice a day."""
    out = {}
    for name, number in SATS.items():
        data, at = cached('orbit_%s.json' % name, 12 * 3600, 6 * 3600, lambda: fetch(SAT_URL % number))
        if data and time.time() - at < 14 * 86400:
            out[name] = data
    return out


def look(sat, t, here):
    """(height, heading, sunlit) of a satellite."""
    jd = t / 86400 + 2440587.5
    error, r, _ = sat.sgp4(math.floor(jd), jd - math.floor(jd))
    if error:
        return -90.0, 0.0, False
    lat, lon = here
    g = (280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360
    e2 = 0.00669438
    n = 6378.137 / math.sqrt(1 - e2 * astro.S(lat) ** 2)
    obs = (n * astro.C(lat) * astro.C(lon + g), n * astro.C(lat) * astro.S(lon + g), n * (1 - e2) * astro.S(lat))
    d = [r[i] - obs[i] for i in range(3)]
    x = d[0] * astro.C(g) + d[1] * astro.S(g)
    y = -d[0] * astro.S(g) + d[1] * astro.C(g)
    z = d[2]
    east = -astro.S(lon) * x + astro.C(lon) * y
    north = -astro.S(lat) * astro.C(lon) * x - astro.S(lat) * astro.S(lon) * y + astro.C(lat) * z
    up = astro.C(lat) * astro.C(lon) * x + astro.C(lat) * astro.S(lon) * y + astro.S(lat) * z
    alt = math.asin(up / math.sqrt(x * x + y * y + z * z)) / astro.RAD
    sra, sdec, _ = astro.radec('Sun', t)
    s = (astro.C(sdec) * astro.C(sra), astro.C(sdec) * astro.S(sra), astro.S(sdec))
    dot = sum(r[i] * s[i] for i in range(3))
    lit = dot > 0 or sum((r[i] - dot * s[i]) ** 2 for i in range(3)) > 6378 ** 2
    return alt, astro.at2(east, north) % 360, lit


def passes(csv_text, here, start, days=10):
    """Passes at least 10 degrees up, day or night. see: 1 visible, 5 daylight, 4 in shadow.
    A visible pass is trimmed to the part you can see."""
    from sgp4 import omm
    from sgp4.api import Satrec
    sat = Satrec()
    omm.initialize(sat, next(omm.parse_csv(io.StringIO(csv_text))))
    out, t, end = [], start - 900, start + days * 86400
    while t < end:
        if look(sat, t, here)[0] < 0:
            t += 60
            continue
        seen, above = [], []
        t -= 60
        misses = 0
        while misses < 12:
            alt, az, lit = look(sat, t, here)
            if alt >= 10:
                above.append((t, alt, az))
                if lit and astro.where('Sun', t, here)[0] < -6:
                    seen.append((t, alt, az))
            misses = misses + 1 if alt < 0 else 0
            t += 10
        part = seen if len(seen) >= 6 else above
        if len(part) >= 6:
            top = max(part, key=lambda s: s[1])
            see = 1 if part is seen else (5 if astro.where('Sun', top[0], here)[0] >= -6 else 4)
            out.append({'a': part[0], 'm': top, 'z': part[-1], 'see': see})
        t += 1200
    return out


def launches():
    """(launches from US pads, launches anywhere), read every 3 hours (limit is 15 requests an hour)."""
    def get(name, url):
        def read():
            old = {x['id']: x for x in load(name).get('data') or []}
            out = []
            for r in json.loads(fetch(url))['results']:
                pad, mission = r.get('pad') or {}, r.get('mission') or {}
                item = {'id': r['id'], 'name': r.get('name') or 'Unknown', 'net': iso(r['net']),
                        'status': (r.get('status') or {}).get('abbrev') or '',
                        'exact': (r.get('net_precision') or {}).get('abbrev') in ('SEC', 'MIN', 'HR'),
                        'precision': (r.get('net_precision') or {}).get('abbrev') or '',
                        'pad': (pad.get('location') or {}).get('name') or pad.get('name') or 'Unknown',
                        'lat': float(pad.get('latitude') or 0), 'lon': float(pad.get('longitude') or 0),
                        'orbit': (mission.get('orbit') or {}).get('abbrev') or '', 'mission': mission.get('name') or ''}
                before = old.get(item['id'])
                item['delayed'] = bool(before and (before.get('delayed') or item['net'] > before['net'] + 300))
                out.append(item)
            return out
        return read
    result = []
    for name, url in (('launch_us.json', LL + PADS), ('launch_all.json', LL)):
        data, at = cached(name, 3 * 3600, 3600, get(name, url))
        result.append(data if data and time.time() - at < 2 * 86400 else [])
    return result


def miles(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(min(1.0, math.sqrt(h)))


def bearing(a, b):
    d = b[1] - a[1]
    return astro.at2(astro.S(d) * astro.C(b[0]), astro.C(a[0]) * astro.S(b[0]) - astro.S(a[0]) * astro.C(b[0]) * astro.C(d)) % 360


def flight(item, here):
    """(where it is going, direction it flies or None, heading to look or None, visibility, miles).
    A rough estimate from the pad, the kind of orbit, the distance and daylight."""
    orbit, pad = item['orbit'], (item['lat'], item['lon'])
    name = '%s %s' % (item['name'], item['mission'])
    going = {'LEO': 2, 'ISS': 1, 'SSO': 3, 'PO': 3, 'GTO': 4, 'GEO': 4, 'GSO': 4, 'MEO': 4, 'HEO': 4, 'TLI': 5, 'LO': 5,
             'Sub': 7, 'Helio-N/A': 6, 'Sun-Earth L1': 6, 'Sun-Earth L2': 6}.get(orbit, 8 if orbit else 0)
    if re.search(r'ISS|CRS|Crew-|Cygnus|NG-\d|Starliner', name):
        going = 1
    place = item['pad']
    fly = None
    if 'Wallops' in place:
        fly = 135
    elif 'Vandenberg' in place:
        fly = 180
    elif 'Canaveral' in place or 'Kennedy' in place:
        fly = 45 if going in (1, 2) else 90
    elif 'Starbase' in place:
        fly = 95
    if going == 7:
        fly = None
    far = miles(here, pad)
    dark = astro.where('Sun', item['net'], here)[0] < -3
    heading = None
    seen = 3
    if far <= 450:
        heading, seen = bearing(here, pad), 1 if dark else 4
    elif far <= 1000 and pad[0] < 32 and pad[1] < -79 and fly == 45 and here[1] > -85 and 30 < here[0] < 46:
        heading, seen = bearing(here, (34.5, -73.5)), 2 if dark else 4  # climbing offshore up the East Coast
    elif far <= 900:
        heading, seen = bearing(here, pad), 2 if dark else 4
    if not item['exact'] and seen in (1, 2, 4):
        seen = 2 if seen != 4 else 0
    return going, fly, heading, seen, far
