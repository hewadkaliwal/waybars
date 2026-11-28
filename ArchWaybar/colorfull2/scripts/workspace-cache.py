#!/usr/bin/env python3
"""Compute all workspace module states once, atomically, before Waybar refreshes.

Waybar re-execs every custom/workspace-N module on SIGRTMIN+8. Previously each
module ran its own hyprctl calls (~0.4s for ten modules), so a workspace switch
showed a half-updated bar. The watcher now writes this cache first; modules
just read their entry, so they all change in the same frame.
"""
import json
import os
import re
import subprocess

HOME = os.path.expanduser("~")
RUNTIME = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
CACHE = os.path.join(RUNTIME, "waybar-workspace-cache.json")

ICON_MAP = [
    (r"firefox|librewolf|floorp|zen|waterfox|tor-browser", "\uf269"),
    (r"google-chrome|chromium|brave|vivaldi|microsoft-edge|opera", "\uf268"),
    (r"kitty|alacritty|foot|wezterm|ghostty|konsole|gnome-terminal|xterm|tilix|terminator|tmux", "\uf120"),
    (r"code|vscodium|cursor|zed|jetbrains|sublime_text|android-studio", "\uf121"),
    (r"nautilus|thunar|dolphin|nemo|pcmanfm|yazi|ranger", "\uf07b"),
    (r"spotify", "\uf1bc"),
    (r"discord|vesktop|legcord|armcord|webcord", "\uf1ff"),
    (r"telegram", "\uf2c6"),
    (r"whatsapp|zapzap", "\uf232"),
    (r"slack", "\uf198"),
    (r"steam|lutris|heroic|gamescope", "\uf11b"),
    (r"mpv|vlc|celluloid|totem", "\uf008"),
    (r"obs|zoom|teams|jitsi", "\uf03d"),
    (r"obsidian|logseq|notion|gedit|kate|texteditor", "\uf44b"),
    (r"zathura|evince|okular|calibre", "\uf02d"),
    (r"imv|feh|loupe|eog|gwenview|swayimg", "\uf03e"),
    (r"gimp|krita|inkscape|blender", "\uf1fc"),
    (r"thunderbird|evolution|geary", "\uf0e0"),
    (r"libreoffice|onlyoffice", "\uf02d"),
    (r"pavucontrol|blueman|nm-connection-editor|nwg-look|qt.*settings", "\uf013"),
    (r"btop|htop|gnome-system-monitor", "\uf0ae"),
]


def hyprctl_json(command):
    try:
        return json.loads(subprocess.check_output(["hyprctl", "-j", command]))
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
        return None


def status_for(i, active, clients):
    on_workspace = [c for c in clients if c.get("workspace", {}).get("id") == i]

    if active == i and on_workspace:
        window = min(on_workspace, key=lambda c: c.get("focusHistoryID", 9999))
        window_class = (window.get("class") or window.get("initialClass") or "").lower()
        icon = "\uf2d0"
        for pattern, candidate in ICON_MAP:
            if re.search(pattern, window_class):
                icon = candidate
                break
        return {
            "text": icon,
            "class": "active",
            "tooltip": window.get("title") or f"Workspace {i}",
            "alt": window_class,
        }

    if active == i:
        return {"text": str(i), "class": "active-empty",
                "tooltip": f"Workspace {i} (empty)"}
    if on_workspace or i <= 4:
        return {"text": str(i), "class": "inactive",
                "tooltip": f"Workspace {i}"}
    return {"text": "", "class": "empty", "tooltip": f"Workspace {i} (empty)"}


def main():
    clients = hyprctl_json("clients") or []
    workspace = hyprctl_json("activeworkspace") or {}
    active = workspace.get("id", -1)
    statuses = [status_for(i, active, clients) for i in range(1, 11)]

    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(statuses, f, ensure_ascii=False)
    os.replace(tmp, CACHE)


if __name__ == "__main__":
    main()
