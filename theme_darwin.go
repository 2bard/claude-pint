package main

import (
	"os/exec"
	"strings"
)

// systemTheme reports whether the macOS menu bar is dark or light.
func systemTheme() string {
	out, _ := exec.Command("defaults", "read", "-g", "AppleInterfaceStyle").Output()
	if strings.TrimSpace(string(out)) == "Dark" {
		return themeDark
	}
	return themeLight
}
