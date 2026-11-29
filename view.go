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

// viewInput is everything the tray's look depends on.
type viewInput struct {
	Usage          *Usage // nil when Claude Code hasn't reported anything yet
	Style          Style
	ShowPercent    bool
	TokensLastHour int64
	LoggedIn       string // the account Claude Code is logged in to now; "" if unknown
	Now            time.Time
}

// buildView describes the tray.
func buildView(in viewInput) view {
	u, style, now := in.Usage, in.Style, in.Now
	v := view{}
	if in.TokensLastHour > 0 {
		v.Pace = "Pace: ~" + shortCount(in.TokensLastHour) + " tokens an hour"
	}

	// The cache holds the last account's numbers until the new one's first reply.
	switched := u != nil && u.Account != "" && in.LoggedIn != "" && u.Account != in.LoggedIn
	if u == nil || switched {
		v.Level, v.Title = 100, "?"
		v.Tooltip = "Claude Pint: no data yet"
		v.Status = "No data yet: send a message in Claude Code"
		if switched {
			v.Status = "Switched account: send a message in Claude Code"
		}
		v.Account = accountLine(in.LoggedIn)
		return v
	}

	left, inWindow := u.FiveHourLeft(now)
	updated := time.Unix(u.UpdatedAt, 0)
	v.Level = left
	v.Tooltip = fmt.Sprintf("Claude 5-hour limit: %d%% left", left)
	v.Account = accountLine(u.Account)
	v.Updated = fmt.Sprintf("Last updated %s (%s)", updated.Format("15:04"), ago(now.Sub(updated)))
	if in.ShowPercent {
		v.Title = fmt.Sprintf("%d%%", left)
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

func accountLine(account string) string {
	if account == "" {
		return ""
	}
	return "Account: " + account
}

// ago says how long ago something was: "just now", "12 min ago", "2h 05m ago".
func ago(d time.Duration) string {
	switch {
	case d < time.Minute:
		return "just now"
	case d < time.Hour:
		return fmt.Sprintf("%d min ago", int(d.Minutes()))
	default:
		return hoursMinutes(d) + " ago"
	}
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
