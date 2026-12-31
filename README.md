# ntfy-alarm - service that sends ntfy notifications when a value crosses a threshold

Copyright 2026 Tomáš Filo

Sends a [ntfy](https://ntfy.sh) notification when a WeeWX value drops below or
rises above a limit, and another one when it is back to normal.

## Installation instructions using the installer (recommended)

1.  Install the extension.

    For pip installs:

         weectl extension install ~/ntfy-alarm

    For package installs:

         sudo weectl extension install ~/ntfy-alarm

2.  In the `[NtfyAlarm]` section of the WeeWX configuration file, set `topic`
    and adjust the alarms. See [Configuration](#configuration). Alarms stay
    disabled until a topic is set.

3.  Restart WeeWX

         sudo systemctl restart weewx

## Manual installation instructions

1.  Copy the service to the WeeWX user directory.

    For pip installs:

         cd ~/ntfy-alarm
         cp bin/user/ntfyalarm.py ~/weewx-data/bin/user

    For package installs:

         cd ~/ntfy-alarm
         sudo cp bin/user/ntfyalarm.py /etc/weewx/bin/user

2.  Add a new `[NtfyAlarm]` stanza to the WeeWX configuration file

        [NtfyAlarm]
            server = https://ntfy.sh
            topic = some-long-unguessable-name
            unit_system = METRICWX
            [[Frost]]
                observation = outTemp
                below = 0
                hysteresis = 1
            [[Strong wind]]
                observation = windGust
                above = 15
                hysteresis = 3
                priority = 5

3.  In the WeeWX configuration file, add the service to the end of the existing
    `report_services` setting. Keep it all on one line.

        [Engine]
            [[Services]]
                ...
                report_services = weewx.engine.StdPrint, weewx.engine.StdReport, user.ntfyalarm.NtfyAlarm

4.  Restart WeeWX

         sudo systemctl restart weewx

## Configuration

General options:

| Option        | Description                                                                    | Default           |
| ------------- | ------------------------------------------------------------------------------ | ----------------- |
| `server`      | ntfy server, public or self-hosted                                             | `https://ntfy.sh` |
| `topic`       | ntfy topic to publish to                                                       | (required)        |
| `token`       | Access token, only if the topic needs a login                                  | (none)            |
| `unit_system` | Units of the limits: `METRICWX` (°C, mm, m/s), `METRIC` (°C, cm, km/h) or `US` | `METRICWX`        |

On ntfy.sh, anyone who knows the topic name can read it, so choose one that is
hard to guess.

Each `[[subsection]]` is one alarm. Its name is used as the notification title.

| Option            | Description                                                     | Default    |
| ----------------- | --------------------------------------------------------------- | ---------- |
| `observation`     | WeeWX observation, e.g. `outTemp` or `windGust`                 | (required) |
| `below` / `above` | Limits. Use one or both                                         | (none)     |
| `hysteresis`      | How far past the limit the value must return to clear the alarm | 0          |
| `priority`        | ntfy priority, from 1 (min) to 5 (max)                          | 4          |

Values are checked on every new archive record, typically every 5 minutes.

## hysteresis reasoning explained

A value often hovers around its limit. Without hysteresis, a temperature moving
between -0.1 and 0.1 °C would send a notification at every crossing. With
`below = 0` and `hysteresis = 1`, the alarm starts below 0 °C and clears only
when the temperature is back at 1 °C or higher. For `above` it works the other
way round: with `above = 15` and `hysteresis = 3`, the alarm starts above 15 m/s
and clears at 12 m/s or lower.
