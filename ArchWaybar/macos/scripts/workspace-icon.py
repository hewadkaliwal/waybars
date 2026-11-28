#!/usr/bin/env python3
"""Print the Nerd Font icon of the focused window on a workspace, as Waybar JSON."""

import json
import re
import subprocess
import sys

# Order matters: the first matching pattern wins.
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


def main() -> None:
    workspace_id = int(sys.argv[1])

    try:
        clients = json.loads(subprocess.check_output(["hyprctl", "-j", "clients"]))
    except (subprocess.CalledProcessError, FileNotFoundError):
        print(json.dumps({"text": "", "class": "empty"}))
        return

    on_workspace = [
        c for c in clients
        if c.get("workspace", {}).get("id") == workspace_id
    ]
    if not on_workspace:
        print(json.dumps({"text": "", "class": "empty"}))
        return

    # focusHistoryID 0 is the focused window; lower is more recent.
    window = min(on_workspace, key=lambda c: c.get("focusHistoryID", 9999))
    window_class = (window.get("class") or window.get("initialClass") or "").lower()

    icon = "\uf2d0"  # generic window icon
    for pattern, candidate in ICON_MAP:
        if re.search(pattern, window_class):
            icon = candidate
            break

    print(json.dumps({
        "text": icon,
        "class": "active",
        "tooltip": window.get("title") or f"Workspace {workspace_id}",
        "alt": window_class,
    }))


if __name__ == "__main__":
    main()
