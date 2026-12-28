#!/usr/bin/env python3
'''musicdl benchmark CLI: read-only speed/latency/throughput suite.

Examples:
  python scripts/bench/cli.py --suite service,media --target http://127.0.0.1:3003
  python scripts/bench/cli.py --suite parsers --source qq,kuwo --runs 1
  python scripts/bench/cli.py --suite service --baseline ~/temp/musicdl-bench/<old>/summary.json --strict

See scripts/bench/README.md and docs/evidence/SPEED-TEST-SOP.md for metric definitions.
'''
import argparse
import json
import os
import platform
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.bench import stats  # noqa: E402
from scripts.bench.fixtures import PARSER_CLIENTS, SOURCES  # noqa: E402
from scripts.bench.net import get_json  # noqa: E402
from scripts.bench.suites import media as media_suite  # noqa: E402
from scripts.bench.suites import parsers as parsers_suite  # noqa: E402
from scripts.bench.suites import service as service_suite  # noqa: E402


def _git_info() -> str:
    try:
        sha = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO,
                                      text=True, timeout=3).strip()
        dirty = bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=REPO,
                                             text=True, timeout=3).strip())
        return sha + ('+dirty' if dirty else '')
    except Exception:
        return ''


def _parse_csv(value: str) -> list[str]:
    return [part.strip() for part in (value or '').split(',') if part.strip()]


def _target_settings(target: str, api_key: str | None) -> dict:
    if not target:
        return {}
    result = get_json(target, '/status', timeout=8, api_key=api_key)
    payload = result.get('payload') or {}
    data = payload.get('data') if isinstance(payload, dict) else {}
    settings = data.get('settings') if isinstance(data, dict) else None
    return settings if isinstance(settings, dict) else {}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='musicdl read-only benchmark suite')
    parser.add_argument('--target', default='http://127.0.0.1:3003',
                        help='kwqq-api base URL (service/media suites)')
    parser.add_argument('--suite', default='service',
                        help='service, media, parsers (comma separated) or all')
    parser.add_argument('--source', default='',
                        help='optional comma-separated source filter')
    parser.add_argument('--runs', type=int, default=3, help='attempts per case (default 3)')
    parser.add_argument('--all', action='store_true', dest='include_browse',
                        help='service suite: also probe browse/comment/mv endpoints')
    parser.add_argument('--timeout', type=float, default=35.0, help='HTTP request timeout seconds')
    parser.add_argument('--media-timeout', type=float, default=20.0,
                        help='media Range GET timeout seconds')
    parser.add_argument('--sample-mib', type=float, default=4.0,
                        help='media sample cap in MiB (1-8, default 4)')
    parser.add_argument('--parser-timeout', type=float, default=12.0,
                        help='hard per-parser timeout seconds (default 12)')
    parser.add_argument('--sleep', type=float, default=0.2, help='sleep between cases/attempts')
    parser.add_argument('--out', default='', help='output directory (default ~/temp/musicdl-bench/<ts>)')
    parser.add_argument('--baseline', default='', help='previous summary.json to compare against')
    parser.add_argument('--strict', action='store_true',
                        help='non-zero exit on regressions or failed service/media cases')
    parser.add_argument('--vantage', default='local', help='network vantage label (local/WSL/NAS)')
    args = parser.parse_args(argv)

    suites = _parse_csv(args.suite)
    if 'all' in suites:
        suites = ['service', 'media', 'parsers']
    valid_suites = {'service', 'media', 'parsers'}
    unknown = [s for s in suites if s not in valid_suites]
    if unknown:
        parser.error(f'unknown suite(s): {", ".join(unknown)}')
    runs = max(1, args.runs)
    target_sources = [s for s in (_parse_csv(args.source) or list(SOURCES)) if s in SOURCES]
    parser_sources = [s for s in (_parse_csv(args.source) or list(PARSER_CLIENTS)) if s in PARSER_CLIENTS]
    api_key = os.environ.get('KWQQ_API_KEY', '').strip() or None

    records = []
    if 'service' in suites:
        records += service_suite.run(
            args.target, sources=target_sources, runs=runs, include_browse=args.include_browse,
            timeout=args.timeout, api_key=api_key, sleep_s=max(0.0, args.sleep),
        )
    if 'media' in suites:
        records += media_suite.run(
            args.target, sources=target_sources, runs=runs, sample_mib=args.sample_mib,
            timeout=args.timeout, media_timeout=args.media_timeout,
            api_key=api_key, sleep_s=max(0.0, args.sleep),
        )
    if 'parsers' in suites:
        records += parsers_suite.run(
            sources=parser_sources, runs=runs, parser_timeout=args.parser_timeout,
            sleep_s=max(0.0, args.sleep),
        )

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out_dir = Path(args.out).expanduser() if args.out else Path.home() / 'temp' / 'musicdl-bench' / stamp
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        'schema_version': 1,
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'target': args.target if ('service' in suites or 'media' in suites) else '',
        'vantage': args.vantage,
        'suites': suites,
        'sources': {'service_media': target_sources, 'parsers': parser_sources},
        'runs': runs,
        'sample_mib': args.sample_mib,
        'parser_timeout_s': args.parser_timeout,
        'host': socket.gethostname(),
        'python': platform.python_version(),
        'git': _git_info(),
        'target_settings': _target_settings(args.target, api_key) if ('service' in suites or 'media' in suites) else {},
    }
    summary = stats.summarize(records)
    findings = []
    if args.baseline:
        baseline = stats.load_summary(Path(args.baseline).expanduser())
        findings = stats.compare_baseline(summary, baseline)
    with open(out_dir / 'meta.json', 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write('\n')
    with open(out_dir / 'results.jsonl', 'w', encoding='utf-8') as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n')
    stats.save_summary(summary, out_dir / 'summary.json')
    with open(out_dir / 'findings.json', 'w', encoding='utf-8') as fh:
        json.dump(findings, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write('\n')
    markdown = stats.render_markdown(meta, summary, findings)
    (out_dir / 'summary.md').write_text(markdown, encoding='utf-8')
    print(markdown)

    if args.strict:
        regressions = [f for f in findings if f.get('kind') in ('regression', 'missing')]
        strict_failures = [r for r in records
                           if r.get('suite') in ('service', 'media')
                           and r.get('status') in ('failed', 'timeout', 'rate_limited')]
        if regressions or (not args.baseline and strict_failures):
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
