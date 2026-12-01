package logging

import (
	"log/slog"
	"os"
)

// Setup returns a logger writing to stderr at level.
func Setup(level slog.Level) (*slog.Logger, error) {
	handler := slog.NewTextHandler(os.Stderr, &slog.HandlerOptions{Level: level})
	return slog.New(handler), nil
}
