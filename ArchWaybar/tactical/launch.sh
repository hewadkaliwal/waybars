#!/usr/bin/env bash
# Start (or restart) the CUTLINE bar.
# Hyprland: exec-once = ~/.config/waybar/launch.sh
dir="$(dirname "$(readlink -f "$0")")"
export PATH="$HOME/.local/bin:$PATH"

pkill -x waybar 2>/dev/null || true
pkill -f "$dir/scripts/ws-daemon.py" 2>/dev/null || true
pkill -f "$dir/scripts/tactical-ws-daemon.py" 2>/dev/null || true
sleep 0.2

# daemons first, so the workspace files exist when Waybar starts
python3 "$dir/scripts/ws-daemon.py" &
python3 "$dir/scripts/tactical-ws-daemon.py" &
sleep 0.3

exec waybar -c "$dir/config.json" -s "$dir/style.css"
