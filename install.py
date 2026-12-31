# installer for the ntfy-alarm service
from io import StringIO

import configobj
from weecfg.extension import ExtensionInstaller

CONFIG = """
[NtfyAlarm]
    # ntfy server and topic. Alarms stay disabled until a topic is set.
    server = https://ntfy.sh
    topic = ""
    # Access token, only if the topic needs a login
    token = ""
    # Units for the limits below: METRICWX (C, mm, m/s), METRIC (C, cm, km/h) or US
    unit_system = METRICWX

    # One subsection per alarm. Use 'below', 'above' or both.
    [[Frost]]
        observation = outTemp
        below = 0
        hysteresis = 1
    [[Strong wind]]
        observation = windGust
        above = 15
        hysteresis = 3
        # 1 (min) to 5 (max)
        priority = 5
"""

def loader():
    return NtfyAlarmInstaller()


class NtfyAlarmInstaller(ExtensionInstaller):
    def __init__(self):
        super(NtfyAlarmInstaller, self).__init__(
            version="0.1",
            name="ntfy-alarm",
            description="Send ntfy notifications when a value crosses a threshold",
            author="Tomáš Filo",
            author_email="tfilosk@gmail.com",
            report_services="user.ntfyalarm.NtfyAlarm",
            config=configobj.ConfigObj(StringIO(CONFIG)),
            files=[("bin/user", ["bin/user/ntfyalarm.py"])],
        )