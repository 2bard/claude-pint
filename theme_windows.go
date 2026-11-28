package main

import "golang.org/x/sys/windows/registry"

// systemTheme reports whether the Windows taskbar is dark or light.
func systemTheme() string {
	key, err := registry.OpenKey(registry.CURRENT_USER,
		`Software\Microsoft\Windows\CurrentVersion\Themes\Personalize`, registry.QUERY_VALUE)
	if err != nil {
		return themeDark
	}
	defer key.Close()
	if light, _, err := key.GetIntegerValue("SystemUsesLightTheme"); err == nil && light == 1 {
		return themeLight
	}
	return themeDark // the Windows 11 default
}
