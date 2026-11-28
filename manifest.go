package main

import (
	_ "embed"
	"encoding/json"
)

// manifest.json is the single description of the project: the styles and
// their wording (used here), plus the download targets (used by the release
// build and the website).
//
//go:embed manifest.json
var manifestJSON []byte

// Manifest is the part of manifest.json the app needs.
type Manifest struct {
	Name   string  `json:"name"`
	Styles []Style `json:"styles"`
}

// Style is one icon set and the words its menu uses.
type Style struct {
	ID          string `json:"id"`
	Name        string `json:"name"`
	Description string `json:"description"`
	Next        string `json:"next"`  // "Next pint at" 15:00
	Fresh       string `json:"fresh"` // "Fresh pint": full limit available
	Low         string `json:"low"`   // shown when 10% or less is left
}

// manifest is parsed once at startup; a broken manifest is a build bug.
var manifest = mustParseManifest(manifestJSON)

func mustParseManifest(data []byte) Manifest {
	var m Manifest
	if err := json.Unmarshal(data, &m); err != nil || len(m.Styles) == 0 {
		panic("manifest.json is invalid or has no styles")
	}
	return m
}

// styleByID returns the style with the given ID, or the first (default) style.
func styleByID(id string) Style {
	for _, s := range manifest.Styles {
		if s.ID == id {
			return s
		}
	}
	return manifest.Styles[0]
}
