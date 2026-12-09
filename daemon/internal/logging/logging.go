package logging

import (
	"io"
	"log/slog"
	"os"
)

// Setup returns a logger writing to stderr at level.
func Setup(level slog.Level, memoryWriter io.Writer) (*slog.Logger, error) {
	stderrHandler := slog.NewTextHandler(os.Stderr, &slog.HandlerOptions{Level: level})
	memoryHandler := slog.NewTextHandler(memoryWriter, &slog.HandlerOptions{Level: level})

	handler := slog.NewMultiHandler(stderrHandler, memoryHandler)

	return slog.New(handler), nil
}
