//go:build !darwin && !windows

package main

// systemTheme assumes a dark panel, as on most Linux desktops.
func systemTheme() string {
	return themeDark
}
