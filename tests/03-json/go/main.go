package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
)

type Event struct {
	ID        uint64   `json:"id"`
	Timestamp uint64   `json:"timestamp"`
	Service   string   `json:"service"`
	Level     string   `json:"level"`
	Status    uint32   `json:"status"`
	LatencyUs uint64   `json:"latency_us"`
	BytesIn   uint64   `json:"bytes_in"`
	BytesOut  uint64   `json:"bytes_out"`
	OK        bool     `json:"ok"`
	Score     float64  `json:"score"`
	Tags      []string `json:"tags"`
	Message   string   `json:"message"`
}

type Batch struct {
	BatchID string  `json:"batch_id"`
	Region  string  `json:"region"`
	Events  []Event `json:"events"`
}

func main() {
	if len(os.Args) < 3 {
		fmt.Fprintln(os.Stderr, "usage: go_json <events.json> <small_docs.ndjson> [--verify-out <path>]")
		os.Exit(1)
	}
	verifyOut := ""
	if len(os.Args) >= 5 && os.Args[3] == "--verify-out" {
		verifyOut = os.Args[4]
	}

	largeBytes, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	var batch Batch
	if err := json.Unmarshal(largeBytes, &batch); err != nil {
		panic(err)
	}

	var largeBytesIn, largeBytesOut, largeLatencyUs, largeErrors, largeScoreQ uint64
	for i := range batch.Events {
		ev := &batch.Events[i]
		largeBytesIn += ev.BytesIn
		largeBytesOut += ev.BytesOut
		largeLatencyUs += ev.LatencyUs
		if ev.Status >= 500 {
			largeErrors++
		}
		largeScoreQ += uint64(ev.Score*4.0 + 0.5)
	}

	reser, err := json.Marshal(&batch)
	if err != nil {
		panic(err)
	}
	if verifyOut != "" {
		if err := os.WriteFile(verifyOut, reser, 0644); err != nil {
			panic(err)
		}
	}

	smallBytes, err := os.ReadFile(os.Args[2])
	if err != nil {
		panic(err)
	}
	var smallCount, smallBytesIn, smallErrors, smallReserializedBytes uint64
	for _, line := range bytes.Split(smallBytes, []byte{'\n'}) {
		if len(line) == 0 {
			continue
		}
		var ev Event
		if err := json.Unmarshal(line, &ev); err != nil {
			panic(err)
		}
		smallCount++
		smallBytesIn += ev.BytesIn
		if ev.Status >= 500 {
			smallErrors++
		}
		s, err := json.Marshal(&ev)
		if err != nil {
			panic(err)
		}
		smallReserializedBytes += uint64(len(s))
	}

	fmt.Printf("large_count=%d large_bytes_in=%d large_bytes_out=%d large_latency_us=%d large_errors=%d large_score_q=%d large_reserialized_bytes=%d small_count=%d small_bytes_in=%d small_errors=%d small_reserialized_bytes=%d\n",
		len(batch.Events),
		largeBytesIn,
		largeBytesOut,
		largeLatencyUs,
		largeErrors,
		largeScoreQ,
		len(reser),
		smallCount,
		smallBytesIn,
		smallErrors,
		smallReserializedBytes,
	)
}
