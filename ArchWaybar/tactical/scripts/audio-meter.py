#!/usr/bin/env python3
import json
import re
import subprocess

from glyph_center import HAIR, centre_hair

try:
    out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True, stderr=subprocess.DEVNULL)
except Exception:
    out = "Volume: 0.00 [MUTED]"
m = re.search(r"Volume:\s+([\d.]+)", out)
vol = float(m.group(1)) if m else 0.0
muted = "[MUTED]" in out
pct = round(max(0.0, min(1.0, vol)) * 100)
filled = max(0, min(10, round((0 if muted else vol) * 10)))
icon = "\uf026" if muted else "\uf027" if vol < 0.34 else "\uf028"
icon += HAIR * centre_hair(icon, 10, "Bold")
ticks = (f"<span>{'▮' * filled}</span>"
         f"<span alpha='22%'>{'▯' * (10 - filled)}</span>")
label = "MUTE" if muted else f"VOL {pct}%"
text = (f"<span font_desc='JetBrainsMono Nerd Font Bold 10px'>{icon}</span>\n"
        f"<span font_desc='JetBrainsMono Nerd Font 5px'>{ticks}</span>\n"
        f"<span font_desc='JetBrainsMono Nerd Font Bold 10px'>{label}</span>")
print(json.dumps({
    "text": text,
    "class": "muted" if muted else "",
    "tooltip": "Muted" if muted else f"Volume {pct}%",
}))
