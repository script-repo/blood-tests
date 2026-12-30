package main

import (
	"bufio"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"net"
	"net/http"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type Token struct {
	Stream int   `json:"stream"`
	Seq    int   `json:"seq"`
	TsNs   int64 `json:"ts_ns"`
}

func runUpstream(addr string) {
	mux := http.NewServeMux()
	mux.HandleFunc("/v1/stream", func(w http.ResponseWriter, r *http.Request) {
		q := r.URL.Query()
		id, _ := strconv.Atoi(q.Get("id"))
		chunks, _ := strconv.Atoi(q.Get("chunks"))
		intervalMs, _ := strconv.Atoi(q.Get("interval_ms"))
		if chunks <= 0 {
			chunks = 200
		}
		if intervalMs <= 0 {
			intervalMs = 100
		}
		w.Header().Set("Content-Type", "text/event-stream")
		w.Header().Set("Cache-Control", "no-cache")
		w.WriteHeader(http.StatusOK)
		flusher, ok := w.(http.Flusher)
		if !ok {
			return
		}
		flusher.Flush()
		ticker := time.NewTicker(time.Duration(intervalMs) * time.Millisecond)
		defer ticker.Stop()
		ctx := r.Context()
		for seq := 0; seq < chunks; seq++ {
			if seq > 0 {
				select {
				case <-ctx.Done():
					return
				case <-ticker.C:
				}
			}
			line := fmt.Sprintf("data: {\"stream\":%d,\"seq\":%d,\"ts_ns\":%d}\n\n", id, seq, time.Now().UnixNano())
			if _, err := w.Write([]byte(line)); err != nil {
				return
			}
			flusher.Flush()
		}
	})
	mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		w.Write([]byte("ok\n"))
	})
	srv := &http.Server{
		Addr:              addr,
		Handler:           mux,
		ReadHeaderTimeout: 10 * time.Second,
	}
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		fmt.Fprintf(os.Stderr, "upstream listen %s: %v\n", addr, err)
		os.Exit(1)
	}
	fmt.Printf("UPSTREAM_READY %s\n", addr)
	os.Stdout.Sync()
	if err := srv.Serve(ln); err != nil && err != http.ErrServerClosed {
		fmt.Fprintf(os.Stderr, "upstream serve: %v\n", err)
		os.Exit(1)
	}
}

type Result struct {
	Streams        int     `json:"streams"`
	PassedStreams  int     `json:"passed_streams"`
	PeakOpen       int64   `json:"peak_open"`
	TotalTokens    int64   `json:"total_tokens"`
	ExpectedTokens int64   `json:"expected_tokens"`
	ElapsedS       float64 `json:"elapsed_s"`
	LatencyP50Ms   float64 `json:"latency_p50_ms"`
	LatencyP95Ms   float64 `json:"latency_p95_ms"`
	LatencyP99Ms   float64 `json:"latency_p99_ms"`
	LatencyMaxMs   float64 `json:"latency_max_ms"`
	Verified       bool    `json:"verified"`
	FirstError     string  `json:"first_error,omitempty"`
}

