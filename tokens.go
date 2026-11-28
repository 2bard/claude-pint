package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// paceWindow is how far back the tokens-per-hour estimate looks.
const paceWindow = time.Hour

// tokenMeter totals the tokens Claude Code has used in the last hour, across
// every session, from the transcripts it keeps in ~/.claude/projects. Each
// reply there records its token usage. Only the usage numbers are read.
//
// Files are read incrementally: each refresh only parses lines added since the
// last one. It is used from the tray loop only, so needs no locking.
type tokenMeter struct {
	dir     string
	offsets map[string]int64     // bytes of each transcript already read
	replies map[string]tokenUsed // by message ID, as a reply can span several lines
}

type tokenUsed struct {
	at     time.Time
	tokens int64
}

// transcriptLine is the part of a transcript line the meter needs.
type transcriptLine struct {
	Type      string    `json:"type"`
	Timestamp time.Time `json:"timestamp"`
	Message   struct {
		ID    string `json:"id"`
		Usage *struct {
			Input      int64 `json:"input_tokens"`
			CacheWrite int64 `json:"cache_creation_input_tokens"`
			Output     int64 `json:"output_tokens"`
		} `json:"usage"`
	} `json:"message"`
}

func newTokenMeter(dir string) *tokenMeter {
	return &tokenMeter{dir: dir, offsets: map[string]int64{}, replies: map[string]tokenUsed{}}
}

// lastHour returns the tokens used in the last hour: input, output and cache
// writes. Cache reads are left out: they re-read earlier context, are much
// cheaper, and would dwarf everything else.
func (m *tokenMeter) lastHour(now time.Time) int64 {
	since := now.Add(-paceWindow)
	filepath.WalkDir(m.dir, func(path string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() || !strings.HasSuffix(path, ".jsonl") {
			return nil
		}
		if info, err := d.Info(); err == nil && info.ModTime().After(since) {
			m.readNew(path, since)
		}
		return nil
	})

	var total int64
	for id, r := range m.replies {
		if r.at.Before(since) {
			delete(m.replies, id)
			continue
		}
		total += r.tokens
	}
	return total
}

// readNew reads the complete lines added to a transcript since the last call.
func (m *tokenMeter) readNew(path string, since time.Time) {
	f, err := os.Open(path)
	if err != nil {
		return
	}
	defer f.Close()

	offset := m.offsets[path]
	if info, err := f.Stat(); err != nil || info.Size() < offset {
		offset = 0 // replaced or truncated: start again
	}
	if _, err := f.Seek(offset, io.SeekStart); err != nil {
		return
	}

	reader := bufio.NewReaderSize(f, 1<<20)
	for {
		line, err := reader.ReadBytes('\n')
		if err != nil {
			break // EOF; a partial last line is read next time
		}
		offset += int64(len(line))
		m.addLine(line, since)
	}
	m.offsets[path] = offset
}

func (m *tokenMeter) addLine(line []byte, since time.Time) {
	if !bytes.Contains(line, []byte(`"assistant"`)) {
		return // skip the cheap way: most lines aren't replies
	}
	var l transcriptLine
	if json.Unmarshal(line, &l) != nil || l.Type != "assistant" || l.Message.Usage == nil || l.Message.ID == "" {
		return
	}
	if l.Timestamp.Before(since) {
		return
	}
	u := l.Message.Usage
	m.replies[l.Message.ID] = tokenUsed{at: l.Timestamp, tokens: u.Input + u.CacheWrite + u.Output}
}
