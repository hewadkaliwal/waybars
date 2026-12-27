#!/usr/bin/env python3
import json, os, pathlib

BARS = "▁▂▃▄▅▆▇█"
stat = pathlib.Path("/proc/stat")
state_path = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "waybar-cpu-meter.json"

def snap():
    out = {}
    for line in stat.read_text().splitlines():
        if line.startswith("cpu") and line[3:4].isdigit():
            f = [int(x) for x in line.split()[1:]]
            idle = f[3] + (f[4] if len(f) > 4 else 0)
            out[line.split()[0]] = (sum(f), idle)
    return out

cur = snap()
try:
    prev = {k: tuple(v) for k, v in json.loads(state_path.read_text()).items()}
except Exception:
    prev = {}

bars = []
total_usage, cores = 0, 0
for name in sorted(cur, key=lambda n: int(n[3:]))[:6]:
    tot, idle = cur[name]
    if name in prev:
        dt = tot - prev[name][0]
        di = idle - prev[name][1]
        use = 100.0 * (dt - di) / dt if dt > 0 else 0.0
    else:
        use = 100.0 * (tot - idle) / tot if tot > 0 else 0.0
    use = max(0.0, min(100.0, use))
    ch = BARS[min(len(BARS) - 1, int(use * len(BARS) / 100))]
    bars.append(f"<span background='#2a2b30'>{ch}</span>")
    total_usage += use
    cores += 1
try:
    state_path.write_text(json.dumps(cur))
except Exception:
    pass

usage = round(total_usage / cores) if cores else 0
cls = "critical" if usage >= 90 else "warning" if usage >= 70 else ""
text = (f"<span font_desc='JetBrainsMono Nerd Font Bold 13px'>{' '.join(bars)}</span>\n"
        f"<span font_desc='JetBrainsMono Nerd Font 1px'> </span>\n"
        f"<span font_desc='JetBrainsMono Nerd Font Bold 10px'>CPU {usage}%</span>")
print(json.dumps({"text": text, "tooltip": f"CPU {usage}%", "class": cls}))
