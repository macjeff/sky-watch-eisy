"""Sun, moon and planet positions (Paul Schlyter's method), good to a fraction of a degree."""
import math

RAD = math.pi / 180
EARTH_KM = 6378.14


def S(a):
    return math.sin(a * RAD)


def C(a):
    return math.cos(a * RAD)


def at2(y, x):
    return math.atan2(y, x) / RAD


def day(t):
    return t / 86400 + 2440587.5 - 2451543.5


def orbit(M, e, a):
    M %= 360
    E = M + e / RAD * S(M) * (1 + e * C(M))
    for _ in range(8):
        E -= (E - e / RAD * S(E) - M) / (1 - e * C(E))
    x, y = a * (C(E) - e), a * math.sqrt(1 - e * e) * S(E)
    return at2(y, x), math.hypot(x, y)


def sun_elements(d):
    return 282.9404 + 4.70935e-5 * d, 0.016709 - 1.151e-9 * d, (356.0470 + 0.9856002585 * d) % 360


def sun_ecl(d):
    w, e, M = sun_elements(d)
    v, r = orbit(M, e, 1.0)
    return (v + w) % 360, r


def elements(name, d):
    return {
        'Mercury': (48.3313 + 3.24587e-5 * d, 7.0047 + 5e-8 * d, 29.1241 + 1.01444e-5 * d, 0.387098, 0.205635 + 5.59e-10 * d, 168.6562 + 4.0923344368 * d),
        'Venus': (76.6799 + 2.4659e-5 * d, 3.3946 + 2.75e-8 * d, 54.891 + 1.38374e-5 * d, 0.72333, 0.006773 - 1.302e-9 * d, 48.0052 + 1.6021302244 * d),
        'Mars': (49.5574 + 2.11081e-5 * d, 1.8497 - 1.78e-8 * d, 286.5016 + 2.92961e-5 * d, 1.523688, 0.093405 + 2.516e-9 * d, 18.6021 + 0.5240207766 * d),
        'Jupiter': (100.4542 + 2.76854e-5 * d, 1.303 - 1.557e-7 * d, 273.8777 + 1.64505e-5 * d, 5.20256, 0.048498 + 4.469e-9 * d, 19.895 + 0.0830853001 * d),
        'Saturn': (113.6634 + 2.3898e-5 * d, 2.4886 - 1.081e-7 * d, 339.3939 + 2.97661e-5 * d, 9.55475, 0.055546 - 9.499e-9 * d, 316.967 + 0.0334442282 * d),
        'Moon': (125.1228 - 0.0529538083 * d, 5.1454, 318.0634 + 0.1643573223 * d, 60.2666, 0.0549, 115.3654 + 13.0649929509 * d),
    }[name]


def helio(name, d):
    """(ecliptic lon, lat, distance)"""
    N, i, w, a, e, M = elements(name, d)
    v, r = orbit(M, e, a)
    u = v + w
    x = r * (C(N) * C(u) - S(N) * S(u) * C(i))
    y = r * (S(N) * C(u) + C(N) * S(u) * C(i))
    z = r * S(u) * S(i)
    lon, lat = at2(y, x), at2(z, math.hypot(x, y))
    if name == 'Moon':
        ws, _, Ms = sun_elements(d)
        Mm = M % 360
        Lm = Mm + w + N
        D = Lm - (Ms + ws)
        F = Lm - N
        lon += (-1.274 * S(Mm - 2 * D) + 0.658 * S(2 * D) - 0.186 * S(Ms) - 0.059 * S(2 * Mm - 2 * D) - 0.057 * S(Mm - 2 * D + Ms)
                + 0.053 * S(Mm + 2 * D) + 0.046 * S(2 * D - Ms) + 0.041 * S(Mm - Ms) - 0.035 * S(D) - 0.031 * S(Mm + Ms)
                - 0.015 * S(2 * F - 2 * D) + 0.011 * S(Mm - 4 * D))
        lat += (-0.173 * S(F - 2 * D) - 0.055 * S(Mm - F - 2 * D) - 0.046 * S(Mm + F - 2 * D) + 0.033 * S(F + 2 * D) + 0.017 * S(2 * Mm + F))
        r += -0.58 * C(Mm - 2 * D) - 0.46 * C(2 * D)
    elif name in ('Jupiter', 'Saturn'):
        Mj = elements('Jupiter', d)[5]
        Ms = elements('Saturn', d)[5]
        if name == 'Jupiter':
            lon += (-0.332 * S(2 * Mj - 5 * Ms - 67.6) - 0.056 * S(2 * Mj - 2 * Ms + 21) + 0.042 * S(3 * Mj - 5 * Ms + 21)
                    - 0.036 * S(Mj - 2 * Ms) + 0.022 * C(Mj - Ms) + 0.023 * S(2 * Mj - 3 * Ms + 52) - 0.016 * S(Mj - 5 * Ms - 69))
        else:
            lon += (0.812 * S(2 * Mj - 5 * Ms - 67.6) - 0.229 * C(2 * Mj - 4 * Ms - 2) + 0.119 * S(Mj - 2 * Ms - 3)
                    + 0.046 * S(2 * Mj - 6 * Ms - 69) + 0.014 * S(Mj - 3 * Ms + 32))
            lat += -0.02 * C(2 * Mj - 4 * Ms - 2) + 0.018 * S(2 * Mj - 6 * Ms - 49)
    return lon % 360, lat, r


