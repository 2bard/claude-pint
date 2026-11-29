package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"math"
	"os"
	"path/filepath"
	"time"
)

// Limit is one rate-limit window, as Claude Code reports it.
type Limit struct {
	UsedPercentage float64 `json:"used_percentage"`
	ResetsAt       int64   `json:"resets_at"` // Unix seconds
}

// Usage is Claude Code's rate_limits, plus when we last saw them and for which
// account. It is also the format of the cache file.
type Usage struct {
	FiveHour  *Limit `json:"five_hour,omitempty"`
	SevenDay  *Limit `json:"seven_day,omitempty"`
	UpdatedAt int64  `json:"updated_at"`        // Unix seconds
	Account   string `json:"account,omitempty"` // e.g. the account's email address
}

// FiveHourLeft returns the whole percentage of the 5-hour limit left, and
// whether a window is in progress. With no window reported, or once it has
// reset, the full limit is available again.
func (u Usage) FiveHourLeft(now time.Time) (left int, inWindow bool) {
	l := u.FiveHour
	if l == nil || (l.ResetsAt > 0 && now.Unix() >= l.ResetsAt) {
		return 100, false
	}
	left = int(math.Round(100 - l.UsedPercentage))
	return max(0, min(100, left)), true
}

// claudeDir is Claude Code's configuration directory.
func claudeDir() string {
	if dir := os.Getenv("CLAUDE_CONFIG_DIR"); dir != "" {
		return dir
	}
	home, _ := os.UserHomeDir()
	return filepath.Join(home, ".claude")
}

// cachePath is where the status line command leaves the latest usage.
func cachePath() string {
	return filepath.Join(claudeDir(), "usage-cache.json")
}

// claudeAccountFile is where Claude Code records the logged-in account:
// .claude.json in the home directory, or in CLAUDE_CONFIG_DIR when that is set.
// (The status line JSON doesn't say which account it's for.)
func claudeAccountFile() string {
	if dir := os.Getenv("CLAUDE_CONFIG_DIR"); dir != "" {
		return filepath.Join(dir, ".claude.json")
	}
	home, _ := os.UserHomeDir()
	return filepath.Join(home, ".claude.json")
}

// accountWatcher reports the logged-in account, re-reading .claude.json only
// when it has changed (it's large, and the tray checks often).
type accountWatcher struct {
	path    string
	modTime time.Time
	account string
}

func (w *accountWatcher) current() string {
	info, err := os.Stat(w.path)
	if err != nil {
		return ""
	}
	if !info.ModTime().Equal(w.modTime) {
		w.modTime, w.account = info.ModTime(), claudeAccount(w.path)
	}
	return w.account
}

// claudeAccount names the account recorded in Claude Code's .claude.json: its
// email address, or its display name if there's no email. It returns "" if it
// can't tell.
func claudeAccount(path string) string {
	data, err := os.ReadFile(path)
	if err != nil {
		return ""
	}
	var config struct {
		OAuthAccount struct {
			EmailAddress string `json:"emailAddress"`
			DisplayName  string `json:"displayName"`
		} `json:"oauthAccount"`
	}
	if json.Unmarshal(data, &config) != nil {
		return ""
	}
	if config.OAuthAccount.EmailAddress != "" {
		return config.OAuthAccount.EmailAddress
	}
	return config.OAuthAccount.DisplayName
}

// loadUsage reads the cache. It returns nil, nil when there is no cache yet.
func loadUsage(path string) (*Usage, error) {
	data, err := os.ReadFile(path)
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	var u Usage
	if err := json.Unmarshal(data, &u); err != nil {
		return nil, fmt.Errorf("reading %s: %w", path, err)
	}
	return &u, nil
}

// saveUsage writes the cache atomically, so the tray never reads half a file.
func saveUsage(path string, u Usage) error {
	data, err := json.Marshal(u)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	tmp := path + ".tmp"
	if err := os.WriteFile(tmp, data, 0o644); err != nil {
		return err
	}
	return os.Rename(tmp, path)
}

// statusLineInput is the part of Claude Code's status line JSON we use.
type statusLineInput struct {
	Model struct {
		DisplayName string `json:"display_name"`
	} `json:"model"`
	RateLimits *Usage `json:"rate_limits"` // only for Pro/Max plans, after the first response
}

// runStatusLine is Claude Code's status line command: it caches the rate
// limits from the JSON on stdin, with the session's account, and prints a
// short status such as "Opus 5.5 · 5h: 77% left".
func runStatusLine(in io.Reader, out io.Writer, cache, account string, now time.Time) error {
	var input statusLineInput
	if err := json.NewDecoder(in).Decode(&input); err != nil {
		return fmt.Errorf("reading status line input: %w", err)
	}

	status := input.Model.DisplayName
	if input.RateLimits != nil {
		usage := *input.RateLimits
		usage.UpdatedAt = now.Unix()
		usage.Account = account
		if err := saveUsage(cache, usage); err != nil {
			return err
		}
		if usage.FiveHour != nil {
			left, _ := usage.FiveHourLeft(now)
			status = fmt.Sprintf("%s · 5h: %d%% left", status, left)
		}
	}
	_, err := fmt.Fprintln(out, status)
	return err
}
