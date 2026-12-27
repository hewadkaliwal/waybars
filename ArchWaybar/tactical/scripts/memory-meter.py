#!/usr/bin/env python3
import json
from pathlib import Path

info = {}
for line in Path("/proc/meminfo").read_text().splitlines():
    if ":" in line:
        k, v = line.split(":", 1)
        info[k] = int(v.split()[0])
total = info.get("MemTotal", 1)
avail = info.get("MemAvailable", info.get("MemFree", 0))
used = total - avail
ratio = used / total
cells = 8
filled = max(0, min(cells, round(ratio * cells)))
bar = (f"<span>{'█' * filled}</span>"
       f"<span alpha='22%'>{'█' * (cells - filled)}</span>")
text = (f"<span font_desc='JetBrainsMono Nerd Font Bold 10px'>{bar}</span>\n"
        f"<span font_desc='JetBrainsMono Nerd Font 1px'> </span>\n"
        f"<span font_desc='JetBrainsMono Nerd Font Bold 10px'>RAM {used / 1048576:.1f}G</span>")
cls = "critical" if ratio >= 0.9 else "warning" if ratio >= 0.75 else ""
print(json.dumps({
    "text": text,
    "class": cls,
    "tooltip": f"{used / 1048576:.1f}G / {total / 1048576:.1f}G ({ratio * 100:.0f}%)",
}))
