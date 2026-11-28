package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestPrefsRoundTrip(t *testing.T) {
	path := filepath.Join(t.TempDir(), "claude-pint", "prefs.json")
	want := Prefs{Style: "stout", ShowPercent: true}

	if err := want.save(path); err != nil {
		t.Fatal(err)
	}
	if got := loadPrefs(path); got != want {
		t.Errorf("got %+v, want %+v", got, want)
	}
}

func TestLoadPrefsFallsBackToDefaults(t *testing.T) {
	dir := t.TempDir()
	damaged := filepath.Join(dir, "damaged.json")
	unknownStyle := filepath.Join(dir, "unknown.json")
	os.WriteFile(damaged, []byte("{"), 0o644)
	os.WriteFile(unknownStyle, []byte(`{"style":"absinthe"}`), 0o644)

	for _, path := range []string{filepath.Join(dir, "missing.json"), damaged, unknownStyle} {
		if got := loadPrefs(path); got.Style != manifest.Styles[0].ID || got.ShowPercent {
			t.Errorf("%s: got %+v, want defaults", filepath.Base(path), got)
		}
	}
}
