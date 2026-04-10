#https://openhab-scripters.github.io/openhab-helper-libraries/Python

from core.rules import rule
from core.triggers import when
from core.metadata import get_value
from core.log import logging, LOG_PREFIX
try:
    from org.openhab.core.thing import ThingUID
except:
    from org.eclipse.smarthome.core.thing import ThingUID

LOG = logging.getLogger("{}.ZWaveLastWakeup".format(LOG_PREFIX))

@rule("Updates ZWave LastWakeup Values on Battery Operated Devices")
# 5min:: @when("Time cron 0 0/5 * 1/1 * ? *")
@when("Time cron 0 0 0/1 1/1 * ? *")
def zwave_last_wakeup(event):
    for i in ir.getItem("zwaveLastWakeup").members:
        LOG.debug("Getting last wakeup for item=[{}]".format(i.name))
        name = get_value(i.name, "name")
        #LOG.debug("ThingUID=[{}]".format(name))
        thing = things.get(ThingUID(name))
        if not (thing.properties is None):
            last_wakeup = thing.properties.get("zwave_lastwakeup")
            if not (last_wakeup is None):
                events.postUpdate(i.name, last_wakeup)
            else: 
                events.postUpdate(i.name, "1900-01-01T10:10:00Z")
        else: 
            events.postUpdate(i.name, "1900-01-01T10:10:00Z")