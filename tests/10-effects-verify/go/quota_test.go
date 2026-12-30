package quota

import (
	"errors"
	"testing"
)

// SCAFFOLD:BEGIN
type MemFS struct {
	files map[string]string
}

func NewMemFS() *MemFS {
	return &MemFS{files: make(map[string]string)}
}

func (m *MemFS) ReadText(path string) (string, error) {
	v, ok := m.files[path]
	if !ok {
		return "", errors.New("not found")
	}
	return v, nil
}

func (m *MemFS) WriteText(path, content string) error {
	m.files[path] = content
	return nil
}

type FixedClock struct {
	now uint64
}

func (c *FixedClock) NowSec() uint64 {
	return c.now
}
// SCAFFOLD:END

func TestCheckQuotaInMemory(t *testing.T) {
	fs := NewMemFS()
	clk := &FixedClock{now: 1000}
	_ = fs.WriteText("quota.cfg", "3,60\n")

	for i, wantRem := range []uint64{2, 1, 0} {
		d, err := CheckQuota(fs, clk, "quota.cfg", "hits.log")
		if err != nil || !d.Allowed || d.Remaining != wantRem {
			t.Fatalf("call %d: got %+v err=%v", i, d, err)
		}
	}
	d, err := CheckQuota(fs, clk, "quota.cfg", "hits.log")
	if err != nil || d.Allowed || d.RetryAfterS != 60 {
		t.Fatalf("4th call: got %+v err=%v", d, err)
	}
}
