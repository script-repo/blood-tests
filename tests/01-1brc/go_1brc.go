// Idiomatic, optimized parallel Go implementation of the One Billion Row Challenge (1BRC).
// Uses mmap, chunked parallel workers (runtime.NumCPU()), fixed open-addressed hash tables,
// and exact integer round-half-toward-positive-infinity tenths formatting.
package main

import (
	"bufio"
	"bytes"
	"fmt"
	"os"
	"runtime"
	"sort"
	"strconv"
	"sync"
	"syscall"
)

const (
	tableBits = 14
	tableSize = 1 << tableBits
	tableMask = tableSize - 1
)

type entry struct {
	key   []byte
	sum   int64
	count int64
	min   int32
	max   int32
}

type workerTable struct {
	slots []entry
}

func newWorkerTable() *workerTable {
	return &workerTable{slots: make([]entry, tableSize)}
}

func (wt *workerTable) add(name []byte, temp int32, hash uint64) {
	idx := int(hash) & tableMask
	for {
		e := &wt.slots[idx]
		if e.count == 0 {
			cp := make([]byte, len(name))
			copy(cp, name)
			e.key = cp
			e.sum = int64(temp)
			e.count = 1
			e.min = temp
			e.max = temp
			return
		}
		if bytes.Equal(e.key, name) {
			e.sum += int64(temp)
			e.count++
			if temp < e.min {
				e.min = temp
			}
			if temp > e.max {
				e.max = temp
			}
			return
		}
		idx = (idx + 1) & tableMask
	}
}

func hashBytes(b []byte) uint64 {
	var h uint64 = 14695981039346656037
	for _, c := range b {
		h ^= uint64(c)
		h *= 1099511628211
	}
	return h ^ (h >> 33)
}

func processChunk(data []byte) *workerTable {
	wt := newWorkerTable()
	i := 0
	n := len(data)
	for i < n {
		start := i
		var h uint64 = 14695981039346656037
		for i < n && data[i] != ';' {
			h ^= uint64(data[i])
			h *= 1099511628211
			i++
		}
		if i >= n {
			break
		}
		name := data[start:i]
		i++ // skip ';'

		neg := false
		if data[i] == '-' {
			neg = true
			i++
		}
		var temp int32
		if data[i+1] == '.' {
			temp = int32(data[i]-'0')*10 + int32(data[i+2]-'0')
			i += 3
		} else {
			temp = int32(data[i]-'0')*100 + int32(data[i+1]-'0')*10 + int32(data[i+3]-'0')
			i += 4
		}
		if neg {
			temp = -temp
		}
		if i < n && data[i] == '\r' {
			i++
		}
		if i < n && data[i] == '\n' {
			i++
		}
		wt.add(name, temp, h^(h>>33))
	}
	return wt
}

func roundHalfTowardPosInf(sum, count int64) int64 {
	num := 2*sum + count
	den := 2 * count
	q := num / den
	r := num % den
	if r < 0 {
		q--
	}
	return q
}

func appendTenths(buf []byte, v int64) []byte {
	if v < 0 {
		buf = append(buf, '-')
		v = -v
	}
	buf = strconv.AppendInt(buf, v/10, 10)
	buf = append(buf, '.')
	buf = append(buf, byte('0'+v%10))
	return buf
}

func main() {
	path := "./measurements.txt"
	if len(os.Args) > 1 {
		path = os.Args[1]
	}
	f, err := os.Open(path)
	if err != nil {
		fmt.Fprintf(os.Stderr, "open: %v\n", err)
		os.Exit(1)
	}
	defer f.Close()

	st, err := f.Stat()
	if err != nil {
		fmt.Fprintf(os.Stderr, "stat: %v\n", err)
		os.Exit(1)
	}
	size := st.Size()
	if size == 0 {
		fmt.Println("{}")
		return
	}

	data, err := syscall.Mmap(int(f.Fd()), 0, int(size), syscall.PROT_READ, syscall.MAP_SHARED)
	if err != nil {
		fmt.Fprintf(os.Stderr, "mmap: %v\n", err)
		os.Exit(1)
	}
	defer syscall.Munmap(data)

	workers := runtime.NumCPU()
	if workers > 64 {
		workers = 64
	}
	if int64(workers) > size {
		workers = 1
	}

	bounds := make([]int, workers+1)
	bounds[0] = 0
	bounds[workers] = len(data)
	chunkSize := len(data) / workers
	for w := 1; w < workers; w++ {
		pos := w * chunkSize
		if pos <= bounds[w-1] {
			bounds[w] = bounds[w-1]
			continue
		}
		nl := bytes.IndexByte(data[pos:], '\n')
		if nl < 0 {
			bounds[w] = len(data)
		} else {
			bounds[w] = pos + nl + 1
		}
	}

	tables := make([]*workerTable, workers)
	var wg sync.WaitGroup
	for w := 0; w < workers; w++ {
		start, end := bounds[w], bounds[w+1]
		if start >= end {
			continue
		}
		wg.Add(1)
		go func(idx, s, e int) {
			defer wg.Done()
			tables[idx] = processChunk(data[s:e])
		}(w, start, end)
	}
	wg.Wait()

	merged := newWorkerTable()
	for _, wt := range tables {
		if wt == nil {
			continue
		}
		for i := range wt.slots {
			e := &wt.slots[i]
			if e.count == 0 {
				continue
			}
			h := hashBytes(e.key)
			idx := int(h) & tableMask
			for {
				dst := &merged.slots[idx]
				if dst.count == 0 {
					*dst = *e
					break
				}
				if bytes.Equal(dst.key, e.key) {
					dst.sum += e.sum
					dst.count += e.count
					if e.min < dst.min {
						dst.min = e.min
					}
					if e.max > dst.max {
						dst.max = e.max
					}
					break
				}
				idx = (idx + 1) & tableMask
			}
		}
	}

	out := make([]entry, 0, 512)
	for i := range merged.slots {
		if merged.slots[i].count > 0 {
			out = append(out, merged.slots[i])
		}
	}
	sort.Slice(out, func(i, j int) bool {
		return bytes.Compare(out[i].key, out[j].key) < 0
	})

	bw := bufio.NewWriterSize(os.Stdout, 64*1024)
	buf := make([]byte, 0, 32*1024)
	buf = append(buf, '{')
	for i, e := range out {
		if i > 0 {
			buf = append(buf, ',', ' ')
		}
		buf = append(buf, e.key...)
		buf = append(buf, '=')
		buf = appendTenths(buf, int64(e.min))
		buf = append(buf, '/')
		buf = appendTenths(buf, roundHalfTowardPosInf(e.sum, e.count))
		buf = append(buf, '/')
		buf = appendTenths(buf, int64(e.max))
	}
	buf = append(buf, '}', '\n')
	_, _ = bw.Write(buf)
	_ = bw.Flush()
}
