package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"image/png"
	"testing"
)

// Every style in the manifest needs all 101 levels for both themes, square.
func TestEveryIconIsEmbeddedAndSquare(t *testing.T) {
	for _, style := range manifest.Styles {
		for _, theme := range []string{themeDark, themeLight} {
			for level := 0; level <= 100; level++ {
				name := fmt.Sprintf("icons/%s/%s/%03d.png", style.ID, theme, level)
				data, err := iconFS.ReadFile(name)
				if err != nil {
					t.Fatalf("%s: %v (run tools/render_icons.py)", name, err)
				}
				cfg, err := png.DecodeConfig(bytes.NewReader(data))
				if err != nil || cfg.Width != cfg.Height {
					t.Fatalf("%s: %dx%d, %v; want square PNG", name, cfg.Width, cfg.Height, err)
				}
			}
		}
	}
}

func TestPNGToICO(t *testing.T) {
	data, err := iconFS.ReadFile("icons/pint/dark/050.png")
	if err != nil {
		t.Fatal(err)
	}
	ico := pngToICO(data)

	cfg, _ := png.DecodeConfig(bytes.NewReader(data))
	if ico[2] != 1 || ico[4] != 1 {
		t.Error("not a one-image icon header")
	}
	if int(ico[6]) != cfg.Width || int(ico[7]) != cfg.Height {
		t.Errorf("entry size %dx%d, want %dx%d", ico[6], ico[7], cfg.Width, cfg.Height)
	}
	if size := binary.LittleEndian.Uint32(ico[14:]); int(size) != len(data) {
		t.Errorf("entry says %d bytes, PNG is %d", size, len(data))
	}
	if !bytes.Equal(ico[22:], data) {
		t.Error("PNG data not appended after the header")
	}
}

func TestStyleByIDFallsBackToDefault(t *testing.T) {
	if got := styleByID("stout").ID; got != "stout" {
		t.Errorf("styleByID(stout) = %s", got)
	}
	if got := styleByID("nope").ID; got != manifest.Styles[0].ID {
		t.Errorf("styleByID(nope) = %s, want the default", got)
	}
}
