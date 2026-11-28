//go:build !darwin

package main

// fitStatusIcon does nothing: other trays get square icons (see trayIcon).
func fitStatusIcon() {}
