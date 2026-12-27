#!/usr/bin/env python3
"""Dynamic separator that hides itself on machines without a battery."""
import glob
import json
import sys

has_battery = bool(
    glob.glob("/sys/class/power_supply/BAT*")
    + glob.glob("/sys/class/power_supply/battery*")
)
if has_battery:
    text = "/" if "slash" in sys.argv[1:] else " "
    print(json.dumps({"text": text, "class": "battery-sep"}))
else:
    print(json.dumps({"text": "", "class": "battery-hidden"}))
