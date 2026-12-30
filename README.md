# Sky Watch

NEW: UD Mobile and Alexa Direct Alerts (requires Alexa Devices Plugin).

- Sky Watch plugin: https://github.com/macjeff/sky-watch-eisy
- Alexa Devices plugin: https://github.com/macjeff/alexa-devices-eisy

Sky Watch tells you what to see in the sky from your own home tonight: exact times, the compass heading to face, how high to look and your chance of seeing it through the clouds. Direct UD Mobile and Alexa alerts can warn you minutes before the Space Station passes over, on a meteor shower night or before a rocket launch.

- Tonight: the best thing to see, cloud cover, Good, Fair or Poor chance, sunset and dark sky time.
- Moon: phase, percent lit, rise and set, next full and new moon, supermoons.
- Planets: Mercury, Venus, Mars, Jupiter and Saturn, each with heading, height and best time.
- Bright stars and constellations that are up tonight.
- ISS and Tiangong passes, day or night: where each appears, climbs highest and disappears, and when the next one you can see comes.
- Meteor showers: peak night, best hour, direction and moonlight.
- Rocket launches: mission, pad, time, delays, which way it flies and whether you may see it.
- Eclipses, moon and planet pairings, twilight and sunrise.
- Northern lights and space weather: aurora outlook for tonight and the next two nights, best hour to look, solar wind surge warning, flares and storm levels, with alerts. Northern Lights shows as the best thing to see tonight when they are worth it. This is everything in Aurora Watch, so you do not need that plugin.
- Every value is a node value you can use in your own programs.
- Enter your street address or just a ZIP code. No account or key. United States locations.
- Chance of seeing and launch visibility are estimates, and launch times often change.
- Alerts need no program and are off until you turn them on. Alexa alerts require the Alexa Devices plugin: https://github.com/macjeff/alexa-devices-eisy

$5 after a 7-day free trial.

## Plugin setup

1. In the eisy plugin store, install Sky Watch.
2. On its Configuration page type your US street address in address, or your 5 digit ZIP code in zip_code, and press Save Changes. Wait about two minutes.
3. On an iPhone open Settings, Apps, Compass, and turn on Use True North (older iPhones: Settings, Compass). Location Services must be on for Compass.
4. In the Compass app hold the phone flat, away from metal, and turn until the number matches the Heading on the node. A fist at arm's length is about 10 degrees of height.

## Phone alerts

1. On your phone, install the UD Mobile app, sign in to your eisy and allow notifications.
2. On the Sky Watch Configuration page add the setting phone_alerts with the value yes and press Save Changes.
3. To alert one UD Mobile group only, add alert_group with the group name exactly as the app shows it (optional).
4. Reload the eisy page, open the Sky Watch controller node and press Send Test Alert.

## Alexa alerts (requires the Alexa Devices plugin)

1. In the eisy plugin store, install Alexa Devices (version 2.2 or newer): https://github.com/macjeff/alexa-devices-eisy
2. Sign it in by following its help, until your Echo devices show as nodes.
3. On the Sky Watch Configuration page add the setting alexa_alerts with the value yes and press Save Changes. To use just one Echo, set alexa_device to its name (for example Kitchen) or its number; leave it empty and every Echo speaks. Names need Alexa Devices 2.2 or newer. See "Pick which Echo speaks" below.
4. Press Send Test Alert on the Sky Watch controller node.

### Pick which Echo speaks

By default every Echo speaks. To use just one:

1. In eisy-ui, open the **Alexa Devices** plugin and click its **Announcements** node.
2. Press **Set Target**. The list shows every Echo and speaker group with its number, like **Kitchen (5)** or **Jeffs office (11)**. Do not choose one; just read it and close the list.
3. Open this plugin's **Configuration** page, add the setting **alexa_device**, and type the name (`Kitchen`) or the number (`5`). Press **Save**.
4. Press **Send Test Alert** on this plugin's controller node and listen. The Echo you picked should speak.

Good to know:
- A name or a number both work. Names are easier to read; numbers are shorter.
- If two Echos have similar names, type the whole name. A name that fits two Echos is refused, and the log says so.
- If the name matches no Echo, nothing is spoken and the log says "no Echo called ...". Check the spelling against the Set Target list.
- Speaker groups work too, so one group can reach many Echos.
- If you ever delete and reinstall Alexa Devices, names keep working, but numbers might change. Check the Set Target list again.
- To pick the Echo for one message only, start `alexa_message` with `[device Kitchen]` or `[device 5]`. Start it with `[announce]` for the announcement chime. You can use both: `[device Kitchen] [announce] Heads up. {what}`.

## Alert settings

pass_alert_minutes (10) and launch_alert_minutes (60) set how early you are warned. alert_daytime_passes = yes also warns about passes you probably will not see. report_time, for example 4:00 PM, sends one daily "tonight" message. Northern lights, solar wind surge and X class flare alerts are included; flare_alert = m adds M5 and bigger. storm_level (1 to 5) adds a heads-up for a forecast storm. aurora_group sends the space weather alerts to another UD Mobile group. alert_skip leaves alerts out: iss, tiangong, meteor, launch, aurora, surge, flare, solar storm, aurora data, report.

## Data

CelesTrak (satellite orbits), Launch Library 2 by The Space Devs (launches), NOAA Space Weather Prediction Center (space weather), National Weather Service (clouds), US Census Bureau and zippopotam.us (location).

## Change log

- 1.0.1 - December 30, 2026: the Echo for Alexa alerts can be chosen by its name (for example Kitchen) or its number. The Alexa instructions are rewritten step by step. Names need Alexa Devices 2.2 or newer.

1.0.0: First release.

FULLY COMPATIBLE WITH NEW EISY PLUGINS.
