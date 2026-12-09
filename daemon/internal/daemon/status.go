package daemon

import (
	"context"
	"log/slog"
	"strings"

	"github.com/google/uuid"

	"remote-mac/daemon/internal/executor"
	"remote-mac/daemon/internal/logbuf"
)

const (
	maxLogsPerReport = 128
)

type StatusPayload struct {
	BootID   string         `json:"bootID"`
	RemoteID *string        `json:"remoteID"`
	Logs     []logbuf.Entry `json:"logs"`
}

type StatusReporter struct {
	bootID  string
	handler *Handler
	exec    *executor.Executor
	logs    *logbuf.Buffer
}

func NewStatusReporter(h *Handler, exec *executor.Executor, logs *logbuf.Buffer) *StatusReporter {
	return &StatusReporter{bootID: uuid.NewString(), handler: h, exec: exec, logs: logs}
}

// Report implements wsclient.StatusFunc.
func (r *StatusReporter) Report(ctx context.Context) (any, func()) {
	res, err := r.exec.Run(ctx, executor.GetRemoteID())
	if err != nil {
		slog.Warn("could not get remote ID", "err", err)
	}

	id := strings.TrimSpace(res.Output)

	logs := r.logs.Peek(maxLogsPerReport)

	payload := StatusPayload{
		BootID:   r.bootID,
		RemoteID: nil,
		Logs:     logs,
	}
	if id == "" {
		slog.Warn("got an empty remote ID")
	} else {
		payload.RemoteID = &id
	}

	onACK := func() {
		if n := len(logs); n > 0 {
			r.logs.DiscardThrough(logs[n-1].Seq)
		}
	}

	return payload, onACK
}
