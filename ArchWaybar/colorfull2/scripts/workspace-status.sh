#!/usr/bin/env bash
# Read the precomputed workspace state written by workspace-events.py, so all
# modules update in the same frame. Falls back to a live query if no cache.
set -euo pipefail

workspace_id="${1:?workspace id required}"
cache="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/waybar-workspace-cache.json"

if [[ -r "$cache" ]] && command -v jq >/dev/null 2>&1; then
    result="$(jq -c --argjson i "$workspace_id" '.[$i - 1]' "$cache" 2>/dev/null || true)"
    if [[ -n "$result" && "$result" != "null" ]]; then
        printf '%s\n' "$result"
        exit 0
    fi
fi

# Fallback: original live query.
active="$(hyprctl -j activeworkspace 2>/dev/null | jq -r '.id // -1')"
count="$(hyprctl -j clients 2>/dev/null | jq --argjson ws "$workspace_id" '[.[] | select(.workspace.id == $ws)] | length')"
if [[ "$active" == "$workspace_id" && "$count" =~ ^[1-9][0-9]*$ ]]; then
    exec python3 "$HOME/.config/waybar/scripts/workspace-icon.py" "$workspace_id"
fi
if [[ "$active" == "$workspace_id" ]]; then
    printf '{"text":"%s","class":"active-empty","tooltip":"Workspace %s (empty)"}\n' "$workspace_id" "$workspace_id"
elif [[ "$count" =~ ^[1-9][0-9]*$ ]] || (( workspace_id <= 4 )); then
    printf '{"text":"%s","class":"inactive","tooltip":"Workspace %s"}\n' "$workspace_id" "$workspace_id"
else
    printf '{"text":"","class":"empty","tooltip":"Workspace %s (empty)"}\n' "$workspace_id"
fi
