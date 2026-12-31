#
# MIT License
#
# Copyright (c) 2026 Tomáš Filo tfilosk@gmail.com
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
"""WeeWX service: push a ntfy notification when a value crosses a threshold.

weewx.conf:

[NtfyAlarm]
    server = https://ntfy.sh
    topic = change-me-to-something-unguessable
    # token = tk_xxx            # only if the topic needs a login
    unit_system = METRICWX      # C, mbar, mm, m/s. Or METRIC (km/h, cm), or US
    [[Frost]]
        observation = outTemp
        below = 0
        hysteresis = 1          # all-clear only once it is back above 1
    [[Strong wind]]
        observation = windGust
        above = 15
        hysteresis = 3
        priority = 5            # 1 (min) to 5 (max), default 4

Then add user.ntfyalarm.NtfyAlarm to report_services under [Engine][[Services]].
"""

import json
import logging
import threading
import time
import urllib.request

import weewx
import weewx.units
from weewx.engine import StdService

log = logging.getLogger(__name__)
MAX_AGE = 1800  # ignore old records replayed from the logger after downtime


def _num(section, key, default=None):
    value = section.get(key)
    return default if value in (None, '') else float(value)


class NtfyAlarm(StdService):
    def __init__(self, engine, config_dict):
        super().__init__(engine, config_dict)
        conf = config_dict.get('NtfyAlarm', {})
        self.server = conf.get('server', 'https://ntfy.sh')
        self.topic = conf.get('topic')
        self.token = conf.get('token')
        self.alarms = []
        self.active = {}  # alarm name -> 'below' or 'above'
        if not self.topic:
            log.error("No topic set in [NtfyAlarm]; alarms disabled")
            return
        try:
            self.units = weewx.units.unit_constants[
                conf.get('unit_system', 'METRICWX').upper()]
            for name in conf.sections:
                s = conf[name]
                alarm = dict(name=name, obs=s['observation'],
                             below=_num(s, 'below'), above=_num(s, 'above'),
                             hyst=_num(s, 'hysteresis', 0.0),
                             priority=int(s.get('priority', 4)))
                if alarm['below'] is None and alarm['above'] is None:
                    raise ValueError("%s needs 'below' or 'above'" % name)
                self.alarms.append(alarm)
        except (KeyError, ValueError) as e:
            log.error("Bad [NtfyAlarm] configuration, alarms disabled: %r", e)
            self.alarms = []
            return
        self.bind(weewx.NEW_ARCHIVE_RECORD, self.new_archive_record)
        log.info("Watching %d alarm(s)", len(self.alarms))

    def new_archive_record(self, event):
        if time.time() - event.record['dateTime'] > MAX_AGE:
            return
        record = weewx.units.to_std_system(event.record, self.units)
        for alarm in self.alarms:
            value = record.get(alarm['obs'])
            if value is not None:
                self.check(alarm, value)

    def check(self, a, value):
        was = self.active.get(a['name'])
        low, high, hyst = a['below'], a['above'], a['hyst']
        # An alarm already active stays active until it clears the hysteresis
        if low is not None and value < low + (hyst if was == 'below' else 0):
            now = 'below'
        elif high is not None and value > high - (hyst if was == 'above' else 0):
            now = 'above'
        else:
            now = None
        if now == was:
            return
        self.active[a['name']] = now
        unit = weewx.units.getStandardUnitType(self.units, a['obs'])[0]
        label = weewx.units.default_unit_label_dict.get(unit, '')
        if isinstance(label, (list, tuple)):
            label = label[-1]
        text = "%s = %.1f%s" % (a['obs'], value, label)
        if now:
            limit = low if now == 'below' else high
            text += " (%s %g)" % (now, limit)
            self.send(a['name'], text, a['priority'], 'warning')
        else:
            self.send(a['name'] + ': back to normal', text, 3,
                      'white_check_mark')

    def send(self, title, message, priority, tag):
        body = dict(topic=self.topic, title=title, message=message,
                    priority=priority, tags=[tag])
        threading.Thread(target=self._post, args=(body,), daemon=True).start()

    def _post(self, body):
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        req = urllib.request.Request(self.server, json.dumps(body).encode(),
                                     headers)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=15):
                    log.info("Sent: %s", body['title'])
                    return
            except Exception as e:
                log.error("ntfy attempt %d failed: %s", attempt + 1, e)
                time.sleep(5)
