// Command claude-pint shows how much of your Claude 5-hour usage limit is
// left as a drink (or smoke) going down in the menu bar or system tray.
//
// Claude Code reports the limit to its status line command after each
// response. Running this program as that command ("claude-pint statusline")
// caches the numbers; the tray app reads the cache.
//
//	claude-pint              run the tray app
//	claude-pint statusline   act as Claude Code's status line command
//	claude-pint setup        point Claude Code's status line at this program
//	claude-pint version      print the version
package main

import (
	"fmt"
	"os"
	"strings"
	"time"
)

// version is set at build time: go build -ldflags "-X main.version=v1.2.3".
var version = "dev"

const usageText = `Usage:
  claude-pint              run the tray app
  claude-pint statusline   act as Claude Code's status line command
  claude-pint setup        point Claude Code's status line at this program
  claude-pint version      print the version
`

func main() {
	var err error
	switch command() {
	case "":
		runTray()
	case "statusline":
		err = runStatusLine(os.Stdin, os.Stdout, cachePath(), claudeAccount(claudeAccountFile()), time.Now())
	case "setup":
		err = runSetup()
	case "version", "--version", "-v":
		fmt.Println(version)
	default:
		fmt.Fprint(os.Stderr, usageText)
		os.Exit(2)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "claude-pint:", err)
		os.Exit(1)
	}
}

// command returns the subcommand, ignoring the "-psn_..." argument that older
// macOS versions pass to apps opened from Finder.
func command() string {
	if len(os.Args) < 2 || strings.HasPrefix(os.Args[1], "-psn_") {
		return ""
	}
	return os.Args[1]
}
