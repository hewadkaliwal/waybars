# ArchWaybar

Waybar themes from my Arch Linux + Hyprland rice. Each theme folder holds its
config, `style.css`, scripts and a `preview.png` of the bar.

## Current themes

| Folder | Picker name | Preview | Notes |
|---|---|---|---|
| `tactical` | Tactical | `tactical/preview.png` | Compact 46 px square-tile bar with workspace tiles, datetime, CPU/RAM/audio tiles and dropdown buttons |
| `blade` | Blade | `blade/preview.png` | Transparent 34 px bar with slanted cuts, `//` separators and accent parallelogram workspace |
| `cutline` | Slab | `cutline/preview.png` | 40 px CUTLINE bar with hanging workspace tab and 45° cut corners |
| `cutline-clean` | Ghost | `cutline-clean/preview.png` | Transparent text-only variant of CUTLINE |

## Earlier themes

| Folder | Theme |
|---|---|
| `archglass waybar` | Arch Glass — glass modules, workspace icons |
| `colorfull` | Colorfull — rotating workspace colours |
| `colorfull2` | Colorfull II |
| `macos` | macOS — glass modules, Spotify and calendar |
| `mono2` | Mono 2 — dropdown launchers |
| `mono3` | Mono 3 — compact |
| `monowaybar` | Mono |
| `waybarclassic` | Classic |

## Install

Copy all themes:

```bash
mkdir -p ~/.config/waybar/themes
for d in ArchWaybar/*/; do cp -r "$d" ~/.config/waybar/themes/; done
```

Use the current themes with their scripts (example: `tactical`):

```bash
theme="tactical"
cp -r "ArchWaybar/$theme" ~/.config/waybar/themes/
mkdir -p ~/.config/waybar/scripts
cp -r "ArchWaybar/$theme/scripts/." ~/.config/waybar/scripts/
cp "ArchWaybar/$theme/launch.sh" ~/.config/waybar/launch.sh
ln -sfn "themes/$theme/config.json" ~/.config/waybar/config.json
ln -sfn "themes/$theme/style.css" ~/.config/waybar/style.css
chmod +x ~/.config/waybar/launch.sh ~/.config/waybar/scripts/*.sh ~/.config/waybar/scripts/*.py
~/.config/waybar/launch.sh &
```

The current configs use `~/.config/waybar/scripts/...`, so copy the selected
theme's `scripts/` into `~/.config/waybar/scripts/` and launch with
`~/.config/waybar/launch.sh`. Theme styles carry their own accent colour; on a
Matugen rice the live `style.css` accent is updated in place.

## Requirements

- `waybar`, `hyprland` (`hyprctl`), `python3`, `jq`
- `JetBrainsMono Nerd Font` (or a Nerd Font fallback)
- `kitty` for `btop-toggle.sh`
- `playerctl` for the Spotify modules (macOS theme)
- `pamixer`/`pavucontrol`, `brightnessctl`, NetworkManager, WirePlumber for
  the standard right-side modules

Optional clicks call helpers from the full rice (`~/.local/bin/hymission-dropdown`,
`~/.config/wlogout/launch.sh`, `nm-connection-editor`); the bar still runs
without them.
