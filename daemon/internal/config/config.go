package config

import (
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"net/url"
	"os"
	"time"
)

type Config struct {
	ServerURL      string
	APIKey         string
	StatusInterval time.Duration
	LogLevel       slog.Level
}

// fileConfig mirrors the JSON file; Config holds the validated form.
type fileConfig struct {
	ServerURL      string `json:"serverUrl"`
	APIKey         string `json:"apiKey"`
	StatusInterval string `json:"statusInterval"`
	LogLevel       string `json:"logLevel"`
}

// Load reads and validates the config file at path.
func Load(path string) (Config, error) {
	file, err := os.Open(path)
	if err != nil {
		return Config{}, fmt.Errorf("open config: %w", err)
	}
	defer file.Close()

	raw := fileConfig{}

	dec := json.NewDecoder(file)
	dec.DisallowUnknownFields()

	if err := dec.Decode(&raw); err != nil {
		return Config{}, fmt.Errorf("decode config: %w", err)
	}

	return parse(raw)
}

func parse(raw fileConfig) (Config, error) {
	var errs []error

	serverURL, err := url.Parse(raw.ServerURL)
	switch {
	case err != nil:
		errs = append(errs, fmt.Errorf("serverUrl: %w", err))
	case serverURL.Scheme != "ws" && serverURL.Scheme != "wss":
		errs = append(errs, errors.New(`serverUrl: scheme must be "ws" or "wss"`))
	case serverURL.Host == "":
		errs = append(errs, errors.New("serverUrl: missing host"))
	}

	if raw.APIKey == "" {
		errs = append(errs, errors.New("apiKey: required"))
	}

	interval, err := time.ParseDuration(raw.StatusInterval)
	switch {
	case err != nil:
		errs = append(errs, fmt.Errorf("statusInterval: %w", err))
	case interval <= 0:
		errs = append(errs, errors.New("statusInterval: must be positive"))
	}

	var level slog.Level
	if err := level.UnmarshalText([]byte(raw.LogLevel)); err != nil {
		errs = append(errs, fmt.Errorf("logLevel: %w", err))
	}

	if err := errors.Join(errs...); err != nil {
		return Config{}, err
	}

	return Config{
		ServerURL:      raw.ServerURL,
		APIKey:         raw.APIKey,
		StatusInterval: interval,
		LogLevel:       level,
	}, nil
}
