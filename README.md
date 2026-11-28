# Claude Pint

A macOS menu bar item that shows how much of your Claude 5-hour usage limit is
left as a pint of British beer: full when the window resets, going down as you
use it, with foam lacing left on the glass.

## Styles

Pick one from the menu's **Style** submenu (saved in `~/.config/claude-pint/style`):

| Style    | Looks like |
|----------|------------|
| `pint`   | Nonic pint of amber bitter with a cream head (default) |
| `stout`  | Tulip pint of stout: near-black, ruby glow, thick creamy head |
| `spirit` | Bottle of whisky with a stopper; the label on its right half hides that side of the level |
| `coffee` | Black coffee in a clear glass cup, steaming |
| `tea`    | Mug of milky builder's tea |
| `cig`    | Cigarette lying flat, burning down to the filter |
| `herb`   | Cone-shaped herb with a card roach, burning down |

## How it works

Anthropic has no public API for the subscription 5-hour limit, but Claude Code
passes it to your status line command (`rate_limits.five_hour`, Pro/Max plans).

1. `statusline/statusline-usage.sh` is Claude Code's status line. It saves the
   rate-limit data to `~/.claude/usage-cache.json` and prints `5h: 77% left`.
2. `swiftbar/claude-pint.1m.sh` is a [SwiftBar](https://github.com/swiftbar/SwiftBar)
   plugin that reads the cache every minute and shows the matching pint icon.
3. `tools/render_icons.py` draws 101 levels of every style for light and dark
   menu bars (stdlib Python, no dependencies). Each style is a small class:
   glasses subclass `Glass`, smokes subclass `Cig`. Run
   `python3 tools/render_icons.py --preview out.png [style ...]` to see a
   contact sheet after tweaking a design, then `./install.sh` to re-render.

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

From the menu: **Style** picks the icon, and **Show percentage** toggles the
number next to it. Both are saved in `~/.config/claude-pint/`.

To override them from SwiftBar's plugin environment or your shell:

- `CLAUDE_PINT_STYLE=stout` forces a style.
- `CLAUDE_PINT_SHOW_PERCENT=1` (or `0`) forces the percentage on (or off).
- `CLAUDE_PINT_CACHE=/path` changes the cache file location.
