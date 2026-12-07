package daemon

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"sync"
	"time"

	"remote-mac/daemon/internal/executor"
)

// SetReservationPayload is the payload of the set-reservation command.
type SetReservationPayload struct {
	ID       *string    `json:"id"`
	Start    *time.Time `json:"start"`
	End      *time.Time `json:"end"`
	Password *string    `json:"password"`
}

type Reservation struct {
	ID       *string
	Start    *time.Time
	End      *time.Time
	Password *string
}

type Handler struct {
	exec *executor.Executor
	// mu serializes all state changes.
	mu     sync.Mutex
	active *Reservation
}

func NewHandler(exec *executor.Executor) *Handler {
	return &Handler{exec: exec}
}

// Handle implements wsclient.Handler.
func (h *Handler) Handle(ctx context.Context, msgType string, payload json.RawMessage) error {
	switch msgType {
	case "set-reservation":
		return h.setReservation(ctx, payload)
	default:
		return fmt.Errorf("unknown message type %q", msgType)
	}
}

func (h *Handler) setReservation(ctx context.Context, payload json.RawMessage) error {
	var cmd SetReservationPayload
	if err := json.Unmarshal(payload, &cmd); err != nil {
		return fmt.Errorf("invalid payload: %w", err)
	}

	slog.Info("set-reservation received",
		"id", deref(cmd.ID),
		"start", deref(cmd.Start),
		"end", deref(cmd.End),
		"passwordSet", cmd.Password != nil,
	)

	h.mu.Lock()
	defer h.mu.Unlock()

	switch {
	case (cmd.Start == nil) && (cmd.End == nil):
		r := Reservation{ID: cmd.ID, Start: cmd.Start, End: cmd.End, Password: cmd.Password}
		return h.end(ctx, r)

	case (cmd.ID != nil) && (cmd.Start != nil) && (cmd.End != nil) && (cmd.Password != nil):
		r := Reservation{ID: cmd.ID, Start: cmd.Start, End: cmd.End, Password: cmd.Password}
		return h.start(ctx, r)

	default:
		return errors.New("invalid payload shape")
	}
}

func (h *Handler) start(ctx context.Context, r Reservation) error {
	switch {
	case (h.active != nil) && (*h.active.ID != *r.ID):
		return fmt.Errorf("conflict: reservation %s is active", *h.active.ID)

	case (h.active == nil) && (r.Password == nil):
		return errors.New("password is required for a new reservation")
	}

	if err := h.setPassword(ctx, *r.Password); err != nil {
		return err
	}

	// Sleep for a second so the password is set correctly
	time.Sleep(time.Second)

	if _, err := h.exec.Run(ctx, executor.KillFullMatching("RustDesk --server")); err != nil {
		return fmt.Errorf("abort connection: %w", err)
	}

	h.active = &r

	slog.Info("reservation started", "id", deref(r.ID), "start", deref(r.Start), "end", deref(r.End))

	return nil
}

func (h *Handler) end(ctx context.Context, r Reservation) error {
	if r.Password == nil {
		return errors.New("password is required when ending a reservation")
	}

	if err := h.setPassword(ctx, *r.Password); err != nil {
		return err
	}

	// Sleep for a second so the password is set correctly
	time.Sleep(time.Second)

	if _, err := h.exec.Run(ctx, executor.KillFullMatching("RustDesk --server")); err != nil {
		return fmt.Errorf("abort connection: %w", err)
	}

	h.active = nil

	slog.Info("reservation ended", "id", deref(r.ID), "start", deref(r.Start), "end", deref(r.End))

	return nil
}

func (h *Handler) setPassword(ctx context.Context, password string) error {
	if _, err := h.exec.Run(ctx, executor.SetPassword(password)); err != nil {
		return fmt.Errorf("set password: %w", err)
	}

	return nil
}

func deref[T any](p *T) any {
	if p == nil {
		return nil
	}

	return *p
}
