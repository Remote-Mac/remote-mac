package wsclient

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"sync"
	"time"

	"github.com/coder/websocket"
	"github.com/google/uuid"
	"golang.org/x/sync/errgroup"
)

const (
	ackTimeout   = 5 * time.Second
	writeTimeout = 5 * time.Second
	cmdQueueSize = 8
)

var ErrAckTimeout = errors.New("no ACK received in time")

// NackError means the peer acknowledged the request with ok=false.
type NackError struct{ Reason string }

func (e *NackError) Error() string { return "request rejected: " + e.Reason }

// Handler processes a server command. A non-nil error is sent back as a negative ACK. Handlers run one at a time, in
// arrival order.
type Handler func(ctx context.Context, msgType string, payload json.RawMessage) error

// StatusFunc builds the next status payload. onACK is called after the server acknowledged the report with ok=true.
type StatusFunc func(ctx context.Context) (payload any, onACK func())

// session is the state of an established connection.
type session struct {
	conn           *websocket.Conn
	handler        Handler
	statusInterval time.Duration
	cmds           chan Envelope
	status         StatusFunc
	mu             sync.Mutex
	pending        map[string]chan AckPayload
}

func newSession(conn *websocket.Conn, handler Handler, statusInterval time.Duration, status StatusFunc) *session {
	return &session{
		conn:           conn,
		handler:        handler,
		statusInterval: statusInterval,
		cmds:           make(chan Envelope, cmdQueueSize),
		status:         status,
		pending:        make(map[string]chan AckPayload),
	}
}

// run blocks until the connection ends. If any goroutine fails, the shared context is cancelled and the others stop;
// the first error (the root cause) is returned.
func (s *session) run(ctx context.Context) error {
	g, ctx := errgroup.WithContext(ctx)

	g.Go(func() error { return s.readLoop(ctx) })
	g.Go(func() error { return s.commandLoop(ctx) })
	g.Go(func() error { return s.statusLoop(ctx) })

	return g.Wait()
}

func (s *session) readLoop(ctx context.Context) error {
	for {
		_, data, err := s.conn.Read(ctx)
		if err != nil {
			return fmt.Errorf("read: %w", err)
		}

		var env Envelope
		if err := json.Unmarshal(data, &env); err != nil || env.Type == "" || env.ID == "" {
			slog.Warn("ignoring malformed message")
			continue
		}

		slog.Debug("message received", "type", env.Type, "id", env.ID)

		if env.Type == "ack" {
			s.resolve(env)
			continue
		}

		select {
		case s.cmds <- env:
		default:
			slog.Warn("command queue full", "type", env.Type, "id", env.ID)

			if err := s.respond(ctx, env.ID, errors.New("busy")); err != nil {
				return err
			}
		}
	}
}

// resolve delivers an incoming ACK to the request waiting for it.
func (s *session) resolve(env Envelope) {
	var ack AckPayload
	if err := json.Unmarshal(env.Payload, &ack); err != nil {
		slog.Warn("ignoring malformed ACK", "id", env.ID)
		return
	}

	s.mu.Lock()
	ch, ok := s.pending[env.ID]
	delete(s.pending, env.ID)
	s.mu.Unlock()

	if !ok {
		slog.Debug("ignoring unknown or late ACK", "id", env.ID)
		return
	}

	ch <- ack
}

func (s *session) commandLoop(ctx context.Context) error {
	for {
		select {
		case <-ctx.Done():
			return ctx.Err()

		case env := <-s.cmds:
			err := s.handler(ctx, env.Type, env.Payload)
			if err != nil {
				slog.Warn("command failed", "type", env.Type, "id", env.ID, "err", err)
			}

			// A failed ACK write means the connection is broken.
			if err := s.respond(ctx, env.ID, err); err != nil {
				return err
			}
		}
	}
}

func (s *session) statusLoop(ctx context.Context) error {
	ticker := time.NewTicker(s.statusInterval)
	defer ticker.Stop()

	for {
		if err := s.reportStatus(ctx); err != nil {
			return err
		}

		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-ticker.C:
		}
	}
}

func (s *session) reportStatus(ctx context.Context) error {
	payload, onACK := s.status(ctx)

	err := s.request(ctx, "status", payload)

	var nack *NackError

	switch {
	case err == nil:
		onACK()
		slog.Debug("status acknowledged")
		return nil

	case errors.As(err, &nack):
		// The server answered, so the connection works.
		slog.Warn("server rejected status report", "reason", nack.Reason)
		return nil

	default:
		// Timeout or write failure, so assume the connection is dead.
		return fmt.Errorf("status report: %w", err)
	}
}

// request sends a message and waits for its ACK. It returns ErrAckTimeout, a *NackError, or a transport/context error.
func (s *session) request(ctx context.Context, msgType string, payload any) error {
	id := uuid.NewString()
	ch := make(chan AckPayload, 1)

	s.mu.Lock()
	s.pending[id] = ch
	s.mu.Unlock()

	defer func() {
		s.mu.Lock()
		delete(s.pending, id)
		s.mu.Unlock()
	}()

	ctx, cancel := context.WithTimeout(ctx, ackTimeout)
	defer cancel()

	if err := s.send(ctx, msgType, id, payload); err != nil {
		return err
	}

	select {
	case ack := <-ch:
		if !ack.OK {
			reason := "unspecified error"
			if ack.Error != nil {
				reason = *ack.Error
			}

			return &NackError{Reason: reason}
		}

		return nil

	case <-ctx.Done():
		if errors.Is(ctx.Err(), context.DeadlineExceeded) {
			return ErrAckTimeout
		}

		return ctx.Err()
	}
}

// respond ACKs the message `id`.
func (s *session) respond(ctx context.Context, id string, cause error) error {
	ack := AckPayload{OK: cause == nil}

	if cause != nil {
		msg := cause.Error()
		ack.Error = &msg
	}

	return s.send(ctx, "ack", id, ack)
}

func (s *session) send(ctx context.Context, msgType, id string, payload any) error {
	raw, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("marshal payload: %w", err)
	}

	data, err := json.Marshal(Envelope{
		Version: ProtocolVersion,
		Type:    msgType,
		ID:      id,
		Payload: raw,
	})
	if err != nil {
		return fmt.Errorf("marshal envelope: %w", err)
	}

	ctx, cancel := context.WithTimeout(ctx, writeTimeout)
	defer cancel()

	if err := s.conn.Write(ctx, websocket.MessageText, data); err != nil {
		return fmt.Errorf("write %s: %w", msgType, err)
	}

	return nil
}
