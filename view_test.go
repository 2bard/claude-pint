package main

import (
	"strings"
	"testing"
	"time"
)

func TestBuildViewNoData(t *testing.T) {
	v := buildView(nil, styleByID("pint"), false, 0, now)
	if v.Level != 100 || v.Title != "?" || !strings.Contains(v.Status, "No data") {
		t.Errorf("got %+v", v)
	}
}

func TestBuildViewInWindow(t *testing.T) {
	u := &Usage{
		FiveHour:  &Limit{UsedPercentage: 23.5, ResetsAt: now.Add(2*time.Hour + 5*time.Minute).Unix()},
		UpdatedAt: now.Unix(),
		Account:   "me@example.com",
	}
	v := buildView(u, styleByID("pint"), false, 0, now)

	if v.Account != "Account: me@example.com" {
		t.Errorf("Account = %q", v.Account)
	}

	if v.Level != 77 {
		t.Errorf("Level = %d, want 77", v.Level)
	}
	if v.Title != "" {
		t.Errorf("Title = %q, want none with show percentage off", v.Title)
	}
	if v.Status != "5-hour limit: 77% left (23.5% used)" {
		t.Errorf("Status = %q", v.Status)
	}
	if !strings.HasPrefix(v.Reset, "Next pint at ") || !strings.HasSuffix(v.Reset, "(in 2h 05m)") {
		t.Errorf("Reset = %q", v.Reset)
	}
	if v.Low != "" {
		t.Errorf("Low = %q, want none at 77%%", v.Low)
	}
}

func TestBuildViewShowPercentAndLow(t *testing.T) {
	u := &Usage{FiveHour: &Limit{UsedPercentage: 92, ResetsAt: now.Add(time.Hour).Unix()}}
	v := buildView(u, styleByID("cig"), true, 0, now)

	if v.Title != "8%" {
		t.Errorf("Title = %q, want 8%%", v.Title)
	}
	if v.Low != "Last drag!" {
		t.Errorf("Low = %q, want the cig's wording", v.Low)
	}
}

func TestBuildViewAfterReset(t *testing.T) {
	u := &Usage{FiveHour: &Limit{UsedPercentage: 92, ResetsAt: now.Add(-time.Minute).Unix()}}
	v := buildView(u, styleByID("tea"), false, 0, now)

	if v.Level != 100 || v.Reset != "" || v.Low != "" || v.Account != "" {
		t.Errorf("got %+v, want a full, fresh view", v)
	}
	if !strings.HasPrefix(v.Status, "Fresh brew") {
		t.Errorf("Status = %q", v.Status)
	}
}

func TestBuildViewPace(t *testing.T) {
	if v := buildView(nil, styleByID("pint"), false, 0, now); v.Pace != "" {
		t.Errorf("Pace = %q, want none with no tokens", v.Pace)
	}
	if v := buildView(nil, styleByID("pint"), false, 764_000, now); v.Pace != "Pace: ~764k tokens an hour" {
		t.Errorf("Pace = %q", v.Pace)
	}
}

func TestShortCount(t *testing.T) {
	for n, want := range map[int64]string{
		0: "0", 950: "950", 1_000: "1k", 1_450: "1.4k", 12_345: "12k",
		764_400: "764k", 1_000_000: "1M", 1_450_000: "1.4M", 49_200_000: "49.2M",
	} {
		if got := shortCount(n); got != want {
			t.Errorf("shortCount(%d) = %q, want %q", n, got, want)
		}
	}
}
