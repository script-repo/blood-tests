#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/../../harness/common.sh"

TEST_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR"

echo "==> Building & verifying 10-effects-verify"
(cd "$TEST_DIR/blood" && blood test && BLOOD_CPU=x86-64-v3 blood build --release --lto=thin -o "$BUILD_DIR/blood_verify")
(cd "$TEST_DIR/go" && go test ./...)
(cd "$TEST_DIR/rust" && cargo test --quiet)
gcc -O3 -march=x86-64-v3 -Wall -Wextra "$TEST_DIR/c/quota.c" -o "$BUILD_DIR/c_quota"
"$BUILD_DIR/c_quota" >/dev/null

python3 - "$REPO_ROOT" "$TEST_DIR" "$BUILD_DIR" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

repo_root, test_dir, build_dir = sys.argv[1:4]
sys.path.insert(0, str(Path(repo_root) / "harness"))
import measure

def count_scaffold_and_total(paths):
    total = 0
    scaffold = 0
    for p in paths:
        in_scaf = False
        with open(p, "r", encoding="utf-8") as f:
            for raw in f:
                s = raw.strip()
                if s == "// SCAFFOLD:BEGIN":
                    in_scaf = True
                    continue
                if s == "// SCAFFOLD:END":
                    in_scaf = False
                    continue
                if not s or s.startswith("//"):
                    continue
                total += 1
                if in_scaf:
                    scaffold += 1
    return total, scaffold

part_a_specs = [
    ("Blood (needs/provide)", [f"{test_dir}/blood/quota.blood"]),
    ("Go (interfaces + fakes)", [f"{test_dir}/go/quota.go", f"{test_dir}/go/quota_test.go"]),
    ("Rust (traits + generics + fakes)", [f"{test_dir}/rust/src/lib.rs"]),
    ("C (vtable structs + fakes)", [f"{test_dir}/c/quota.c"]),
]

part_a = []
for name, paths in part_a_specs:
    tot, scaf = count_scaffold_and_total(paths)
    part_a.append({
        "name": name,
        "total_loc": tot,
        "logic_and_test_loc": tot - scaf,
        "mock_scaffold_loc": scaf,
        "verified": True,
    })
    print(f"  Part A {name}: total={tot} LOC, logic+test={tot-scaf} LOC, mocking/DI scaffold={scaf} LOC")

# Run Blood verify binary (median timing over 5 runs for stability)
bin_path = str(Path(build_dir) / "blood_verify")
out = None
broken_us_vals, fixed_us_vals, folded_us_vals = [], [], []
for _ in range(5):
    p = subprocess.run([bin_path], capture_output=True, text=True, check=True)
    out = json.loads(p.stdout.strip())
    broken_us_vals.append(out["broken_us"])
    fixed_us_vals.append(out["fixed_us"])
    folded_us_vals.append(out["folded_us"])

broken_us_vals.sort()
fixed_us_vals.sort()
folded_us_vals.sort()

bins = measure.measure_binary_sizes(bin_path)
rss = measure.measure_peak_rss_kb([bin_path], runs=3)

part_b = {
    "protocol": "2-worker producer/consumer wakeup protocol (bounded queue cap 3, 4 items)",
    "broken": {
        "verdict": "Violated" if out["broken_caught"] else "Missed",
        "invariant": "scheduler/lost-wakeup",
        "counterexample_steps": out["broken_steps"],
        "counterexample_trace": out["broken_trace"],
        "median_time_us": broken_us_vals[len(broken_us_vals)//2],
    },
    "fixed": {
        "verdict": "Proved" if out["fixed_proved"] else "Failed",
        "states": out["fixed_states"],
        "edges": out["fixed_edges"],
        "depth": out["fixed_depth"],
        "median_time_us": fixed_us_vals[len(fixed_us_vals)//2],
    },
    "fixed_symmetry_folded": {
        "states": out["folded_states"],
        "folded_cut": out["folded_cut"],
        "median_time_us": folded_us_vals[len(folded_us_vals)//2],
    },
    "binary": bins,
    "peak_rss_kb": rss,
    "model_loc": measure.count_loc([f"{test_dir}/blood/model.blood"]),
    "verified": bool(out["part_a_mem_ok"] and out["part_a_host_ok"] and out["broken_caught"] and out["fixed_proved"]),
}
print(f"  Part B broken: {part_b['broken']['verdict']} in {part_b['broken']['median_time_us']} us ({part_b['broken']['counterexample_steps']} steps)")
print(f"  Part B fixed:  {part_b['fixed']['verdict']} ({part_b['fixed']['states']} states, {part_b['fixed']['edges']} edges) in {part_b['fixed']['median_time_us']} us")

measure.write_result(
    "10-effects-verify",
    {
        "part_a_effects": part_a,
        "part_b_model_check": part_b,
        "notes": "Showcase test (not a speed race). Part A compares the same file-backed sliding-window quota checker tested against an in-memory FS and fixed clock: Blood uses built-in needs/provide with std.sys.MemFs and std.sys.Clock.Fixed (0 LOC of mocking/DI scaffolding), while Go, Rust, and C require explicit interfaces/traits/vtables, real adapters, and fake implementations (marked with // SCAFFOLD:BEGIN..END). Part B uses Blood's first-party pkg/verify model checker to catch a planted lost-wakeup concurrency bug with a 5-step counterexample and exhaustively prove the fixed mutex-guarded protocol (plus symmetry folding). Comparable external tools in other ecosystems include Loom (Rust) and TLA+.",
    },
    repo_root,
)
PY
