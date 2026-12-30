package quota

import (
	"fmt"
	"os"
	"strconv"
	"strings"
	"time"
)

type Decision struct {
	Allowed     bool
	Remaining   uint64
	RetryAfterS uint64
}

// SCAFFOLD:BEGIN
type FileSystem interface {
	ReadText(path string) (string, error)
	WriteText(path, content string) error
}

type Clock interface {
	NowSec() uint64
}

type RealFS struct{}

func (RealFS) ReadText(path string) (string, error) {
	b, err := os.ReadFile(path)
	return string(b), err
}

func (RealFS) WriteText(path, content string) error {
	return os.WriteFile(path, []byte(content), 0644)
}

type RealClock struct{}

func (RealClock) NowSec() uint64 {
	return uint64(time.Now().Unix())
}
// SCAFFOLD:END

func CheckQuota(fs FileSystem, clk Clock, cfgPath, logPath string) (Decision, error) {
	cfg, err := fs.ReadText(cfgPath)
	if err != nil {
		return Decision{}, err
	}
	parts := strings.Split(strings.TrimSpace(cfg), ",")
	maxReq, err := strconv.ParseUint(strings.TrimSpace(parts[0]), 10, 64)
	if err != nil {
		return Decision{}, err
	}
	windowS, err := strconv.ParseUint(strings.TrimSpace(parts[1]), 10, 64)
	if err != nil {
		return Decision{}, err
	}
	nowS := clk.NowSec()

	existing, _ := fs.ReadText(logPath)
	var kept []uint64
	oldest := nowS
	for _, line := range strings.Split(existing, "\n") {
		t := strings.TrimSpace(line)
		if t == "" {
			continue
		}
		ts, err := strconv.ParseUint(t, 10, 64)
		if err != nil {
			return Decision{}, err
		}
		if nowS >= ts && (nowS-ts) < windowS {
			kept = append(kept, ts)
			if ts < oldest {
				oldest = ts
			}
		}
	}

	if uint64(len(kept)) < maxReq {
		kept = append(kept, nowS)
		var b strings.Builder
		for _, ts := range kept {
			fmt.Fprintf(&b, "%d\n", ts)
		}
		if err := fs.WriteText(logPath, b.String()); err != nil {
			return Decision{}, err
		}
		return Decision{Allowed: true, Remaining: maxReq - uint64(len(kept))}, nil
	}
	elapsed := nowS - oldest
	retry := uint64(1)
	if windowS > elapsed {
		retry = windowS - elapsed
	}
	return Decision{Allowed: false, RetryAfterS: retry}, nil
}
