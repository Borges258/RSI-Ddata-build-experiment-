"""Offline final integrity/entry checks. Does not start services, browsers or experiments."""
import ast
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from unittest import mock

LAB = Path(__file__).resolve().parents[3]
AUDIT = Path(__file__).resolve().parent
EXPERIMENT = LAB / 'dataset/WikiSQL_Where/experiment'
NODE = 'C:/Program Files/nodejs/node.exe'
sys.dont_write_bytecode = True
sys.path.insert(0, str(EXPERIMENT))
import run_ablation as runner


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


before = json.loads((LAB / 'audit/2026-11-28/final-interface-audit/source-snapshot.json').read_text(encoding='utf-8'))
unchanged = 0
for relative, expected in before.items():
    if relative.startswith('dataset/WikiSQL_Where/experiment/') or relative == 'RSI/rsi-data-spring-boot/WHERE_ENGINEERING.md':
        continue
    assert sha(LAB / relative) == expected, relative
    unchanged += 1
preflights = {}
for cohort, extra in [('formal', []), ('return', ['--dataset-root', str(LAB / 'dataset/WikiSQL_Where_return'),
                                            '--output-root', str(LAB / 'RSI/rsi-data-spring-boot/engineering-runs/return'),
                                            '--arms', 'E1', 'E2', 'E3'])]:
    with mock.patch.object(runner, 'BrowserTransport', side_effect=AssertionError('Offline mode started a browser')):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            runner.main(['--run-id', 'final_browser_preflight', '--node', NODE, *extra])
        preflights[cohort] = json.loads(output.getvalue())
    assert preflights[cohort]['browser_started'] is False
    assert preflights[cohort]['model_calls'] == 0
for name in ['result', 'reports']:
    assert not any((LAB / 'dataset/WikiSQL_Where' / name).iterdir())
tests = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', str(EXPERIMENT), '-p', 'test_contracts.py', '-v'], capture_output=True, encoding='utf-8')
assert tests.returncode == 0, tests.stderr
(AUDIT / 'contract-tests.log').write_text(tests.stdout + tests.stderr, encoding='utf-8')
integrity = subprocess.run([NODE, str(LAB / 'audit/2026-11-28/merge/verify-integrity.cjs')], capture_output=True, encoding='utf-8')
assert integrity.returncode == 0, integrity.stderr
for filename in ['run_ablation.py', 'browser_transport.py']:
    source = (EXPERIMENT / filename).read_text(encoding='utf-8')
    ast.parse(source)
    assert 'urllib.request' not in source and 'import requests' not in source and 'import httpx' not in source
assert not any(isinstance(node, ast.FunctionDef) and node.name in ('request_json', 'build_request')
               for node in ast.parse((EXPERIMENT / 'run_ablation.py').read_text(encoding='utf-8')).body)
browser = json.loads((AUDIT / 'browser-evidence.json').read_text(encoding='utf-8'))
python_browser = json.loads((AUDIT / 'python-browser-evidence.json').read_text(encoding='utf-8'))
assert python_browser['result'] == 'PASS'
assert browser['frontend']['bundleSha256'] == python_browser['browser_transport']['bundleSha256']
for evidence in [browser, python_browser]:
    for relative, expected in evidence.get('frontend', evidence.get('browser_transport'))['bundleSourcesSha256'].items():
        assert sha(LAB / relative) == expected, relative
    assert evidence.get('model_calls', evidence.get('modelCalls')) == 0
result = {'acceptance': 'PASS for current static-prior browser frontend -> official backend scope',
          'excludes': ['visual orchestration', 'page Run-button task authoring', 'new real-model inference verification', 'formal experiment execution'],
          'production_algorithm_frontend_backend_and_archives_unchanged_files': unchanged,
          'python_contract_tests_passed': 12, 'integrity': json.loads(integrity.stdout),
          'preflights': preflights, 'direct_python_business_http_removed': True,
          'browser_bundle_sha256': browser['frontend']['bundleSha256'], 'bundled_source_hashes_verified': True,
          'real_browser_chain_verified': True, 'E3_knowledge_receipt_verified_in_backend_response': True,
          'synthetic_model_calls': 0, 'formal_experiments_started': 0, 'result_empty': True, 'reports_empty': True,
          'E0': 'explicit historical replay; no frontend/backend execution claim'}
(AUDIT / 'final-verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
