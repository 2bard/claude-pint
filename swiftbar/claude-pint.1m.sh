#!/bin/bash
# <xbar.title>Claude Pint</xbar.title>
# <xbar.desc>Your Claude 5-hour usage limit as a pint of beer going down.</xbar.desc>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
#
# Reads the rate-limit data that statusline/statusline-usage.sh caches each
# time Claude Code gets a response. Set CLAUDE_PINT_SHOW_PERCENT=1 to show the
# number next to the glass.

JQ=/usr/bin/jq
self=$(readlink -f "$0")
repo=$(cd "$(dirname "$self")/.." && pwd)
cache="${CLAUDE_PINT_CACHE:-$HOME/.claude/usage-cache.json}"
show_percent="${CLAUDE_PINT_SHOW_PERCENT:-0}"
now=$(date +%s)

case "${OS_APPEARANCE:-}" in
  Dark) theme=dark ;;
  Light) theme=light ;;
  *) if defaults read -g AppleInterfaceStyle 2>/dev/null | grep -q Dark; then theme=dark; else theme=light; fi ;;
esac

# title LEVEL TEXT: print the menu bar line with the pint at LEVEL percent.
title() {
  local icon text="$2"
  icon=$(printf '%s/icons/%s/pint-%03d.png' "$repo" "$theme" "$1")
  if [ -f "$icon" ]; then
    echo "${text} | image=$(base64 -i "$icon") width=12 height=18"
  else
    echo "🍺 ${text:-$1%}"
  fi
}

if [ ! -f "$cache" ]; then
  title 100 "?"
  echo "---"
  echo "No data yet: send a message in Claude Code"
  exit 0
fi

used=$($JQ -r '.five_hour.used_percentage // empty' "$cache")
resets=$($JQ -r '.five_hour.resets_at // empty' "$cache")
updated=$($JQ -r '.updated_at // empty' "$cache")

if [ -z "$used" ] || { [ -n "$resets" ] && [ "$now" -ge "$resets" ]; }; then
  [ "$show_percent" = 1 ] && text="100%" || text=""
  title 100 "$text"
  echo "---"
  echo "Fresh pint: full 5-hour limit available"
else
  left=$(awk -v u="$used" 'BEGIN { l = int(100 - u + 0.5); if (l < 0) l = 0; if (l > 100) l = 100; print l }')
  [ "$show_percent" = 1 ] && text="${left}%" || text=""
  title "$left" "$text"
  echo "---"
  echo "5-hour limit: ${left}% left (${used}% used)"
  mins=$(( (resets - now) / 60 ))
  echo "Next pint at $(date -r "$resets" +%H:%M) (in $((mins / 60))h $((mins % 60))m)"
  [ "$left" -le 10 ] && echo "Last orders! | color=#ff9f0a"
fi
[ -n "$updated" ] && echo "Last updated $(date -r "$updated" '+%H:%M') | color=gray"
echo "Refresh | refresh=true"
