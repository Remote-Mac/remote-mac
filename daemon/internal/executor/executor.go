package executor

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"os/exec"
	"path/filepath"
	"slices"
	"syscall"
	"time"
)

const (
	DefaultTimeout = time.Second
	// After SIGTERM on timeout, wait this long before sending SIGKILL.
	killGrace = 2 * time.Second
	maxOutput = 4 << 10
)

// Command is an argv-style invocation. There is no shell involved, so arguments need no quoting and cannot be injected
// into.
type Command struct {
	Path    string   // absolute path to the binary
	Args    []string // arguments
	Timeout time.Duration
	OKCodes []int // exit codes counted as success
}

type Result struct {
	ExitCode int    // -1 if the process did not start or was killed by a signal
	Output   string // stdout and stderr interleaved, truncated to maxOutput
}

// Executor runs commands strictly one at a time.
type Executor struct {
	sem chan struct{}
}

func New() *Executor {
	return &Executor{sem: make(chan struct{}, 1)}
}

// Run executes c, waiting for any running command to finish first. The timeout covers only the execution time. A
// non-success exit code, a timeout, or a start failure return an error; the Result is still filled in as far as
// possible. Arguments are not included in errors, as they may contain secrets.
func (e *Executor) Run(ctx context.Context, c Command) (Result, error) {
	select {
	case e.sem <- struct{}{}:
	case <-ctx.Done():
		return Result{ExitCode: -1}, ctx.Err()
	}
	defer func() { <-e.sem }()

	timeout := c.Timeout
	if timeout == 0 {
		timeout = DefaultTimeout
	}

	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	name := filepath.Base(c.Path)
	out := &limitedBuffer{max: maxOutput}

	cmd := exec.CommandContext(ctx, c.Path, c.Args...)
	cmd.Cancel = func() error { return cmd.Process.Signal(syscall.SIGTERM) }
	cmd.WaitDelay = killGrace
	cmd.Stdout = out
	cmd.Stderr = out

	err := cmd.Run()

	res := Result{ExitCode: -1, Output: out.String()}
	if cmd.ProcessState != nil {
		res.ExitCode = cmd.ProcessState.ExitCode()
	}

	if err == nil {
		return res, nil
	}

	if ctx.Err() != nil {
		return res, fmt.Errorf("%s: %w", name, ctx.Err())
	}

	if _, ok := errors.AsType[*exec.ExitError](err); !ok {
		return res, fmt.Errorf("%s: %w", name, err)
	}

	okCodes := c.OKCodes
	if okCodes == nil {
		okCodes = []int{0}
	}

	if slices.Contains(okCodes, res.ExitCode) {
		return res, nil
	}

	return res, fmt.Errorf("%s: exit code %d", name, res.ExitCode)
}

// limitedBuffer keeps the first max bytes and silently discards the rest.
type limitedBuffer struct {
	buf bytes.Buffer
	max int
}

func (b *limitedBuffer) Write(p []byte) (int, error) {
	if room := b.max - b.buf.Len(); room > 0 {
		b.buf.Write(p[:min(room, len(p))])
	}

	return len(p), nil
}

func (b *limitedBuffer) String() string { return b.buf.String() }
