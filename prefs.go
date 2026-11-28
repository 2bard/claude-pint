package main

import (
	"encoding/json"
	"os"
	"path/filepath"
)

// Prefs are the choices made from the tray menu.
type Prefs struct {
	Style       string `json:"style"`
	ShowPercent bool   `json:"show_percent"`
}

// prefsPath is the per-user settings file, e.g.
// ~/Library/Application Support/claude-pint/prefs.json on macOS.
func prefsPath() string {
	dir, err := os.UserConfigDir()
	if err != nil {
		dir = claudeDir()
	}
	return filepath.Join(dir, "claude-pint", "prefs.json")
}

// loadPrefs reads the settings file. A missing or damaged file, or an
// unknown style, falls back to the defaults rather than failing.
func loadPrefs(path string) Prefs {
	var p Prefs
	if data, err := os.ReadFile(path); err == nil {
		_ = json.Unmarshal(data, &p)
	}
	p.Style = styleByID(p.Style).ID
	return p
}

func (p Prefs) save(path string) error {
	data, err := json.MarshalIndent(p, "", "  ")
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, data, 0o644)
}
