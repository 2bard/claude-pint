# Claude Pint

A macOS menu bar item that shows how much of your Claude 5-hour usage limit is
left as a pint of British beer: full when the window resets, going down as you
use it, with foam lacing left on the glass.

## How it works

Anthropic has no public API for the subscription 5-hour limit, but Claude Code
passes it to your status line command (`rate_limits.five_hour`, Pro/Max plans).

1. `statusline/statusline-usage.sh` is Claude Code's status line. It saves the
   rate-limit data to `~/.claude/usage-cache.json` and prints `5h: 77% left`.
2. `swiftbar/claude-pint.1m.sh` is a [SwiftBar](https://github.com/swiftbar/SwiftBar)
   plugin that reads the cache every minute and shows the matching pint icon.
3. `tools/render_icons.py` draws the 101 fill levels for light and dark menu
   bars (stdlib Python, no dependencies). Run it with `--preview out.png` to
   see a contact sheet after tweaking the design.

## Install

```sh
brew install --cask swiftbar
./install.sh
open -a SwiftBar   # choose ~/SwiftBarPlugins as the plugin folder on first run
```

Make sure `~/.claude/settings.json` contains:

```json
"statusLine": { "type": "command", "command": "~/.claude/statusline-usage.sh" }
```

Then send a message in Claude Code to fill the first pint.

## Limits

- It only updates when Claude Code gets a response. Usage on claude.ai or the
  desktop app counts against the same limit but shows up on your next Claude
  Code message.
- `rate_limits` is a documented status line field, not a stable public API.

## Options

Set in SwiftBar's plugin environment or your shell:

- `CLAUDE_PINT_SHOW_PERCENT=1` shows the number next to the glass.
- `CLAUDE_PINT_CACHE=/path` changes the cache file location.
