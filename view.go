package main

import (
	"fmt"
	"strings"
	"time"
)

// lowThreshold is the percentage left at or below which the menu warns.
const lowThreshold = 10

// view is everything the tray shows. It is worked out from the cached usage
// by buildView, which keeps the tray code free of decisions (and testable).
type view struct {
	Level   int    // icon fill level, 0-100
	Title   string // text beside the icon; empty unless "Show percentage" is on
	Tooltip string
	Status  string // first menu line
	Reset   string // when the window resets; empty when not in a window
	Low     string // low-limit warning; empty when not low
	Pace    string // tokens used in the last hour; empty when none
	Account string // the account the numbers are for; empty if unknown
	Updated string // when Claude Code last reported; empty with no data
}

// buildView describes the tray for the given usage (nil when Claude Code
// hasn't reported anything yet) and the tokens used in the last hour.
func buildView(u *Usage, style Style, showPercent bool, tokensLastHour int64, now time.Time) view {
	pace := ""
	if tokensLastHour > 0 {
		pace = "Pace: ~" + shortCount(tokensLastHour) + " tokens an hour"
	}
	if u == nil {
		return view{
			Level:   100,
			Title:   "?",
			Tooltip: "Claude Pint: no data yet",
			Status:  "No data yet: send a message in Claude Code",
			Pace:    pace,
		}
	}

	left, inWindow := u.FiveHourLeft(now)
	v := view{
		Level:   left,
		Tooltip: fmt.Sprintf("Claude 5-hour limit: %d%% left", left),
		Pace:    pace,
		Updated: "Last updated " + time.Unix(u.UpdatedAt, 0).Format("15:04"),
	}
	if showPercent {
		v.Title = fmt.Sprintf("%d%%", left)
	}
	if u.Account != "" {
		v.Account = "Account: " + u.Account
	}

	if !inWindow {
		v.Status = style.Fresh + ": full 5-hour limit available"
		return v
	}
	v.Status = fmt.Sprintf("5-hour limit: %d%% left (%g%% used)", left, u.FiveHour.UsedPercentage)
	resetsAt := time.Unix(u.FiveHour.ResetsAt, 0)
	v.Reset = fmt.Sprintf("%s %s (in %s)", style.Next, resetsAt.Format("15:04"), hoursMinutes(resetsAt.Sub(now)))
	if left <= lowThreshold {
		v.Low = style.Low
	}
	return v
}

// shortCount formats a count the way people say it: 950, 12k, 1.4M.
func shortCount(n int64) string {
	switch {
	case n < 1_000:
		return fmt.Sprint(n)
	case n < 10_000:
		return strings.TrimSuffix(fmt.Sprintf("%.1f", float64(n)/1e3), ".0") + "k"
	case n < 1_000_000:
		return fmt.Sprintf("%.0fk", float64(n)/1e3)
	default:
		return strings.TrimSuffix(fmt.Sprintf("%.1f", float64(n)/1e6), ".0") + "M"
	}
}

// hoursMinutes formats a duration as "2h 05m".
func hoursMinutes(d time.Duration) string {
	m := int(d.Minutes())
	return fmt.Sprintf("%dh %02dm", m/60, m%60)
}
