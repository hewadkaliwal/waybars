#!/usr/bin/env bash
# Restart Waybar with the glass theme in this folder.

pkill -x waybar 2>/dev/null || true
sleep 0.3

waybar >/dev/null 2>&1 &
