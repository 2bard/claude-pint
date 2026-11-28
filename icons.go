package main

import (
	"bytes"
	"embed"
	"encoding/binary"
	"fmt"
	"image"
	"image/draw"
	"image/png"
	"runtime"
)

// The icons are rendered by tools/render_icons.py before building:
// icons/<style>/<theme>/<level>.png, for levels 000 to 100. Most are square;
// the cig and herb are a little wider.
//
//go:embed icons
var iconFS embed.FS

// Themes, named for the menu bar or taskbar the icon sits on.
const (
	themeDark  = "dark"
	themeLight = "light"
)

// trayIcon returns the icon for a style, theme and fill level, in the format
// this OS's tray wants. The macOS menu bar can show a wide icon (see
// fitStatusIcon); Windows and Linux trays want a square one.
func trayIcon(style, theme string, level int) ([]byte, error) {
	data, err := iconFS.ReadFile(fmt.Sprintf("icons/%s/%s/%03d.png", style, theme, level))
	if err != nil || runtime.GOOS == "darwin" {
		return data, err
	}
	if data, err = padToSquare(data); err != nil {
		return nil, err
	}
	if runtime.GOOS == "windows" {
		return pngToICO(data), nil
	}
	return data, nil
}

// padToSquare centres a PNG on a transparent square canvas.
func padToSquare(data []byte) ([]byte, error) {
	src, err := png.Decode(bytes.NewReader(data))
	if err != nil {
		return nil, err
	}
	b := src.Bounds()
	if b.Dx() == b.Dy() {
		return data, nil
	}
	size := max(b.Dx(), b.Dy())
	dst := image.NewNRGBA(image.Rect(0, 0, size, size))
	at := image.Pt((size-b.Dx())/2, (size-b.Dy())/2)
	draw.Draw(dst, b.Sub(b.Min).Add(at), src, b.Min, draw.Src)
	var out bytes.Buffer
	err = png.Encode(&out, dst)
	return out.Bytes(), err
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
