'''Offline tests for scripts/bench (no network, no credentials).

Run:
  ~/temp/musicdl-venv/bin/python scripts/bench/tests/test_offline.py
  # or: uv run python scripts/bench/tests/test_offline.py
'''
import ast
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.bench import fixtures, stats  # noqa: E402
from scripts.bench.model import Measurement  # noqa: E402
from scripts.bench.redact import redact_text, redact_url  # noqa: E402
from scripts.bench.suites.media import magic_label  # noqa: E402
from scripts.bench.targets import classify  # noqa: E402

PASSED, FAILED = 0, []


def check(name, cond, detail=''):
    global PASSED
    print(f'  {"PASS" if cond else "FAIL"} {name} {detail}')
    if cond:
        PASSED += 1
    else:
        FAILED.append(name)


def test_redaction():
    raw = ('HTTPError: https://api.example/x?apiKey=SECRETKEY123&mid=0039MnYb0qxYhV'
           '&apikey=ANOTHER123&token=tok_abcdef123456&key=KEYVALUE Authorization: Bearer verylongtoken123456')
    out = redact_text(raw)
    check('redact apiKey query', 'SECRETKEY123' not in out, out[:120])
    check('redact apikey/token/key query', all(x not in out for x in ('ANOTHER123', 'tok_abcdef123456', 'KEYVALUE')))
    check('keep non-secret query', 'mid=0039MnYb0qxYhV' in out)
    check('redact Authorization header', 'verylongtoken123456' not in out)
    url = redact_url('https://x/y?apiKey=abc123456789&mid=1&token=zzzzzzzzzzzz')
    check('redact_url masks secrets', 'abc123456789' not in url and 'zzzzzzzzzzzz' not in url and 'mid=1' in url)
    check('redact lib builtin key', 'charlespikachuABCDEFGHIJKLMNOP' not in redact_text(
        'url?key=charlespikachuABCDEFGHIJKLMNOP'))


def test_classify():
    check('healthz ok', classify(200, {'code': 200, 'data': {'status': 'up'}}, 'healthz')[0] == 'ok')
    check('501 unsupported', classify(200, {'code': 501, 'msg': 'no channel'}, 'browse')[0] == 'unsupported')
    check('403 lossless gate', classify(200, {'code': 403, 'msg': 'lossless tier disabled'},
                                        'song_url')[0] == 'gated')
    check('429 rate limit', classify(429, {'code': 429}, 'search')[0] == 'rate_limited')
    check('empty search degraded', classify(200, {'code': 200, 'data': {'items': []}}, 'search')[0] == 'degraded')
    check('url missing failed', classify(200, {'code': 200, 'data': {'url': None}}, 'song_url')[0] == 'failed')
    check('lyric short degraded', classify(200, {'code': 200, 'data': {'lyric': 'x'}}, 'lyric', True)[0] == 'degraded')


def test_media_magic():
    check('flac magic', magic_label(b'fLaC\x00\x00\x00"')[0] == 'fLaC')
    check('id3 magic', magic_label(b'ID3\x04\x00')[0] == 'ID3')
    check('mp3 sync magic', magic_label(b'\xff\xfb\x90\x00')[0] == 'mp3')
    check('m4a ftyp magic', magic_label(b'\x00\x00\x00\x1cftypM4A ')[0] == 'ftyp(m4a)')
    check('qmc magic', magic_label(b'T+7$\x01')[0] == 'T+7$(qmc)')
    check('unknown magic', magic_label(b'hello')[1] is False)


def test_stats():
    rows = [
        Measurement(suite='service', case='search.cold', source='qq', status='ok', elapsed_ms=100).to_dict(),
        Measurement(suite='service', case='search.cold', source='qq', status='ok', elapsed_ms=300).to_dict(),
        Measurement(suite='service', case='lyric.cold', source='qq', status='failed', elapsed_ms=None).to_dict(),
        Measurement(suite='parsers', case='_parsewithx', source='qq', status='skipped').to_dict(),
    ]
    summary = stats.summarize(rows)
    ok_group = summary['groups']['service|qq|search.cold']
    check('median latency', ok_group['elapsed_ms']['median'] == 200.0, ok_group)
    check('success rate ok', ok_group['success_rate'] == 1.0)
    fail_group = summary['groups']['service|qq|lyric.cold']
    check('failed counted', fail_group['success_rate'] == 0.0 and fail_group['statuses'] == {'failed': 1})
    skip_group = summary['groups']['parsers|qq|_parsewithx']
    check('skipped excluded from evaluated', skip_group['evaluated'] == 0 and skip_group['skipped'] == 1)
    baseline = {'groups': {
        'service|qq|search.cold': ok_group,
        'service|qq|lyric.cold': {**fail_group, 'ok': 1, 'evaluated': 1, 'success_rate': 1.0},
        'service|qq|gone.case': {**ok_group, 'case': 'gone.case'},
    }}
    findings = stats.compare_baseline(summary, baseline)
    kinds = {(f['suite'], f['case'], f['kind']) for f in findings}
    check('baseline regression found', ('service', 'lyric.cold', 'regression') in kinds, kinds)
    check('missing baseline case reported', any(f['kind'] == 'missing' for f in findings))


def test_parser_fixture_coverage():
    ignored = {fixtures.CHAIN_WRAPPER}
    for source, (module_name, class_name) in fixtures.PARSER_CLIENTS.items():
        path = REPO / (module_name.replace('.', '/') + '.py')
        tree = ast.parse(path.read_text(encoding='utf-8'))
        methods = set()
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith('_parsewith'):
                        methods.add(item.name)
        registered = {entry[1] for entry in fixtures.PARSER_CASES.get(source, [])}
        missing = sorted(methods - registered - ignored)
        extra = sorted(registered - methods)
        check(f'parser coverage {source}', not missing and not extra,
              f'missing={missing} extra={extra}')
        check(f'parser fixture present {source}', source in fixtures.PARSER_SONGS, '')


def test_service_fixtures():
    check('every service source has fixture', all(s in fixtures.SONGS for s in fixtures.SOURCES))
    check('every parser client has cases and fixture',
          all(s in fixtures.PARSER_CASES and s in fixtures.PARSER_SONGS for s in fixtures.PARSER_CLIENTS))
    check('fixtures contain no obvious secrets', not any(
        'pikachu' in str(v).lower() for v in fixtures.PARSER_SONGS.values()))


if __name__ == '__main__':
    print('== scripts/bench offline tests ==')
    test_redaction()
    test_classify()
    test_media_magic()
    test_stats()
    test_parser_fixture_coverage()
    test_service_fixtures()
    print(f'passed={PASSED} failed={len(FAILED)}')
    if FAILED:
        print('FAILED:', ', '.join(FAILED))
        raise SystemExit(1)
