# Claude Pint

A tray app for macOS, Windows and Linux that shows how much of your Claude
5-hour usage limit is left, as a pint of British beer going down. You can
swap the pint for a stout, a whisky, coffee, tea, a cigarette or herb.

![Every style, from full to empty](docs/styles.png)

Not affiliated with or endorsed by Anthropic.

## Install

Download the build for your system from the project website or the
[releases page](../../releases), then:

1. **macOS:** unzip, move *Claude Pint* to Applications, then right-click it and
   choose *Open* the first time (the app isn't notarised by Apple).
   **Windows:** unzip and run `claude-pint.exe` (SmartScreen: *More info > Run anyway*).
   **Linux:** extract and run `./claude-pint`. You need a tray that supports
   StatusNotifierItem: KDE has one, and GNOME needs the AppIndicator extension.
2. Connect it to Claude Code by running `claude-pint setup` once, from where
   you'll keep the program. On macOS:
   `"/Applications/Claude Pint.app/Contents/MacOS/claude-pint" setup`
3. Send a message in Claude Code. The icon starts full and goes down as you
   use the limit.

Click the icon for the details: how much of the limit is left, when it
resets, your pace in tokens an hour, which account it's for, and when Claude
Code last reported. You can also pick a **Style**, toggle **Show
percentage**, or choose **Refresh now** to re-read the latest numbers
straight away (the tray also checks every 5 seconds, and whenever you
open the menu). Windows shows the percentage in the tooltip instead.

## How it works

Anthropic has no public API for the subscription 5-hour limit, but Claude Code
passes it (`rate_limits.five_hour`, on Pro and Max plans) to its
[status line](https://code.claude.com/docs/en/statusline) command after every
response. So the same program plays two roles:

```
Claude Code --JSON--> claude-pint statusline --writes--> ~/.claude/usage-cache.json
                                                                   |
                     claude-pint (tray app) <--reads every 5s------+
```

- `claude-pint statusline` reads Claude Code's JSON from stdin, saves the rate
  limits to the cache with the logged-in account (from Claude Code's
  `~/.claude.json`, since the status line JSON doesn't say), and prints a short
  status line (`Opus · 5h: 77% left`). The tray menu shows that account.
- `claude-pint` with no arguments runs the tray app. It re-reads the cache
  every 5 seconds and whenever its menu opens, and shows the icon for the
  percentage left. If you switch account with `/login`, it says so until
  the new account's first reply, rather than showing the old account's
  numbers.
- The pace line is the tokens Claude Code used in the last hour, across all
  sessions. The tray reads it from the usage numbers Claude Code records for
  each reply in its transcripts (`~/.claude/projects/**/*.jsonl`), and only
  reads what's new each time. It counts input, output and cache writes; cache
  reads are left out, since they're cheap re-reads that would dwarf the rest.
- `claude-pint setup` adds the `statusLine` entry to `~/.claude/settings.json`,
  keeping your other settings and saving the old file as `settings.json.bak`.

The tray only updates when Claude Code gets a response. Usage on claude.ai or
in the desktop app counts against the same limit, but it only shows up after
your next Claude Code message.

## Project layout

| Path | What it is |
|------|------------|
| `manifest.json` | The project in one place: the styles and their menu wording, and the download targets. The app, the release build and the website all read it. |
| `main.go` | Entry point and subcommands. |
| `usage.go` | The cache format, the status line command, and the percentage-left calculation. |
| `tokens.go` | Tokens used in the last hour, from Claude Code's transcripts. |
| `view.go` | Works out what the tray shows from the usage. It's pure logic, so it's easy to test. |
| `tray.go` | The tray icon and menu ([fyne.io/systray](https://github.com/fyne-io/systray)). |
| `icons.go`, `theme_*.go` | Embedded icons, `.ico` wrapping for Windows, and dark or light detection per OS. |
| `prefs.go`, `setup.go` | Saved menu choices, and the `setup` command. |
| `tools/render_icons.py` | Draws every icon: 7 styles x 2 themes x 101 levels. Standard-library Python. |
| `tools/build.py` | Builds the release downloads listed in the manifest. |
| `tools/build_site.py`, `site/index.html` | Generates the download website from the manifest. |

## Building from source

You need Go (see `go.mod`) and Python 3.9 or later.

```sh
python3 tools/render_icons.py   # draw the icons into icons/ (the app embeds them)
go test ./...                   # app tests
python3 -m unittest discover -s tools   # renderer tests
go run .                        # run the tray app
python3 tools/build.py          # build the release archives into dist/
```

To change a design, edit its class in `tools/render_icons.py` and preview it
with `python3 tools/render_icons.py --preview out.png <style>`. To add a style,
add a class to `STYLES` and a matching entry to `manifest.json`. A test checks
that the two lists match.

## Releasing

Publish a release on GitHub with a version tag such as `v1.0.0`. The
**Release** workflow then:

1. builds the macOS app (universal) and the Windows and Linux builds (x64 and
   ARM64), and attaches them to the release;
2. regenerates the website from `manifest.json` and deploys it to GitHub Pages,
   linking to that release.

To redeploy only the website (after editing `manifest.json`, for example), run
the Release workflow by hand from the Actions tab.

### One-time GitHub setup

1. **Settings > Pages**: set *Source* to **GitHub Actions**.
2. **Settings > Environments > github-pages**: under *Deployment branches and
   tags*, add a tag rule `v*`. Releases deploy from their tag, and by default
   only the main branch may deploy.
3. Put your Ko-fi username in `manifest.json` (`"kofi"`).
4. Put your Google Tag Manager container ID in `manifest.json` (`"gtm"`), or
   set it to `""` to leave analytics off the website.

## Licence

[GPL-3.0](LICENSE): you can use, change and share this code, but if you
distribute a modified version you must share its source under the same licence.
