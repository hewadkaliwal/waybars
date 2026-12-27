#!/usr/bin/env python3
"""Workspace state for the Tactical Waybar profile (event-driven)."""
import json
import os
import select
import shutil
import socket
import subprocess
import sys
import time

from glyph_center import HAIR, centre_cell, centre_hair

SLOTS = range(1, 11)
SIGNAL = "-RTMIN+7"
DEBOUNCE = 0.04
RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
OUT = os.path.join(RUNTIME, "waybar-tactical-ws")

EVENTS = {
    "workspace", "workspacev2", "focusedmon", "focusedmonv2",
    "activewindow", "activewindowv2",
    "openwindow", "closewindow", "movewindow", "movewindowv2",
    "createworkspace", "createworkspacev2", "destroyworkspace", "destroyworkspacev2",
    "moveworkspace", "moveworkspacev2",
    "monitoradded", "monitoraddedv2", "monitorremoved", "monitorremovedv2",
    "windowtitle", "windowtitlev2", "urgent",
}

ICONS = [
    ("firefox", "\uf269"), ("librewolf", "\uf269"), ("zen", "\uf269"),
    ("chrom", "\uf268"), ("brave", "\uf268"), ("edge", "\uf282"),
    ("kitty", "\uf120"), ("alacritty", "\uf120"), ("foot", "\uf120"),
    ("wezterm", "\uf120"), ("ghostty", "\uf120"), ("konsole", "\uf120"),
    ("terminal", "\uf120"),
    ("obsidian", "\ue6bb"), ("codium", "\ue70c"), ("code", "\ue70c"),
    ("zed", "\uf121"), ("nvim", "\ue62b"), ("vim", "\ue62b"),
    ("discord", "\uf1ff"), ("vesktop", "\uf1ff"), ("telegram", "\uf2c6"),
    ("spotify", "\uf001"), ("music", "\uf001"), ("audacity", "\uf001"),
    ("thunar", "\uf07b"), ("nautilus", "\uf07b"), ("dolphin", "\uf07b"),
    ("nemo", "\uf07b"), ("filemanager", "\uf07b"),
    ("imv", "\uf03e"), ("feh", "\uf03e"), ("eog", "\uf03e"), ("gimp", "\uf338"),
    ("settings", "\uf013"), ("btop", "\uf0e4"), ("htop", "\uf0e4"),
]
DEFAULT_ICON = "\uf2d0"

CMD_SOCK = EVT_SOCK = None


def find_sockets():
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not sig:
        sys.exit("HYPRLAND_INSTANCE_SIGNATURE is not set")
    for base in (os.path.join(RUNTIME, "hypr", sig), os.path.join("/tmp/hypr", sig)):
        if os.path.exists(os.path.join(base, ".socket2.sock")):
            return os.path.join(base, ".socket.sock"), os.path.join(base, ".socket2.sock")
    sys.exit("Could not find Hyprland sockets")


def hypr(cmd):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.connect(CMD_SOCK)
        s.sendall(cmd.encode())
        chunks = []
        while True:
            data = s.recv(65536)
            if not data:
                break
            chunks.append(data)
    finally:
        s.close()
    raw = b"".join(chunks).strip()
    return json.loads(raw) if raw else {}


def esc(text):
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def icon_for(client):
    cls = (client.get("class") or client.get("initialClass") or "").lower()
    for key, glyph in ICONS:
        if key in cls:
            return glyph
    return DEFAULT_ICON


