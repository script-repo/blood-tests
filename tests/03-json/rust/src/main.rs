use serde::{Deserialize, Serialize};
use std::env;
use std::fs;

#[derive(Serialize, Deserialize)]
struct Event {
    id: u64,
    timestamp: u64,
    service: String,
    level: String,
    status: u32,
    latency_us: u64,
    bytes_in: u64,
    bytes_out: u64,
    ok: bool,
    score: f64,
    tags: Vec<String>,
    message: String,
}

#[derive(Serialize, Deserialize)]
struct Batch {
    batch_id: String,
    region: String,
    events: Vec<Event>,
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: rust_json <events.json> <small_docs.ndjson> [--verify-out <path>]");
        std::process::exit(1);
    }
    let verify_out = if args.len() >= 5 && args[3] == "--verify-out" {
        Some(args[4].as_str())
    } else {
        None
    };

    let large_bytes = fs::read(&args[1]).expect("read large");
    let batch: Batch = serde_json::from_slice(&large_bytes).expect("parse large");

    let large_count = batch.events.len() as u64;
    let mut large_bytes_in = 0u64;
    let mut large_bytes_out = 0u64;
    let mut large_latency_us = 0u64;
    let mut large_errors = 0u64;
    let mut large_score_q = 0u64;
    for ev in &batch.events {
        large_bytes_in += ev.bytes_in;
        large_bytes_out += ev.bytes_out;
        large_latency_us += ev.latency_us;
        if ev.status >= 500 {
            large_errors += 1;
        }
        large_score_q += (ev.score * 4.0 + 0.5) as u64;
    }

    let reser = serde_json::to_vec(&batch).expect("encode large");
    let large_reserialized_bytes = reser.len();
    if let Some(vp) = verify_out {
        fs::write(vp, &reser).expect("write verify");
    }

    let small_text = fs::read_to_string(&args[2]).expect("read small");
    let mut small_count = 0u64;
    let mut small_bytes_in = 0u64;
    let mut small_errors = 0u64;
    let mut small_reserialized_bytes = 0usize;
    for line in small_text.lines() {
        if line.is_empty() {
            continue;
        }
        let ev: Event = serde_json::from_str(line).expect("parse small");
        small_count += 1;
        small_bytes_in += ev.bytes_in;
        if ev.status >= 500 {
            small_errors += 1;
        }
        let s = serde_json::to_vec(&ev).expect("encode small");
        small_reserialized_bytes += s.len();
    }

    println!(
        "large_count={} large_bytes_in={} large_bytes_out={} large_latency_us={} large_errors={} large_score_q={} large_reserialized_bytes={} small_count={} small_bytes_in={} small_errors={} small_reserialized_bytes={}",
        large_count,
        large_bytes_in,
        large_bytes_out,
        large_latency_us,
        large_errors,
        large_score_q,
        large_reserialized_bytes,
        small_count,
        small_bytes_in,
        small_errors,
        small_reserialized_bytes
    );
}
