#!/usr/bin/env bash
# monowaybar — click target for the left island.
#
# Put your real dropdown command here. The default opens the Hymission orb,
# which is the same menu as Super+R (see conf/programs.lua: menu).
# After a theme switch this file lives at ~/.config/waybar/scripts/dropdown.sh.
set -u

exec $HOME/.local/bin/hymission-hub-toggle
