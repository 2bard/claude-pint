package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

var now = time.Unix(1_800_000_000, 0)

func TestFiveHourLeft(t *testing.T) {
	inAnHour := now.Add(time.Hour).Unix()
	tests := []struct {
		name         string
		usage        Usage
		wantLeft     int
		wantInWindow bool
	}{
		{"no window reported", Usage{}, 100, false},
		{"part used", Usage{FiveHour: &Limit{UsedPercentage: 23.5, ResetsAt: inAnHour}}, 77, true},
		{"rounds to nearest", Usage{FiveHour: &Limit{UsedPercentage: 23.4, ResetsAt: inAnHour}}, 77, true},
		{"over the limit clamps to 0", Usage{FiveHour: &Limit{UsedPercentage: 104, ResetsAt: inAnHour}}, 0, true},
		{"window has reset", Usage{FiveHour: &Limit{UsedPercentage: 90, ResetsAt: now.Unix()}}, 100, false},
		{"unknown reset time", Usage{FiveHour: &Limit{UsedPercentage: 40}}, 60, true},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			left, inWindow := tt.usage.FiveHourLeft(now)
			if left != tt.wantLeft || inWindow != tt.wantInWindow {
				t.Errorf("got (%d, %v), want (%d, %v)", left, inWindow, tt.wantLeft, tt.wantInWindow)
			}
		})
	}
}

func TestRunStatusLineCachesUsage(t *testing.T) {
	cache := filepath.Join(t.TempDir(), "usage-cache.json")
	input := `{"model":{"display_name":"Opus"},"rate_limits":{"five_hour":{"used_percentage":40,"resets_at":1800003600}}}`
	var out strings.Builder

	if err := runStatusLine(strings.NewReader(input), &out, cache, "me@example.com", now); err != nil {
		t.Fatal(err)
	}
	if got, want := out.String(), "Opus · 5h: 60% left\n"; got != want {
		t.Errorf("printed %q, want %q", got, want)
	}
	u, err := loadUsage(cache)
	if err != nil || u == nil {
		t.Fatalf("loadUsage: %v, %v", u, err)
	}
	if u.FiveHour.UsedPercentage != 40 || u.UpdatedAt != now.Unix() || u.Account != "me@example.com" {
		t.Errorf("cached %+v, %+v", u, u.FiveHour)
	}
}

func TestRunStatusLineWithoutRateLimits(t *testing.T) {
	cache := filepath.Join(t.TempDir(), "usage-cache.json")
	var out strings.Builder

	if err := runStatusLine(strings.NewReader(`{"model":{"display_name":"Opus"}}`), &out, cache, "", now); err != nil {
		t.Fatal(err)
	}
	if out.String() != "Opus\n" {
		t.Errorf("printed %q", out.String())
	}
	if _, err := os.Stat(cache); !os.IsNotExist(err) {
		t.Error("wrote a cache without rate limits")
	}
}

func TestRunStatusLineRejectsBadInput(t *testing.T) {
	err := runStatusLine(strings.NewReader("not json"), &strings.Builder{}, filepath.Join(t.TempDir(), "c.json"), "", now)
	if err == nil {
		t.Error("expected an error")
	}
}

func TestLoadUsageMissingFile(t *testing.T) {
	u, err := loadUsage(filepath.Join(t.TempDir(), "missing.json"))
	if u != nil || err != nil {
		t.Errorf("got %v, %v; want nil, nil", u, err)
	}
}

func TestClaudeAccount(t *testing.T) {
	dir := t.TempDir()
	write := func(name, content string) string {
		path := filepath.Join(dir, name)
		os.WriteFile(path, []byte(content), 0o644)
		return path
	}
	tests := []struct {
		name, path, want string
	}{
		{"email preferred", write("a.json", `{"oauthAccount":{"emailAddress":"me@example.com","displayName":"Me"}}`), "me@example.com"},
		{"display name fallback", write("b.json", `{"oauthAccount":{"displayName":"Me"}}`), "Me"},
		{"not logged in", write("c.json", `{"theme":"dark"}`), ""},
		{"damaged file", write("d.json", `{`), ""},
		{"no file", filepath.Join(dir, "missing.json"), ""},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			if got := claudeAccount(tt.path); got != tt.want {
				t.Errorf("got %q, want %q", got, tt.want)
			}
		})
	}
}

func TestAccountWatcherSeesSwitches(t *testing.T) {
	path := filepath.Join(t.TempDir(), ".claude.json")
	w := &accountWatcher{path: path}
	if got := w.current(); got != "" {
		t.Errorf("no file: %q", got)
	}
	os.WriteFile(path, []byte(`{"oauthAccount":{"emailAddress":"a@example.com"}}`), 0o644)
	if got := w.current(); got != "a@example.com" {
		t.Errorf("got %q", got)
	}
	os.WriteFile(path, []byte(`{"oauthAccount":{"emailAddress":"b@example.com"}}`), 0o644)
	os.Chtimes(path, time.Now(), time.Now().Add(time.Second)) // a later modification time
	if got := w.current(); got != "b@example.com" {
		t.Errorf("after /login: %q", got)
	}
}
