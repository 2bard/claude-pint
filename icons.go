package main

import (
	"embed"
	"encoding/binary"
	"fmt"
	"runtime"
)

// The icons are rendered by tools/render_icons.py before building:
// icons/<style>/<theme>/<level>.png, square, for levels 000 to 100.
//
//go:embed icons
var iconFS embed.FS

// Themes, named for the menu bar or taskbar the icon sits on.
const (
	themeDark  = "dark"
	themeLight = "light"
)

// trayIcon returns the icon for a style, theme and fill level, in the format
// this OS's tray wants.
func trayIcon(style, theme string, level int) ([]byte, error) {
	png, err := iconFS.ReadFile(fmt.Sprintf("icons/%s/%s/%03d.png", style, theme, level))
	if err != nil {
		return nil, err
	}
	if runtime.GOOS == "windows" {
		return pngToICO(png), nil
	}
	return png, nil
}

// pngToICO wraps a PNG in a one-image .ico file, which is what the Windows
// tray needs. Windows has read PNG data inside .ico files since Vista.
func pngToICO(png []byte) []byte {
	// The PNG header stores width and height as big-endian uint32s at 16 and 20.
	width := binary.BigEndian.Uint32(png[16:20])
	height := binary.BigEndian.Uint32(png[20:24])

	const headerSize = 6 + 16 // ICONDIR + one ICONDIRENTRY
	ico := make([]byte, headerSize, headerSize+len(png))
	binary.LittleEndian.PutUint16(ico[2:], 1) // type: icon
	binary.LittleEndian.PutUint16(ico[4:], 1) // image count
	ico[6] = icoDimension(width)
	ico[7] = icoDimension(height)
	binary.LittleEndian.PutUint16(ico[10:], 1)  // colour planes
	binary.LittleEndian.PutUint16(ico[12:], 32) // bits per pixel
	binary.LittleEndian.PutUint32(ico[14:], uint32(len(png)))
	binary.LittleEndian.PutUint32(ico[18:], headerSize) // where the image starts
	return append(ico, png...)
}

// icoDimension encodes a width or height for an .ico entry, where 0 means 256.
func icoDimension(n uint32) byte {
	if n >= 256 {
		return 0
	}
	return byte(n)
}
