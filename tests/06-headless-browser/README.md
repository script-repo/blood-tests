# Test 6: Headless Browser Crawl (blood-browser vs Headless Chromium)

Head-to-head comparison of [context-dot-dev/blood-browser](https://github.com/context-dot-dev/blood-browser) (MIT, written from scratch in Blood) against Playwright's `chromium-headless-shell`.

- **Corpus:** 250 deterministic local HTML+JS pages served on `127.0.0.1` by `corpus_server.py`. Each page executes inline JS to populate `#dynamic` and set `body[data-ready="true"]`.
- **Workload:** The same Playwright script drives both browsers over CDP: visit all 250 pages, wait for `body[data-ready="true"]`, extract `#title`, `#dynamic`, and all `a[href]` links, and capture 5 PNG screenshots.
- **Memory accounting:** Full process-tree RSS summed from `/proc/<pid>/status` (`VmRSS`) every 25 ms so Chromium's multi-process tree is measured honestly.
- **Correctness:** Extracted title, JS-rendered text, and links are compared page-by-page for exact equality.
