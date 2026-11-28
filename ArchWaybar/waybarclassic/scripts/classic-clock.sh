#!/usr/bin/env bash
# One-line clock for the classic Waybar: 09:49  ·  Mon 16 Nov 26
# The 12/24-hour choice lives in the shared runtime state file so every bar
# and the clock dropdown agree on it.
set -euo pipefail

state_file="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/waybar-time-format"

if [[ -f "$state_file" && "$(<"$state_file")" == "24" ]]; then
    fmt='%H:%M'
else
    fmt='%I:%M'
fi

date "+${fmt}  ·  %a %d %b %y"
