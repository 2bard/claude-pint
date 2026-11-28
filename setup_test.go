package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func TestSetStatusLineKeepsOtherSettings(t *testing.T) {
	path := filepath.Join(t.TempDir(), "settings.json")
	original := `{"theme":"dark","statusLine":{"type":"command","command":"old"}}`
	os.WriteFile(path, []byte(original), 0o644)

	if err := setStatusLine(path, `"/bin/claude-pint" statusline`); err != nil {
		t.Fatal(err)
	}

	var settings map[string]any
	data, _ := os.ReadFile(path)
	if err := json.Unmarshal(data, &settings); err != nil {
		t.Fatal(err)
	}
	if settings["theme"] != "dark" {
		t.Errorf("lost other settings: %s", data)
	}
	statusLine := settings["statusLine"].(map[string]any)
	if statusLine["command"] != `"/bin/claude-pint" statusline` || statusLine["type"] != "command" {
		t.Errorf("statusLine = %v", statusLine)
	}
	if backup, _ := os.ReadFile(path + ".bak"); string(backup) != original {
		t.Errorf("backup = %q", backup)
	}
}

func TestSetStatusLineCreatesFile(t *testing.T) {
	path := filepath.Join(t.TempDir(), "new", "settings.json")
	if err := setStatusLine(path, "x statusline"); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(path); err != nil {
		t.Error(err)
	}
}

func TestSetStatusLineLeavesInvalidJSONAlone(t *testing.T) {
	path := filepath.Join(t.TempDir(), "settings.json")
	os.WriteFile(path, []byte("{ not json"), 0o644)

	if err := setStatusLine(path, "x statusline"); err == nil {
		t.Error("expected an error")
	}
	if data, _ := os.ReadFile(path); string(data) != "{ not json" {
		t.Errorf("file was changed to %q", data)
	}
}
