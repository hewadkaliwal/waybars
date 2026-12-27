#!/usr/bin/env python3
"""
Workspace state for the CUTLINE Waybar.

Listens to Hyprland's event socket (no polling) and keeps one small file per
workspace and output in $XDG_RUNTIME_DIR/waybar-ws/<output>/<n>.json. Waybar's
custom/wsN modules `cat` their output's file (via WAYBAR_OUTPUT_NAME) when they
receive SIGRTMIN+8.

  focused workspace   -> icon of the focused app (number if the workspace is empty)
  has apps, unfocused -> the workspace number
  no apps             -> empty file, so Waybar hides the slot

Files are only rewritten (and Waybar only signalled) when something visible
actually changed, so title changes etc. cost nothing.
"""
import json
import os
import re
import select
import shutil
import socket
import subprocess
import sys
import time

SLOTS = range(1, 11)
SIGNAL = "-RTMIN+8"          # must match "signal": 8 in config.json
DEBOUNCE = 0.04              # seconds; merges bursts of events into one refresh

RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
OUT = os.path.join(RUNTIME, "waybar-ws")

EVENTS = {
    "workspace", "workspacev2", "focusedmon", "focusedmonv2",
    "activewindow", "activewindowv2",
    "openwindow", "closewindow", "movewindow", "movewindowv2",
    "createworkspace", "createworkspacev2", "destroyworkspace", "destroyworkspacev2",
    "moveworkspace", "moveworkspacev2",
    "monitoradded", "monitoraddedv2", "monitorremoved", "monitorremovedv2",
}

# Pango centres a string's advance box, but a glyph's ink sits 0.5..5 px away
# from that centre (varies per glyph), so one CSS shift cannot centre them all.
# Measure every glyph and pad it with hair spaces (U+200A) until the ink
# itself is dead centre. ICON_PX is read from the active profile's .active
# CSS rule so each theme's icon size matches what Waybar renders.
def _active_icon_px(default=19):
    style = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "style.css")
    try:
        with open(style, encoding="utf-8") as f:
            css = f.read()
        m = re.search(r"\.active[^{}]*\{[^{}]*?font-size:\s*(\d+)px", css)
        return int(m.group(1)) if m else default
    except OSError:
        return default

ICON_PX = _active_icon_px()        # must match font-size in the .active CSS rule
CSS_SHIFT = 3                      # .active has padding-right: 6px -> 3px left
FONT = "JetBrainsMono Nerd Font Bold"

try:
    import gi

    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    import cairo
    from gi.repository import Pango, PangoCairo

    _layout = PangoCairo.create_layout(
        cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1)))
    _desc = Pango.FontDescription(FONT)
    _desc.set_absolute_size(ICON_PX * Pango.SCALE)
    _layout.set_font_description(_desc)

    def centre(glyph):
        """Pad a glyph with hair spaces so its ink, not its advance box, is centred."""
        _layout.set_text(glyph, -1)
        ink, box = _layout.get_extents()
        off = (ink.x + ink.width / 2 - box.x - box.width / 2) / Pango.SCALE
        n = round(2 * (CSS_SHIFT - off))
        hair = "\u200a" * abs(n)
        return glyph + hair if n < 0 else hair + glyph

except Exception as exc:                     # no Pango: plain glyphs, uncentred
    print("icon centring off:", exc, file=sys.stderr)

    def centre(glyph):
        return glyph


