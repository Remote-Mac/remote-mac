package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"log/slog"
	"os"
	"os/signal"
	"strings"
	"syscall"

	"remote-mac/daemon/internal/config"
	"remote-mac/daemon/internal/daemon"
	"remote-mac/daemon/internal/executor"
	"remote-mac/daemon/internal/logbuf"
	"remote-mac/daemon/internal/logging"
	"remote-mac/daemon/internal/wsclient"
)

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "fatal:", err)
		os.Exit(1)
	}
}

// run holds the real logic so deferred cleanup executes before os.Exit is called in main.
func run() error {
	configPath := flag.String("config", "", "path to the config file (required)")
	flag.Parse()

	if *configPath == "" {
		flag.Usage()
		return errors.New("--config is required")
	}

	config, err := config.Load(*configPath)
	if err != nil {
		return fmt.Errorf("load config: %w", err)
	}

	memoryWriter := logbuf.New(256, 1024)
	logger, err := logging.Setup(config.LogLevel, memoryWriter)
	if err != nil {
		return err
	}
	slog.SetDefault(logger)

	if !strings.HasPrefix(config.ServerURL, "wss") {
		slog.Warn("serverUrl is not encrypted, the API key travels in cleartext")
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	slog.Info("starting", "server", config.ServerURL, "statusInterval", config.StatusInterval)

	exec := executor.New()
	handler := daemon.NewHandler(exec)
	reporter := daemon.NewStatusReporter(handler, exec, memoryWriter)

	client := wsclient.New(config.ServerURL, config.APIKey, config.StatusInterval, handler.Handle, reporter.Report)
	if err := client.Run(ctx); err != nil && !errors.Is(err, context.Canceled) {
		return err
	}

	slog.Info("shutting down")

	return nil
}
