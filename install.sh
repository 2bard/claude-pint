#!/bin/bash
# Render the icons and link the scripts into place. Safe to re-run.
set -euo pipefail

repo=$(cd "$(dirname "$0")" && pwd)
plugins=$(defaults read com.ameba.SwiftBar PluginDirectory 2>/dev/null || echo "$HOME/SwiftBarPlugins")

python3 "$repo/tools/render_icons.py" "$repo/icons"
chmod +x "$repo/statusline/statusline-usage.sh" "$repo/swiftbar/claude-pint.1m.sh"

mkdir -p "$HOME/.claude" "$plugins"
ln -sf "$repo/statusline/statusline-usage.sh" "$HOME/.claude/statusline-usage.sh"
ln -sf "$repo/swiftbar/claude-pint.1m.sh" "$plugins/claude-pint.1m.sh"
rm -f "$plugins/claude-5h.1m.sh"  # earlier text-only version

echo "Linked status line -> ~/.claude/statusline-usage.sh"
echo "Linked plugin      -> $plugins/claude-pint.1m.sh"
if ! grep -q statusline-usage.sh "$HOME/.claude/settings.json" 2>/dev/null; then
  echo
  echo "Add this to ~/.claude/settings.json:"
  echo '  "statusLine": { "type": "command", "command": "~/.claude/statusline-usage.sh" }'
fi
