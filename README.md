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
- Northern lights and space weather: aurora outlook for tonight and the next two nights, best hour to look, solar wind surge warning, flares and storm levels, with alerts. Northern Lights shows as the best thing to see tonight when they are worth it. Supports all the Aurora Watch features. Already have Sky Watch? Do not use a plugin slot on the free Aurora Watch: https://github.com/macjeff/aurora-watch-eisy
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

1. In the eisy plugin store, install Alexa Devices (version 2.1 or newer): https://github.com/macjeff/alexa-devices-eisy
2. Sign it in by following its help, until your Echo devices show as nodes.
3. On the Sky Watch Configuration page add the setting alexa_alerts with the value yes and press Save Changes. To use one Echo or speaker group only, set alexa_device.
4. Press Send Test Alert on the Sky Watch controller node.

## Alert settings

pass_alert_minutes (10) and launch_alert_minutes (60) set how early you are warned. alert_daytime_passes = yes also warns about passes you probably will not see. report_time, for example 4:00 PM, sends one daily "tonight" message. Northern lights, solar wind surge and X class flare alerts are included; flare_alert = m adds M5 and bigger. storm_level (1 to 5) adds a heads-up for a forecast storm. aurora_group sends the space weather alerts to another UD Mobile group. alert_skip leaves alerts out: iss, tiangong, meteor, launch, aurora, surge, flare, solar storm, aurora data, report.

## Data

CelesTrak (satellite orbits), Launch Library 2 by The Space Devs (launches), NOAA Space Weather Prediction Center (space weather), National Weather Service (clouds), US Census Bureau and zippopotam.us (location).

## Change log

1.0.0: First release.

FULLY COMPATIBLE WITH NEW EISY PLUGINS.
