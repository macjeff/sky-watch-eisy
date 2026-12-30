"""Stars, constellations, meteor showers, eclipses and moon/planet pairings."""
import calendar
import datetime

import astro

# (list number, hours RA, degrees Dec), brightest first; number matches the ns_star list
STARS = [(1, 6.752, -16.72), (2, 14.261, 19.18), (3, 18.616, 38.78), (4, 5.278, 46.0), (5, 5.242, -8.2), (6, 7.655, 5.22),
         (7, 5.919, 7.41), (8, 19.846, 8.87), (9, 4.599, 16.51), (10, 16.49, -26.43), (11, 13.42, -11.16), (12, 7.755, 28.03),
         (13, 22.961, -29.62), (14, 20.69, 45.28), (15, 10.139, 11.97)]
PATTERNS = [(1, 5.6, 0.0), (2, 12.3, 56.0), (3, 1.0, 60.0), (4, 20.6, 42.0), (5, 16.8, -30.0), (6, 10.6, 15.0),
            (7, 4.5, 17.0), (8, 7.0, 23.0), (9, 19.0, -28.0), (10, 23.5, 20.0), (11, 15.0, 75.0)]
# (list number, first day, peak night, last day, radiant RA, radiant Dec, best case per hour)
SHOWERS = [(1, (12, 28), (1, 3), (1, 12), 230, 49, 80), (2, (4, 14), (4, 22), (4, 30), 271, 34, 18),
           (3, (4, 19), (5, 6), (5, 28), 338, -1, 50), (4, (7, 12), (7, 30), (8, 23), 340, -16, 25),
           (5, (7, 17), (8, 12), (8, 24), 48, 58, 100), (6, (10, 2), (10, 21), (11, 7), 95, 16, 20),
           (7, (11, 6), (11, 17), (11, 30), 152, 22, 15), (8, (12, 4), (12, 14), (12, 20), 112, 33, 150),
           (9, (12, 17), (12, 22), (12, 26), 217, 76, 10)]
# UTC time of greatest eclipse (NASA eclipse predictions); number matches ns_eclipse
ECLIPSES = [(5, '2027-02-06 16:00'), (3, '2027-02-20 23:13'), (3, '2027-07-18 16:03'), (4, '2027-08-02 10:07'),
            (3, '2027-08-17 07:14'), (2, '2028-01-12 04:13'), (5, '2028-01-26 15:08'), (2, '2028-07-06 18:20'),
            (4, '2028-07-22 02:56'), (1, '2028-12-31 16:52'), (6, '2029-01-14 17:13'), (6, '2029-06-12 04:05'),
            (1, '2029-06-26 03:22'), (6, '2029-07-11 15:36'), (6, '2029-12-05 15:03'), (1, '2029-12-20 22:42'),
            (5, '2030-06-01 06:28'), (2, '2030-06-15 18:33'), (4, '2030-11-25 06:51'), (3, '2030-12-09 22:28')]
THING = {'Moon': 1, 'Mercury': 2, 'Venus': 3, 'Mars': 4, 'Jupiter': 5, 'Saturn': 6}


def best_of(table, t, here, count=3):
    """The first entries of the table that stand well above the horizon: (number, height, heading)."""
    out = []
    for row in table:
        alt, az = astro.altaz(row[1] * 15, row[2], t, here[0], here[1])
        if alt >= 15:
            out.append((row[0], alt, az))
    return out[:count]


def next_shower(today):
    """(row, peak date): the next peak night, counting tonight."""
    found = []
    for row in SHOWERS:
        for year in (today.year, today.year + 1):
            peak = datetime.date(year, row[2][0], row[2][1])
            if peak >= today:
                found.append((peak, row))
                break
    peak, row = min(found)
    return row, peak


def next_eclipse(now, here):
    """(number, time of peak, seen from here) or None."""
    for kind, text in ECLIPSES:
        t = calendar.timegm(datetime.datetime.strptime(text, '%Y-%m-%d %H:%M').timetuple())
        if t < now - 3 * 3600:
            continue
        if kind <= 3:
            seen = astro.where('Moon', t, here)[0] > 0
        else:
            seen = False
            for k in range(-18, 19):
                s = t + k * 600
                sun_alt, sun_az = astro.where('Sun', s, here)
                alt, az = astro.where('Moon', s, here)
                if sun_alt > 0 and astro.separation((sun_az, sun_alt), (az, alt)) < 0.52:
                    seen = True
        return kind, t, seen
    return None


def pairing(now, here, days=90):
    """The next evening or morning when the moon or two planets stand close together."""
    names = ['Moon', 'Venus', 'Jupiter', 'Mars', 'Saturn', 'Mercury']
    t = now
    sun = lambda x: astro.where('Sun', x, here)[0]
    for _ in range(days * 2):
        down = astro.next_cross(sun, t, -0.833, False, 30)
        up = astro.next_cross(sun, t, -0.833, True, 30)
        if down is None or up is None:
            return None
        when = down + 3600 if down < up else up - 3600
        t = min(down, up) + 7200
        if when < now:
            continue
        spots = {n: astro.where(n, when, here) for n in names}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if spots[a][0] < 5 or spots[b][0] < 5:
                    continue
                gap = astro.separation((spots[a][1], spots[a][0]), (spots[b][1], spots[b][0]))
                if gap <= (5.0 if a == 'Moon' else 3.0):
                    return {'a': a, 'b': b, 't': when, 'alt': spots[b][0], 'az': spots[b][1], 'gap': gap}
    return None
