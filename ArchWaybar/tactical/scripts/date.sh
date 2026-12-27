#!/usr/bin/env bash
day=$(date '+%^A %d')
month=$(date '+%^B %Y')
text="<span font_desc='JetBrainsMono Nerd Font Bold 12px'>${day}</span>  <span font_desc='JetBrainsMono Nerd Font Bold 10px'>▼</span>\n<span font_desc='JetBrainsMono Nerd Font Bold 10px'>${month}</span>"
printf '{"text":"%s"}\n' "$text"
