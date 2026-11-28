#!/bin/bash
# <xbar.title>Claude Pint</xbar.title>
# <xbar.desc>Your Claude 5-hour usage limit as a drink (or smoke) going down.</xbar.desc>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
#
# Reads the rate-limit data that statusline/statusline-usage.sh caches each
# time Claude Code gets a response. The style and whether to show the
# percentage are picked from the menu; CLAUDE_PINT_STYLE and
# CLAUDE_PINT_SHOW_PERCENT=0/1 override them.

JQ=/usr/bin/jq
self=$(readlink -f "$0")
repo=$(cd "$(dirname "$self")/.." && pwd)
cache="${CLAUDE_PINT_CACHE:-$HOME/.claude/usage-cache.json}"
conf="$HOME/.config/claude-pint"
style_file="$conf/style"
percent_file="$conf/show-percent"
styles="pint stout spirit coffee tea cig herb"
now=$(date +%s)

case "${1:-}" in
  set-style)
    mkdir -p "$conf"; echo "$2" > "$style_file"; exit 0 ;;
  toggle-percent)
    mkdir -p "$conf"
    [ "$(cat "$percent_file" 2>/dev/null)" = 1 ] && echo 0 > "$percent_file" || echo 1 > "$percent_file"
    exit 0 ;;
esac

show_percent="${CLAUDE_PINT_SHOW_PERCENT:-$(cat "$percent_file" 2>/dev/null)}"
[ "$show_percent" = 1 ] || show_percent=0

style="${CLAUDE_PINT_STYLE:-$(cat "$style_file" 2>/dev/null)}"
[ -d "$repo/icons/${style:-none}" ] || style=pint

case "$style" in
  pint)   next="Next pint at";      fresh="Fresh pint";  low="Last orders!" ;;
  stout)  next="Next pint at";      fresh="Fresh pint";  low="Last orders!" ;;
  spirit) next="Next round at";     fresh="Fresh round"; low="Last orders!" ;;
  coffee) next="Fresh pot at";      fresh="Fresh pot";   low="Last drop!" ;;
  tea)    next="Kettle's on at";    fresh="Fresh brew";  low="Last sip!" ;;
  cig)    next="Next one at";       fresh="Fresh one";   low="Last drag!" ;;
  herb)   next="Next one at";       fresh="Fresh one";   low="Last drag!" ;;
esac

case "${OS_APPEARANCE:-}" in
  Dark) theme=dark ;;
  Light) theme=light ;;
  *) if defaults read -g AppleInterfaceStyle 2>/dev/null | grep -q Dark; then theme=dark; else theme=light; fi ;;
esac

# title LEVEL TEXT: print the menu bar line with the icon at LEVEL percent.
title() {
  local icon w h text="$2"
  icon=$(printf '%s/icons/%s/%s/%03d.png' "$repo" "$style" "$theme" "$1")
  read -r w h < "$repo/icons/$style/size" 2>/dev/null
  if [ -f "$icon" ]; then
    echo "${text} | image=$(base64 -i "$icon") width=${w:-12} height=${h:-18}"
  else
    echo "🍺 ${text:-$1%}"
  fi
}

options_menu() {
  echo "Style"
  local s name checked
  for s in $styles; do
    name="$(tr '[:lower:]' '[:upper:]' <<< "${s:0:1}")${s:1}"
    checked=false; [ "$s" = "$style" ] && checked=true
    echo "--$name | bash=$self param1=set-style param2=$s terminal=false refresh=true checked=$checked"
  done
  checked=false; [ "$show_percent" = 1 ] && checked=true
  echo "Show percentage | bash=$self param1=toggle-percent terminal=false refresh=true checked=$checked"
}

if [ ! -f "$cache" ]; then
  title 100 "?"
  echo "---"
  echo "No data yet: send a message in Claude Code"
  echo "---"
  options_menu
  exit 0
fi

used=$($JQ -r '.five_hour.used_percentage // empty' "$cache")
resets=$($JQ -r '.five_hour.resets_at // empty' "$cache")
updated=$($JQ -r '.updated_at // empty' "$cache")

if [ -z "$used" ] || { [ -n "$resets" ] && [ "$now" -ge "$resets" ]; }; then
  [ "$show_percent" = 1 ] && text="100%" || text=""
  title 100 "$text"
  echo "---"
  echo "$fresh: full 5-hour limit available"
else
  left=$(awk -v u="$used" 'BEGIN { l = int(100 - u + 0.5); if (l < 0) l = 0; if (l > 100) l = 100; print l }')
  [ "$show_percent" = 1 ] && text="${left}%" || text=""
  title "$left" "$text"
  echo "---"
  echo "5-hour limit: ${left}% left (${used}% used)"
  mins=$(( (resets - now) / 60 ))
  echo "$next $(date -r "$resets" +%H:%M) (in $((mins / 60))h $((mins % 60))m)"
  [ "$left" -le 10 ] && echo "$low | color=#ff9f0a"
fi
[ -n "$updated" ] && echo "Last updated $(date -r "$updated" '+%H:%M') | color=gray"
echo "---"
options_menu
echo "Refresh | refresh=true"