# window class (substring, lowercase) -> Nerd Font glyph. First match wins.
ICONS = [
    # browsers - only firefox, chrome, edge and opera ship their own logo glyph
    ("firefox", "\uf269"), ("librewolf", "\uf269"), ("floorp", "\uf269"),
    ("waterfox", "\uf269"), ("zen", "\uf269"), ("torbrowser", "\uf371"), ("tor browser", "\uf371"),
    ("chrom", "\uf268"), ("brave", "\uf268"), ("vivaldi", "\uf268"), ("ungoogled", "\uf268"),
    ("edge", "\uf282"), ("opera", "\uf26a"),
    # terminals
    ("kitty", "\uf120"), ("alacritty", "\uf120"), ("foot", "\uf120"), ("wezterm", "\uf120"),
    ("ghostty", "\uf120"), ("konsole", "\uf120"), ("terminal", "\uf120"),
    # notes, editors, IDEs (obsidian comes first: "obs" below would otherwise match it)
    ("obsidian", "\ue6bb"),
    ("codium", "\ue8da"), ("code", "\ue8da"), ("zed", "\uf121"),
    ("nvim", "\ue62b"), ("neovide", "\ue62b"), ("vim", "\ue62b"), ("emacs", "\ue632"),
    ("sublime", "\ue7aa"),
    ("androidstudio", "\ue71a"), ("intellij", "\ue7b5"), ("pycharm", "\ue877"),
    ("webstorm", "\ue8e4"), ("goland", "\ue7ef"), ("jetbrains", "\ue808"),
    # chat
    ("discord", "\uf1ff"), ("vesktop", "\uf1ff"), ("legcord", "\uf1ff"),
    ("slack", "\uf198"), ("telegram", "\uf2c6"), ("whatsapp", "\uf232"),
    ("signal", "\uf075"), ("element", "\uf075"),
    # music, video, games
    ("spotify", "\uf1bc"), ("steam", "\uf1b6"), ("mpv", "\uf36e"),
    ("vlc", "\U000f0381"), ("celluloid", "\U000f0381"),      # md-movie
    ("obs", "\uf03d"), ("kdenlive", "\uf33c"), ("audacity", "\uf001"),
    # office, mail, documents
    ("libreoffice", "\uf376"), ("onlyoffice", "\uf15c"), ("thunderbird", "\uf370"),
    ("zathura", "\uf1c1"), ("evince", "\uf1c1"), ("okular", "\uf1c1"),
    # files
    ("thunar", "\uf07c"), ("nautilus", "\uf07c"), ("dolphin", "\uf07c"),
    ("nemo", "\uf07c"), ("pcmanfm", "\uf07c"), ("yazi", "\uf07c"),
    ("ranger", "\uf07c"), ("filemanager", "\uf07c"),
    # images, graphics
    ("imv", "\uf03e"), ("feh", "\uf03e"), ("eog", "\uf03e"), ("loupe", "\uf03e"),
    ("sxiv", "\uf03e"), ("gwenview", "\uf03e"),
    ("gimp", "\uf338"), ("krita", "\uf33d"), ("inkscape", "\uf33b"),
    ("blender", "\uede1"), ("figma", "\ue7da"),
    # system
    ("hyprmod", "\uf359"), ("hyprland", "\uf359"),           # linux-hyprland
    ("pavucontrol", "\uf028"), ("blueman", "\uf293"),
    ("nm-connection", "\uf1eb"), ("nm-applet", "\uf1eb"), ("iwgtk", "\uf1eb"),
    ("settings", "\uf013"), ("lxappearance", "\uf1fc"), ("nwg-look", "\uf1fc"),
    ("rofi", "\uf002"), ("wofi", "\uf002"), ("calculator", "\uf1ec"),
    ("htop", "\uf0e4"), ("btop", "\uf0e4"), ("nvtop", "\uf0e4"),
]
DEFAULT_ICON = centre("\uf2d0")      # generic window
ICONS = [(key, centre(glyph)) for key, glyph in ICONS]


def icon_for(client):
    cls = (client.get("class") or client.get("initialClass") or "").lower()
    for key, glyph in ICONS:
        if key in cls:
            return glyph
    return DEFAULT_ICON


def find_sockets():
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not sig:
        sys.exit("HYPRLAND_INSTANCE_SIGNATURE is not set - start this from Hyprland.")
    for base in (os.path.join(RUNTIME, "hypr", sig), os.path.join("/tmp/hypr", sig)):
        if os.path.exists(os.path.join(base, ".socket2.sock")):
            return os.path.join(base, ".socket.sock"), os.path.join(base, ".socket2.sock")
    sys.exit("Could not find Hyprland sockets.")


CMD_SOCK = EVT_SOCK = None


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


def compute():
    """Return {monitor: {slot: file_content_string}} for every slot."""
    workspaces = {w["id"]: w for w in hypr("j/workspaces")}
    monitors = hypr("j/monitors") or []
    clients = [c for c in hypr("j/clients") if c.get("mapped", True)]
    try:
        focused = hypr("j/activewindow")
    except Exception:
        focused = {}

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
            ws_monitor = workspaces.get(n, {}).get("monitor")
            if n == active_id:
                if apps:
                    # the app to show: focused window, else the workspace's last focused one
                    pick = None
                    if focused and focused.get("workspace", {}).get("id") == n:
                        pick = focused
                    if pick is None:
                        last = workspaces.get(n, {}).get("lastwindow")
                        pick = next((c for c in apps if c["address"] == last), apps[0])
                    classes = ["active"] + (["multi"] if len(apps) > 1 else [])
                    names = sorted({(c.get("class") or "?") for c in apps})
                    tip = f"Workspace {n}  -  {len(apps)} app{'s' if len(apps) > 1 else ''}\n" + ", ".join(names)
                    text = icon_for(pick)
                else:
                    classes, tip, text = ["active", "empty"], f"Workspace {n}  -  empty", str(n)
            elif apps and ws_monitor == mon_name:
                names = sorted({(c.get("class") or "?") for c in apps})
                classes = ["occupied"]
                tip = f"Workspace {n}  -  {len(apps)} app{'s' if len(apps) > 1 else ''}\n" + ", ".join(names)
                text = str(n)
            else:
                state[n] = ""      # empty file -> Waybar hides the slot
                continue
            tip = tip.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            state[n] = json.dumps({"text": text, "class": classes, "tooltip": tip})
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
    except Exception as exc:                      # Hyprland mid-reload etc.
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
                break                      # Hyprland went away
            buf += data
            dirty = False
            # drain whatever else arrives within the debounce window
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
