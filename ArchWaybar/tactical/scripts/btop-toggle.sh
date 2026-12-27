#!/usr/bin/env bash
# Open or focus btop in a floating kitty window.
set -euo pipefail

addr=$(hyprctl clients -j | jq -r '[.[] | select(.class == "btop")][0].address // empty')
if [ -n "$addr" ]; then
  hyprctl dispatch 'hl.dsp.focus({ window = "class:btop" })' >/dev/null
  exit 0
fi

nohup setsid kitty --class btop --title btop -e btop </dev/null >/dev/null 2>&1 &
addr=""
for _ in $(seq 1 60); do
  addr=$(hyprctl clients -j | jq -r '.[] | select(.class == "btop") | .address' | head -n1)
  [ -n "$addr" ] && break
  sleep 0.05
done
[ -z "$addr" ] && exit 1

while [ "$(hyprctl activewindow -j | jq -r '.address')" != "$addr" ]; do
  hyprctl dispatch 'hl.dsp.focus({ window = "class:btop" })' >/dev/null
  sleep 0.05
done
hyprctl dispatch 'hl.dsp.window.float({ action = "toggle" })' >/dev/null
hyprctl dispatch 'hl.dsp.window.resize({ x = 1050, y = 640 })' >/dev/null
hyprctl dispatch 'hl.dsp.window.center()' >/dev/null
