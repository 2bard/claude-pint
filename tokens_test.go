package main

import (
	"fmt"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func reply(id string, at time.Time, input, cacheWrite, cacheRead, output int) string {
	return fmt.Sprintf(`{"type":"assistant","timestamp":%q,"message":{"id":%q,"usage":`+
		`{"input_tokens":%d,"cache_creation_input_tokens":%d,"cache_read_input_tokens":%d,"output_tokens":%d}}}`+"\n",
		at.UTC().Format(time.RFC3339Nano), id, input, cacheWrite, cacheRead, output)
}

func appendTo(t *testing.T, path, text string) {
	t.Helper()
	os.MkdirAll(filepath.Dir(path), 0o755)
	f, err := os.OpenFile(path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	f.WriteString(text)
}

func TestTokenMeter(t *testing.T) {
	now := time.Now() // the meter skips files by their (real) modification time
	dir := t.TempDir()
	session := filepath.Join(dir, "project", "session.jsonl")
	subagent := filepath.Join(dir, "project", "session", "subagents", "agent-1.jsonl")
	recent := now.Add(-10 * time.Minute)

	appendTo(t, session, `{"type":"user","timestamp":"2026-01-01T00:00:00Z","message":{"content":"hi"}}`+"\n"+
		reply("a", recent, 10, 100, 99999, 50)+
		reply("a", recent, 10, 100, 99999, 50)+ // same reply on a second line: count once
		reply("old", now.Add(-2*time.Hour), 1000, 1000, 0, 1000)) // outside the hour
	appendTo(t, subagent, reply("b", recent, 5, 0, 0, 5))

	meter := newTokenMeter(dir)
	if got := meter.lastHour(now); got != 160+10 {
		t.Fatalf("lastHour = %d, want 170", got)
	}

	// A reply written in two goes is only counted once it's complete.
	line := reply("c", now.Add(-time.Minute), 0, 0, 0, 30)
	appendTo(t, session, line[:20])
	if got := meter.lastHour(now); got != 170 {
		t.Fatalf("with a partial line: %d, want 170", got)
	}
	appendTo(t, session, line[20:])
	if got := meter.lastHour(now); got != 200 {
		t.Fatalf("after completing it: %d, want 200", got)
	}

	// Replies age out of the window.
	if got := meter.lastHour(now.Add(55 * time.Minute)); got != 30 {
		t.Errorf("55 minutes later: %d, want 30", got)
	}
}

func TestTokenMeterMissingDir(t *testing.T) {
	if got := newTokenMeter(filepath.Join(t.TempDir(), "none")).lastHour(now); got != 0 {
		t.Errorf("got %d, want 0", got)
	}
}
