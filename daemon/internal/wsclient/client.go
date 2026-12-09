package wsclient

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"math/rand/v2"
	"net/http"
	"time"

	"github.com/coder/websocket"
)

// Close codes sent by the server.
const (
	closeReplaced         websocket.StatusCode = 4001
	closeRevoked          websocket.StatusCode = 4002
	closeHeartbeatTimeout websocket.StatusCode = 4003
)

const (
	baseDelay = time.Second
	maxDelay  = 5 * time.Minute

	// A connection must stay up this long before the backoff is reset, so a server that accepts and immediately drops
	// us is not hammered.
	healthyUptime = 30 * time.Second
)

// ErrRejected means the server refused the credentials (HTTP 403).
var ErrRejected = errors.New("server rejected credentials")

type Client struct {
	url            string
	apiKey         string
	statusInterval time.Duration
	handler        Handler
	status         StatusFunc
}

func New(serverURL string, apiKey string, statusInterval time.Duration, handler Handler, status StatusFunc) *Client {
	return &Client{
		url:            serverURL,
		apiKey:         apiKey,
		statusInterval: statusInterval,
		handler:        handler,
		status:         status,
	}
}

// Run connects and reconnects until ctx is cancelled, then returns ctx.Err().
func (client *Client) Run(ctx context.Context) error {
	var attempt uint = 0

	for {
		uptime, err := client.session(ctx)
		if ctx.Err() != nil {
			return ctx.Err()
		}

		if uptime >= healthyUptime {
			attempt = 0
		}

		var delay time.Duration

		switch {
		case errors.Is(err, ErrRejected), websocket.CloseStatus(err) == closeRevoked:
			slog.Error("credentials rejected, check the API key", "err", err)

			delay = maxDelay

		default:
			delay = backoff(attempt)
			attempt++

			slog.Warn("disconnected",
				"err", err,
				"closeCode", websocket.CloseStatus(err),
				"uptime", uptime,
				"retryIn", delay,
			)
		}

		if !sleep(ctx, delay) {
			return ctx.Err()
		}
	}
}

// session runs one connection and returns how long it was established (zero if the dial failed) and the reason it
// ended.
func (client *Client) session(ctx context.Context) (time.Duration, error) {
	slog.Info("connecting", "url", client.url)

	opts := &websocket.DialOptions{
		HTTPHeader: http.Header{
			"Authorization": []string{"Bearer " + client.apiKey},
		},
	}

	conn, resp, err := websocket.Dial(ctx, client.url, opts)
	if err != nil {
		if (resp != nil) && (resp.StatusCode == http.StatusForbidden) {
			return 0, fmt.Errorf("%w: %w", ErrRejected, err)
		}

		return 0, fmt.Errorf("dial: %w", err)
	}
	defer conn.CloseNow()

	slog.Info("connected")

	started := time.Now()
	err = newSession(conn, client.handler, client.statusInterval, client.status).run(ctx)

	return time.Since(started), err
}

// backoff returns an exponentially growing delay with full jitter:
// uniform in [0, min(maxDelay, baseDelay * 2^attempt)).
func backoff(attempt uint) time.Duration {
	mult := time.Duration(uint32(1) << min(attempt, 31))
	ceiling := min(baseDelay*mult, maxDelay)
	return rand.N(ceiling)
}

// sleep waits for d or until ctx is cancelled. It returns false on cancel.
func sleep(ctx context.Context, d time.Duration) bool {
	t := time.NewTimer(d)
	defer t.Stop()

	select {
	case <-ctx.Done():
		return false
	case <-t.C:
		return true
	}
}
