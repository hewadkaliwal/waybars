#!/usr/bin/env bash
# Left click: swap the bar between black-on-white and white-on-black.
# Right click (or `theme-toggle.sh --set [hex]`): set the bar background to any
# hex colour and pick black/white text to suit it.
#
# Why this doesn't glitch:
#   * Waybar is never killed or restarted (that is what causes the flash).
#   * Only the three @define-color lines in style.css change, and they have the same
#     byte length in every mode, so the file is overwritten in place in a single write.
#   * The live bar gets SIGUSR2 to re-read the CSS; reload_style_on_change does
#     not fire through the config.json/style.css symlinks here.
set -euo pipefail

css="$(dirname "$(readlink -f "$0")")/../style.css"

# black or white, whichever reads on $1
ink_for() {
  local h="${1#\#}" r g b
  r=$((16#${h:0:2})); g=$((16#${h:2:2})); b=$((16#${h:4:2}))
  if (( (r * 299 + g * 587 + b * 114) / 1000 > 128 )); then echo "#000000"; else echo "#ffffff"; fi
}

# Ghost / cutline-clean never paints @bg: its visible colour is @fg. Colour
# changes set the foreground and keep the background transparent.
text_only=0
if ! sed -e 's:/\*.*\*/::g' -e '/@define-color/d' "$css" | grep -q '@bg'; then
  text_only=1
fi

if [[ "${1:-}" == "--set" ]]; then
  hex="${2:-}"
  if [[ "${hex,,}" == "transparent" ]]; then
    # See-through bar: the text, the workspace edge and the 1px bottom line are
    # all @fg, so an optional third arg repaints every one of them. Omitted =
    # keep the current ink, so the plain Transparent button still just drops bg.
    bg="alpha(#000000,0)"   # literal rgba(0,0,0,0) renders black in GTK3 gradients
    fg="${3:-}"
    if [[ "${fg,,}" =~ ^#?[0-9a-f]{6}$ ]]; then
      fg="${fg#\#}"; fg="#${fg,,}"
    else
      fg=$(grep -m1 -oP '@define-color fg\s+\K#[0-9a-fA-F]{6}' "$css" || true)
      fg="${fg:-#ffffff}"
    fi
    ink=$(ink_for "$fg")
  else
    if [[ -n "$hex" ]]; then
      hex="${hex#\#}"
      [[ "${hex,,}" =~ ^[0-9a-f]{6}$ ]] || { echo "expected 6 hex digits, got '$2'" >&2; exit 2; }
    else
      # the hex prompt follows the wallpaper accent, like every other rofi surface
      accent=$(grep -m1 -oP 'accent:\s+\K#[0-9a-fA-F]{6}' "$HOME/.config/rofi/colors/matugen.rasi" 2>/dev/null || true)
      accent="${accent:-#FF9030}"
      filter=""
      while :; do
        args=(-dmenu -l 0 -p '' -theme-str "window { width: 320px; background-color: #22272C; border-radius: 12px; padding: 10px 14px; } textbox-prompt-colon { enabled: false; } entry { text-color: $accent; placeholder: \"hex, e.g. 1e1e2e\"; placeholder-color: #8A9199; }")
        [[ -n "$filter" ]] && args+=(-filter "$filter")
        hex=$(rofi "${args[@]}" | tr -d '[:space:]') || exit 0
        hex="${hex#\#}"
        [[ -z "$hex" ]] && exit 0                 # Esc / no text
        [[ "${hex,,}" =~ ^[0-9a-f]{6}$ ]] && break  # bad input: ask again, prefilled
        filter="$hex"
        hex=""
      done
    fi
    if (( text_only )); then
      bg="alpha(#000000,0)"
      fg="#${hex,,}"
      ink=$(ink_for "$fg")
    else
      bg="#${hex,,}"
      fg=$(ink_for "#${hex}")
      ink="$bg"      # ink is the colour drawn on a @fg surface; opaque bg == bg
    fi
  fi
else
  if (( text_only )); then
    cur=$(grep -m1 -oP '@define-color fg\s+\K#[0-9a-fA-F]{6}' "$css" || true)
    if [[ "${cur,,}" == "#000000" ]]; then fg="#ffffff"; else fg="#000000"; fi
    bg="alpha(#000000,0)"
    ink=$(ink_for "$fg")
  else
    cur=$(grep -m1 -oP '@define-color bg\s+\K#[0-9a-fA-F]{6}' "$css" || true)
    if [[ "${cur,,}" == "#000000" ]]; then
      bg="#ffffff"; fg="#000000"
    else
      bg="#000000"; fg="#ffffff"
    fi
    ink="$bg"
  fi
fi

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT

# The three values are padded to one width so every mode writes the same number
# of bytes: switching to/from transparent then keeps the in-place dd write below.
awk -v bg="$bg" -v fg="$fg" -v ink="$ink" '
  /THEME-START/ { print; printf "@define-color bg  %-16s;\n", bg; printf "@define-color fg  %-16s;\n", fg; printf "@define-color ink %-16s;\n", ink; skip = 1; next }
  /THEME-END/   { skip = 0 }
  !skip         { print }
' "$css" > "$tmp"

if [[ $(stat -c%s "$tmp") -eq $(stat -c%s "$css") ]]; then
  dd if="$tmp" of="$css" bs=1M conv=notrunc status=none   # in place, no truncation
else
  cat "$tmp" > "$css"
fi

# Reload the live bar's CSS without restarting it; leave preview overlays alone.
for pid in $(pgrep -x waybar 2>/dev/null || true); do
  if tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -Fq "preview-config.json"; then
    continue
  fi
  kill -USR2 "$pid" 2>/dev/null || true
done
