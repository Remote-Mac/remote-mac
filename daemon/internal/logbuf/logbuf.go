package logbuf

import (
	"slices"
	"strings"
	"sync"
)

type Entry struct {
	Seq  uint   `json:"seq"`
	Line string `json:"line"`
}

// Buffer is a bounded in-memory log queue. When full, the oldest entry is dropped; the gap in Seq tells the consumer
// that entries were lost.
type Buffer struct {
	mu         sync.Mutex
	entries    []Entry
	maxLen     uint
	maxLineLen uint
	nextSeq    uint
}

func New(maxLen uint, maxLineLen uint) *Buffer {
	return &Buffer{entries: make([]Entry, 0, maxLen), maxLen: maxLen, maxLineLen: maxLineLen, nextSeq: 1}
}

// Write implements io.Writer.
func (b *Buffer) Write(p []byte) (int, error) {
	line := strings.TrimRight(string(p), "\n")
	if len(line) > int(b.maxLineLen) {
		line = line[:b.maxLineLen] + " [...]"
	}

	b.mu.Lock()
	defer b.mu.Unlock()

	if len(b.entries) == int(b.maxLen) {
		b.entries = slices.Delete(b.entries, 0, 1)
	}

	b.entries = append(b.entries, Entry{Seq: b.nextSeq, Line: line})
	b.nextSeq++

	return len(p), nil
}

// Peek returns a copy of up to limit of the oldest entries.
func (b *Buffer) Peek(limit int) []Entry {
	b.mu.Lock()
	defer b.mu.Unlock()

	out := make([]Entry, min(limit, len(b.entries)))
	copy(out, b.entries)

	return out
}

// DiscardThrough removes all entries with Seq <= seq.
func (b *Buffer) DiscardThrough(seq uint) {
	b.mu.Lock()
	defer b.mu.Unlock()

	n := 0
	for (n < len(b.entries)) && (b.entries[n].Seq) <= seq {
		n++
	}

	b.entries = slices.Delete(b.entries, 0, n)
}
