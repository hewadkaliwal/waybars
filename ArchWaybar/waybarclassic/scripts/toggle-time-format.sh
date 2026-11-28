#!/usr/bin/env bash

set -euo pipefail

state_file="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/waybar-time-format"

if [[ -f "$state_file" && "$(<"$state_file")" == "24" ]]; then
    printf '12\n' > "$state_file"
else
    printf '24\n' > "$state_file"
fi

pkill -RTMIN+9 -x waybar 2>/dev/null || true