func runClient(proxyURL string, streams, chunks, intervalMs, rampWindow int) {
	tr := &http.Transport{
		MaxIdleConns:        streams + 64,
		MaxIdleConnsPerHost: streams + 64,
		MaxConnsPerHost:     0,
		DisableCompression:  true,
		DialContext: (&net.Dialer{
			Timeout:   15 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
	}
	client := &http.Client{Transport: tr}

	var (
		openNow       atomic.Int64
		peakOpen      atomic.Int64
		passedStreams atomic.Int64
		totalTokens   atomic.Int64
		errOnce       sync.Once
		firstErr      string
	)
	setErr := func(msg string) {
		errOnce.Do(func() { firstErr = msg })
	}

	sem := make(chan struct{}, rampWindow)
	latencies := make([][]int64, streams)
	t0 := time.Now()
	var wg sync.WaitGroup
	wg.Add(streams)

	for id := 0; id < streams; id++ {
		latencies[id] = make([]int64, 0, chunks)
		sem <- struct{}{}
		go func(streamID int) {
			defer wg.Done()
			url := fmt.Sprintf("%s/v1/stream?id=%d&chunks=%d&interval_ms=%d", proxyURL, streamID, chunks, intervalMs)
			req, err := http.NewRequestWithContext(context.Background(), "GET", url, nil)
			if err != nil {
				<-sem
				setErr(fmt.Sprintf("stream %d req: %v", streamID, err))
				return
			}
			resp, err := client.Do(req)
			<-sem
			if err != nil {
				setErr(fmt.Sprintf("stream %d do: %v", streamID, err))
				return
			}
			defer resp.Body.Close()
			if resp.StatusCode != 200 {
				setErr(fmt.Sprintf("stream %d status=%d", streamID, resp.StatusCode))
				return
			}
			cur := openNow.Add(1)
			for {
				old := peakOpen.Load()
				if cur <= old || peakOpen.CompareAndSwap(old, cur) {
					break
				}
			}
			defer openNow.Add(-1)

			sc := bufio.NewScanner(resp.Body)
			buf := make([]byte, 0, 4096)
			sc.Buffer(buf, 65536)
			expectedSeq := 0
			localLat := latencies[streamID]
			for sc.Scan() {
				line := sc.Text()
				if !strings.HasPrefix(line, "data: ") {
					continue
				}
				nowNs := time.Now().UnixNano()
				var tok Token
				if err := json.Unmarshal([]byte(line[6:]), &tok); err != nil {
					setErr(fmt.Sprintf("stream %d json: %v", streamID, err))
					return
				}
				if tok.Stream != streamID || tok.Seq != expectedSeq {
					setErr(fmt.Sprintf("stream %d mismatch: got stream=%d seq=%d expected seq=%d", streamID, tok.Stream, tok.Seq, expectedSeq))
					return
				}
				lat := nowNs - tok.TsNs
				if lat < 0 {
					lat = 0
				}
				localLat = append(localLat, lat)
				expectedSeq++
				totalTokens.Add(1)
			}
			if err := sc.Err(); err != nil {
				setErr(fmt.Sprintf("stream %d scan: %v", streamID, err))
				return
			}
			if expectedSeq != chunks {
				setErr(fmt.Sprintf("stream %d short: got %d/%d", streamID, expectedSeq, chunks))
				return
			}
			latencies[streamID] = localLat
			passedStreams.Add(1)
		}(id)
	}
	wg.Wait()
	elapsed := time.Since(t0).Seconds()

	all := make([]int64, 0, totalTokens.Load())
	for _, s := range latencies {
		all = append(all, s...)
	}
	sort.Slice(all, func(i, j int) bool { return all[i] < all[j] })
	pct := func(p float64) float64 {
		if len(all) == 0 {
			return 0
		}
		idx := int(float64(len(all)-1) * p)
		return float64(all[idx]) / 1e6
	}

	expTok := int64(streams) * int64(chunks)
	passed := int(passedStreams.Load())
	res := Result{
		Streams:        streams,
		PassedStreams:  passed,
		PeakOpen:       peakOpen.Load(),
		TotalTokens:    totalTokens.Load(),
		ExpectedTokens: expTok,
		ElapsedS:       elapsed,
		LatencyP50Ms:   pct(0.50),
		LatencyP95Ms:   pct(0.95),
		LatencyP99Ms:   pct(0.99),
		LatencyMaxMs:   pct(1.0),
		Verified:       passed == streams && totalTokens.Load() == expTok && peakOpen.Load() == int64(streams),
		FirstError:     firstErr,
	}
	out, _ := json.Marshal(res)
	fmt.Println(string(out))
	if !res.Verified {
		os.Exit(1)
	}
}

func main() {
	mode := flag.String("mode", "client", "upstream or client")
	addr := flag.String("addr", "127.0.0.1:19000", "upstream listen addr")
	proxy := flag.String("proxy", "http://127.0.0.1:18080", "proxy base URL")
	streams := flag.Int("streams", 1024, "concurrent streams")
	chunks := flag.Int("chunks", 250, "tokens per stream")
	intervalMs := flag.Int("interval-ms", 100, "ms between tokens")
	ramp := flag.Int("ramp", 64, "concurrent dial window")
	flag.Parse()

	if *mode == "upstream" {
		runUpstream(*addr)
	} else {
		runClient(*proxy, *streams, *chunks, *intervalMs, *ramp)
	}
}
