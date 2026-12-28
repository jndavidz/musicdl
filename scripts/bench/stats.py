'''Aggregation, markdown rendering and baseline comparison for bench results.'''
import json
import statistics
from collections import Counter, defaultdict


def group_key(record: dict) -> tuple:
    return (record.get('suite', ''), record.get('source', ''), record.get('case', ''))


def _median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 2) if values else None


def summarize(records: list[dict]) -> dict:
    groups = defaultdict(list)
    for record in records:
        groups[group_key(record)].append(record)

    out = {'groups': {}}
    for key, rows in sorted(groups.items()):
        attempts = len(rows)
        skipped = sum(1 for r in rows if r.get('status') == 'skipped')
        evaluated = attempts - skipped
        ok = sum(1 for r in rows if r.get('status') == 'ok')
        ok_rows = [r for r in rows if r.get('status') == 'ok']
        elapsed = [r['elapsed_ms'] for r in ok_rows if r.get('elapsed_ms') is not None]
        throughput = [r['throughput_mibps'] for r in ok_rows if r.get('throughput_mibps') is not None]
        statuses = Counter(r.get('status') or 'failed' for r in rows)
        out['groups']['|'.join(key)] = {
            'suite': key[0], 'source': key[1], 'case': key[2],
            'attempts': attempts, 'evaluated': evaluated, 'ok': ok, 'skipped': skipped,
            'success_rate': round(ok / evaluated, 3) if evaluated else None,
            'statuses': dict(sorted(statuses.items())),
            'elapsed_ms': {
                'min': round(min(elapsed), 2) if elapsed else None,
                'median': _median(elapsed),
                'max': round(max(elapsed), 2) if elapsed else None,
            },
            'throughput_mibps_median': _median(throughput),
            'parser': next((r.get('parser') for r in ok_rows if r.get('parser')), None),
            'ext': next((r.get('ext') for r in ok_rows if r.get('ext')), None),
        }
    return out


def save_summary(summary: dict, path) -> None:
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write('\n')


def load_summary(path) -> dict:
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def compare_baseline(current: dict, baseline: dict,
                     slow_factor: float = 2.0, min_delta_ms: float = 100.0) -> list[dict]:
    '''Return regression/improvement entries. A case regresses when it was ok in
    baseline and is not ok now, or its median latency grew beyond slow_factor
    (with an absolute floor to ignore tiny noisy cases).'''
    cur_groups = current.get('groups') or {}
    base_groups = baseline.get('groups') or {}
    findings = []
    for key, base in sorted(base_groups.items()):
        cur = cur_groups.get(key)
        name = {'key': key, 'suite': base.get('suite'), 'source': base.get('source'),
                'case': base.get('case')}
        if cur is None:
            findings.append({**name, 'kind': 'missing', 'detail': 'case absent in current run'})
            continue
        base_ok = bool(base.get('ok'))
        cur_ok = bool(cur.get('ok'))
        if base_ok and not cur_ok:
            findings.append({**name, 'kind': 'regression',
                             'detail': f"ok {base.get('ok')}/{base.get('evaluated')} -> "
                                       f"ok {cur.get('ok')}/{cur.get('evaluated')}",
                             'statuses': cur.get('statuses')})
            continue
        if not base_ok and cur_ok:
            findings.append({**name, 'kind': 'improvement',
                             'detail': f"baseline ok {base.get('ok')} -> current ok {cur.get('ok')}"})
            continue
        base_ms = (base.get('elapsed_ms') or {}).get('median')
        cur_ms = (cur.get('elapsed_ms') or {}).get('median')
        if base_ms and cur_ms and cur_ms > max(base_ms * slow_factor, base_ms + min_delta_ms):
            findings.append({**name, 'kind': 'regression',
                             'detail': f'median {base_ms}ms -> {cur_ms}ms (x{slow_factor} threshold)',
                             'baseline_median_ms': base_ms, 'current_median_ms': cur_ms})
    return findings


def render_markdown(meta: dict, summary: dict, findings: list[dict] | None = None) -> str:
    lines = [
        '# musicdl bench summary',
        '',
        f"- generated_at: `{meta.get('generated_at')}`",
        f"- target: `{meta.get('target') or '-'}` (vantage `{meta.get('vantage')}`)",
        f"- suites: `{', '.join(meta.get('suites') or [])}`",
        f"- git: `{meta.get('git') or '-'}`",
        f"- host: `{meta.get('host') or '-'}` · python `{meta.get('python') or '-'}`",
        '',
        '| suite | source | case | ok/attempts | success | median ms | min/max ms | median MiB/s | parser/ext | statuses |',
        '|---|---|---|---|---|---|---|---|---|---|',
    ]
    groups = summary.get('groups') or {}
    for key in sorted(groups):
        g = groups[key]
        elapsed = g.get('elapsed_ms') or {}
        minmax = (f"{elapsed.get('min')}/{elapsed.get('max')}"
                  if elapsed.get('min') is not None else '-')
        statuses = ', '.join(f'{k}={v}' for k, v in (g.get('statuses') or {}).items())
        lines.append(
            f"| {g['suite']} | {g['source'] or '-'} | {g['case']} | "
            f"{g['ok']}/{g['attempts']} | {g['success_rate'] if g['success_rate'] is not None else '-'} | "
            f"{elapsed.get('median') if elapsed.get('median') is not None else '-'} | {minmax} | "
            f"{g.get('throughput_mibps_median') if g.get('throughput_mibps_median') is not None else '-'} | "
            f"{g.get('parser') or '-'}/{g.get('ext') or '-'} | {statuses} |"
        )
    if findings:
        lines += ['', '## Baseline findings', '',
                  '| kind | suite | source | case | detail |', '|---|---|---|---|---|']
        for f in findings:
            lines.append(f"| {f.get('kind')} | {f.get('suite')} | {f.get('source') or '-'} | "
                         f"{f.get('case')} | {f.get('detail')} |")
    lines.append('')
    return '\n'.join(lines)
