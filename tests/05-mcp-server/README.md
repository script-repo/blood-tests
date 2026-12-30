# Test 5: Tiny MCP Server over Stdio

Benchmarks a minimal 3-tool Model Context Protocol (MCP) server over newline-delimited JSON-RPC stdio (handshake protocol `2025-06-18`) across:
- **Blood:** first-party `pkg/mcp` + `pkg/mcp/stdio`
- **Rust:** official `rmcp` 3.17 SDK (`server` + `transport-io`)
- **Go:** `github.com/mark3labs/mcp-go` 1.10
- **TypeScript:** official `@modelcontextprotocol/sdk` running natively on Node 26

## Tools & Verification

Every server implements the exact same three tools:
1. `add(a: int, b: int) -> str(a + b)`
2. `echo(text: str) -> text`
3. `word_count(text: str) -> str(count)`

A single shared Python driver (`driver.py`) measures:
- **Cold start to first response:** median of 30 spawns (3 warmups) from `Popen` to receiving the `tools/list` response after `initialize` + `notifications/initialized`.
- **Throughput:** 10,000 sequential tool calls over stdio, verifying every single response matches the exact expected text.
- **Peak RSS:** kernel `VmHWM` from `/proc/<pid>/status` during the 10,000-call session.
- **Size & LOC:** stripped binary size (or `node_modules` + `server.ts` for TypeScript, excluding the Node runtime binary) and server source LOC.

## Run

```sh
./tests/05-mcp-server/run.sh
```
