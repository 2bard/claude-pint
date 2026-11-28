package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"runtime"
)

// runSetup points Claude Code's status line at this executable, so every
// response refreshes the cache the tray reads.
func runSetup() error {
	exe, err := os.Executable()
	if err != nil {
		return err
	}
	if exe, err = filepath.EvalSymlinks(exe); err != nil {
		return err
	}
	settings := filepath.Join(claudeDir(), "settings.json")
	command := statusLineCommand(exe)
	if err := setStatusLine(settings, command); err != nil {
		return err
	}
	fmt.Printf("Updated %s\nClaude Code's status line now runs: %s\n", settings, command)
	return nil
}

// statusLineCommand is the shell command Claude Code should run. The path is
// quoted in case it contains spaces; on Windows it uses forward slashes,
// which both cmd and Git Bash accept.
func statusLineCommand(exe string) string {
	if runtime.GOOS == "windows" {
		exe = filepath.ToSlash(exe)
	}
	return `"` + exe + `" statusline`
}

// setStatusLine sets the statusLine entry in Claude Code's settings file,
// keeping every other setting. The previous file is kept as settings.json.bak.
// Note that the rewritten file has its keys in alphabetical order.
func setStatusLine(path, command string) error {
	settings := map[string]any{}
	old, err := os.ReadFile(path)
	switch {
	case errors.Is(err, fs.ErrNotExist):
		// First run: create the file.
	case err != nil:
		return err
	default:
		if err := json.Unmarshal(old, &settings); err != nil {
			return fmt.Errorf("%s is not valid JSON, so it was left alone: %w", path, err)
		}
		if err := os.WriteFile(path+".bak", old, 0o644); err != nil {
			return err
		}
	}

	settings["statusLine"] = map[string]any{"type": "command", "command": command}

	var out bytes.Buffer
	enc := json.NewEncoder(&out)
	enc.SetEscapeHTML(false)
	enc.SetIndent("", "  ")
	if err := enc.Encode(settings); err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, out.Bytes(), 0o644)
}
