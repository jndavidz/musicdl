# scripts/bench — read-only speed / latency / parser benchmark

> Fork-only benchmark suite. Process & metric definitions: `docs/evidence/SPEED-TEST-SOP.md`.
> Read-only: no credential writes, no cache invalidation, no full-track downloads, no changes to parser order.

## Quick start

```bash
# service end-to-end latency (search / song url / info / lyric; optional browse with --all)
python scripts/bench/cli.py --target http://127.0.0.1:3003 --suite service --runs 3

# CDN throughput: Range GET first 4 MiB, TTFB + MiB/s + audio magic
python scripts/bench/cli.py --target http://127.0.0.1:3003 --suite media --runs 3

# library parser chains / official paths (isolated child process per parser, hard timeout)
python scripts/bench/cli.py --suite parsers --source qq,kuwo --runs 1 --parser-timeout 12

# compare with a previous run (exit non-zero on regressions / service-media failures)
python scripts/bench/cli.py --target http://127.0.0.1:3003 --suite service,media \
  --baseline ~/temp/musicdl-bench/<old>/summary.json --strict
```

On WSL use a Linux Python env (e.g. `~/temp/musicdl-venv/bin/python scripts/bench/cli.py ...`).
On the NAS target, `--target http://10.10.10.2:3003` (trusted network; no key needed).
If the target is key-protected, set `KWQQ_API_KEY` in the environment; it is never written to output.

## Suites & metrics

| suite | measures | key fields |
|---|---|---|
| `service` | end-to-end HTTP latency against kwqq-api | `elapsed_ms`, `code`, `cached`, `parser`, `ext`, `status` |
| `media` | audio CDN range sample (default 4 MiB, cap 8 MiB) | `ttfb_ms`, `throughput_mibps`, `sample_bytes`, `magic` |
| `parsers` | each library `_parsewith*` parser + official path | `elapsed_ms`, `status`, `ext`, `size_bytes` |

- Statuses: `ok`, `degraded`, `failed`, `timeout`, `rate_limited`, `unsupported`, `gated`, `skipped`.
- Cold vs cached service cases are separate (`*.cold` / `*.cached` / `*.repeat`); do not mix them.
- Interactive-verification parsers (zarz / spotbye / arcod) are skipped by default with status `skipped`.
- Parser list is in `fixtures.py`; offline tests fail if the library gains an unregistered `_parsewith*` method.

## Output & safety

- Default output: `~/temp/musicdl-bench/<UTC timestamp>/` — `meta.json`, `results.jsonl`, `summary.json`, `summary.md`, `findings.json`.
- Raw results/logs stay out of git. Only curated summaries used to update authoritative docs may be committed.
- Errors/URLs are sanitized by `redact.py` (query keys, tokens, headers, library key prefixes).
- No concurrency by default; `--sleep` separates attempts. Do not run from inside the API process.
- Automatic scheduling is intentionally not part of this repo; see `docs/evidence/SPEED-TEST-SOP.md` for the decision and conditions.

## Tests

```bash
python scripts/bench/tests/test_offline.py
```

Offline only: statistics/baseline, status classification, redaction, magic detection, fixture and parser-method coverage.
