package daemon

import (
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"time"
)

// SetReservationPayload is the payload of the set-reservation command.
type SetReservationPayload struct {
	ID       *string    `json:"id"`
	Start    *time.Time `json:"start"`
	End      *time.Time `json:"end"`
	Password *string    `json:"password"`
}

// HandleCommand is a stub: it only validates and logs the command.
// TODO: Replace the stub with an actual implementation.
func HandleCommand(_ context.Context, msgType string, payload json.RawMessage) error {
	switch msgType {
	case "set-reservation":
		var cmd SetReservationPayload
		if err := json.Unmarshal(payload, &cmd); err != nil {
			return fmt.Errorf("invalid payload: %w", err)
		}

		slog.Info("set-reservation received (stub)",
			"id", deref(cmd.ID),
			"start", deref(cmd.Start),
			"end", deref(cmd.End),
			"passwordSet", cmd.Password != nil,
		)

		return nil

	default:
		return fmt.Errorf("unknown message type %q", msgType)
	}
}

func deref[T any](p *T) any {
	if p == nil {
		return nil
	}

	return *p
}