def ecliptic(name, t):
    """Geocentric (lon, lat, distance)."""
    d = day(t)
    if name == 'Sun':
        lon, r = sun_ecl(d)
        return lon, 0.0, r
    lon, lat, r = helio(name, d)
    if name == 'Moon':
        return lon, lat, r
    slon, sr = sun_ecl(d)
    x = r * C(lat) * C(lon) + sr * C(slon)
    y = r * C(lat) * S(lon) + sr * S(slon)
    z = r * S(lat)
    return at2(y, x) % 360, at2(z, math.hypot(x, y)), math.sqrt(x * x + y * y + z * z)


def radec(name, t):
    lon, lat, r = ecliptic(name, t)
    ob = 23.4393 - 3.563e-7 * day(t)
    x, y, z = C(lat) * C(lon), C(lat) * S(lon), S(lat)
    ye, ze = y * C(ob) - z * S(ob), y * S(ob) + z * C(ob)
    return at2(ye, x) % 360, at2(ze, math.hypot(x, ye)), r


def altaz(ra, dec, t, lat, lon):
    d = day(t)
    w, _, M = sun_elements(d)
    lst = M + w + 180 + (t % 86400) / 240 + lon
    ha = lst - ra
    alt = math.asin(max(-1.0, min(1.0, S(lat) * S(dec) + C(lat) * C(dec) * C(ha)))) / RAD
    az = (at2(S(ha), C(ha) * S(lat) - math.tan(dec * RAD) * C(lat)) + 180) % 360
    return alt, az


def where(name, t, here):
    """(height, compass heading) of a body as seen from here."""
    ra, dec, r = radec(name, t)
    alt, az = altaz(ra, dec, t, here[0], here[1])
    if name == 'Moon':
        alt -= math.asin(1.0 / r) / RAD * C(alt)
    return alt, az


def separation(a, b):
    """Angle between two (ra, dec) or (az, alt) pairs."""
    v = S(a[1]) * S(b[1]) + C(a[1]) * C(b[1]) * C(a[0] - b[0])
    return math.acos(max(-1.0, min(1.0, v))) / RAD


def next_cross(func, start, level, rising, hours=36):
    """First time func(t) crosses level going up (or down), or None."""
    step = 600
    t, prev = start, func(start) - level
    while t < start + hours * 3600:
        now = func(t + step) - level
        if (prev < 0 <= now) if rising else (prev >= 0 > now):
            lo, hi = t, t + step
            for _ in range(8):
                mid = (lo + hi) / 2
                if (func(mid) - level >= 0) == rising:
                    hi = mid
                else:
                    lo = mid
            return hi
        t, prev = t + step, now
    return None


def elongation(t):
    return (ecliptic('Moon', t)[0] - ecliptic('Sun', t)[0]) % 360


def lit(t):
    m, s = ecliptic('Moon', t), ecliptic('Sun', t)
    return (1 - C(m[1]) * C(m[0] - s[0])) / 2


def phase(t):
    e = elongation(t)
    for index, mark in ((0, 0), (0, 360), (2, 90), (4, 180), (6, 270)):
        if abs(e - mark) <= 8:
            return index
    return 1 + 2 * int(e // 90)


def next_phase(t, target):
    """Next new (0) or full (180) moon."""
    def diff(x):
        return (elongation(x) - target + 180) % 360 - 180
    prev = diff(t)
    while True:
        now = diff(t + 21600)
        if prev < 0 <= now:
            lo, hi = t, t + 21600
            for _ in range(12):
                mid = (lo + hi) / 2
                if diff(mid) >= 0:
                    hi = mid
                else:
                    lo = mid
            return hi
        t, prev = t + 21600, now