def compute():
    workspaces = {w["id"]: w for w in hypr("j/workspaces")}
    monitors = hypr("j/monitors") or []
    clients = [c for c in hypr("j/clients") if c.get("mapped", True)]
    per_ws = {}
    for c in clients:
        wid = c.get("workspace", {}).get("id", 0)
        if wid >= 1:
            per_ws.setdefault(wid, []).append(c)

    states = {}
    for mon in monitors:
        mon_name = mon.get("name")
        if not mon_name:
            continue
        active_id = (mon.get("activeWorkspace") or {}).get("id")
        state = {}
        for n in SLOTS:
            apps = per_ws.get(n, [])
            apps.sort(key=lambda c: c.get("focusHistoryID", 999))
            ws_monitor = workspaces.get(n, {}).get("monitor")
            if n == active_id:
                num = f"<span font_desc='JetBrainsMono Nerd Font Bold 17px'>0{n}</span>"
                badges = []
                for c in apps[:4]:
                    glyph = icon_for(c)
                    badges.append(
                        f"<span font_desc='JetBrainsMono Nerd Font Bold 12px'>{glyph}</span>"
                        + HAIR * centre_hair(glyph, 12, "Bold"))
                parts = [num] + badges
                text = "  ".join(parts)
                names = sorted({(c.get("class") or "?") for c in apps})
                tip = f"Workspace {n}" + (f" — {len(apps)} app{'s' if len(apps) > 1 else ''}: " + ", ".join(names) if apps else " — empty")
                state[n] = json.dumps({"text": text, "class": ["active"], "tooltip": esc(tip)})
            elif apps and ws_monitor == mon_name:
                glyph = icon_for(apps[0])
                lead, trail = centre_cell(glyph, 17, 36)
                text = (f"<span font_desc='JetBrainsMono Nerd Font 8px' alpha='70%'>0{n}</span>\n"
                        + HAIR * lead
                        + f"<span font_desc='JetBrainsMono Nerd Font 17px'>{glyph}</span>"
                        + HAIR * trail)
                names = sorted({(c.get("class") or "?") for c in apps})
                tip = f"Workspace {n} — {len(apps)} app{'s' if len(apps) > 1 else ''}: " + ", ".join(names)
                state[n] = json.dumps({"text": text, "class": ["occupied"], "tooltip": esc(tip)})
            else:
                state[n] = ""      # empty file -> Waybar hides unused workspace
        states[mon_name] = state
    return states


def write_atomic(path, content):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(content)
    os.replace(tmp, path)


last_state = {}


def refresh(force=False):
    global last_state
    try:
        states = compute()
    except Exception as exc:
        print("refresh failed:", exc, file=sys.stderr)
        return
    changed = False
    for mon_name, state in states.items():
        out_dir = os.path.join(OUT, mon_name)
        os.makedirs(out_dir, exist_ok=True)
        prev = last_state.get(mon_name, {})
        for n, content in state.items():
            if force or prev.get(n) != content:
                write_atomic(os.path.join(out_dir, f"{n}.json"), content)
                changed = True
        last_state[mon_name] = state
    for entry in os.listdir(OUT):
        path = os.path.join(OUT, entry)
        if os.path.isdir(path) and entry not in states:
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.isfile(path) and entry.endswith(".json"):
            try:
                os.remove(path)       # legacy single-output files
            except OSError:
                pass
    if changed and not force:
        subprocess.run(["pkill", SIGNAL, "-x", "waybar"], check=False)


def event_name(line):
    return line.split(">>", 1)[0]


def main():
    global CMD_SOCK, EVT_SOCK
    CMD_SOCK, EVT_SOCK = find_sockets()
    os.makedirs(OUT, exist_ok=True)
    refresh(force=True)
    while True:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            s.connect(EVT_SOCK)
        except OSError:
            time.sleep(1)
            continue
        buf = b""
        while True:
            data = s.recv(8192)
            if not data:
                break
            buf += data
            dirty = False
            while True:
                lines = buf.split(b"\n")
                buf = lines.pop()
                for line in lines:
                    if event_name(line.decode(errors="ignore")) in EVENTS:
                        dirty = True
                if not select.select([s], [], [], DEBOUNCE if dirty else 0)[0]:
                    break
                more = s.recv(8192)
                if not more:
                    break
                buf += more
            if dirty:
                refresh()
        s.close()
        time.sleep(1)


if __name__ == "__main__":
    main()
