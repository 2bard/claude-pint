#!/bin/bash
# Claude Code status line: shows the 5-hour limit remaining and caches the
# rate-limit data for the SwiftBar menu bar widget.
input=$(cat)
cache="$HOME/.claude/usage-cache.json"

rl=$(echo "$input" | jq -c '.rate_limits // empty' 2>/dev/null)
if [ -n "$rl" ]; then
  tmp="$cache.tmp.$$"
  echo "$rl" | jq -c --argjson now "$(date +%s)" '. + {updated_at: $now}' > "$tmp" && mv "$tmp" "$cache"
fi

model=$(echo "$input" | jq -r '.model.display_name // empty')
used=$(echo "$input" | jq -r '.rate_limits.five_hour.used_percentage // empty')
if [ -n "$used" ]; then
  left=$(awk -v u="$used" 'BEGIN { printf "%d", 100 - u + 0.5 }')
  echo "$model · 5h: ${left}% left"
else
  echo "$model"
fi
