# ArchWaybar

Every Waybar theme from my picker, with its config, stylesheet, scripts and
palette.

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

## Install the set

```bash
mkdir -p ~/.config/waybar/themes
for d in ArchWaybar/*/; do cp -r "$d" ~/.config/waybar/themes/; done
```

Then pick one with the theme picker (`waybar-theme --set "archglass waybar"`)
or copy it into the live config by hand:

```bash
theme="macos"

rm -f ~/.config/waybar/config ~/.config/waybar/config.jsonc \
      ~/.config/waybar/style.css ~/.config/waybar/theme.css

cp "ArchWaybar/$theme/config.jsonc" ~/.config/waybar/config.jsonc
cp "ArchWaybar/$theme/style.css"   ~/.config/waybar/style.css
[ -f "ArchWaybar/$theme/theme.css" ] && cp "ArchWaybar/$theme/theme.css" ~/.config/waybar/
[ -d "ArchWaybar/$theme/scripts" ] && cp -r "ArchWaybar/$theme/scripts" ~/.config/waybar/

pkill -x waybar; waybar &
```

Each folder ships a `colors.css` so it looks right on its own. On a rice with
matugen, the live `~/.config/waybar/colors.css` is the one that matters and is
regenerated from the wallpaper; the picker keeps that file in place when it
switches themes.

## What the modules need

- `python3` for the workspace icon/event scripts
- `playerctl` for the Spotify modules (macOS theme)
- `pamixer`/`pavucontrol`, `brightnessctl`, `networkmanager`, `wireplumber`
  for the usual right-side modules
- `nerd-fonts` for the icons

A few clicks call helper scripts from the full rice
(`macos-calendar-toggle`, `macos-control-center-toggle`,
`hymission-hub-toggle`, `wlogout/launch.sh`). If those are not installed the
click simply does nothing; the bar itself still runs.
