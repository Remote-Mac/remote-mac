package wsclient

import (
	"encoding/json"
)

const ProtocolVersion = 1

// Envelope is the frame shared by all messages in both directions.
type Envelope struct {
	Version int             `json:"v"`
	Type    string          `json:"type"`
	ID      string          `json:"id"`
	Payload json.RawMessage `json:"payload"`
}

type AckPayload struct {
	OK    bool    `json:"ok"`
	Error *string `json:"error"` // marshals to nil on success
}

type StatusPayload struct {
	ActiveReservationID *string `json:"active_reservation_id"`
}
