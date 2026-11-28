"""Read-only audit of the current experiment: no --execute, service, or provider calls."""
import ast
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest import mock
import xml.etree.ElementTree as ET

LAB = Path(__file__).resolve().parents[3]
AUDIT = Path(__file__).resolve().parent
DATASET = LAB / 'dataset/WikiSQL_Where'
BACKEND = LAB / 'RSI/rsi-data-spring-boot'
NODE = 'C:/Program Files/nodejs/node.exe'
sys.dont_write_bytecode = True
sys.path.insert(0, str(DATASET / 'experiment'))
import run_ablation as runner


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def snapshot():
    paths = set()
    for root in [LAB / 'Absolute_Prototype', LAB / 'RSI/rsi-data-visual', LAB / 'RSI/rsi-data-platform']:
        for directory in ['src', 'app']:
            paths.update(p for p in (root / directory).rglob('*') if p.is_file())
    for project in (LAB / 'Absolute_Prototype').iterdir():
        paths.update(p for p in project.rglob('*') if p.is_file())
    for module in BACKEND.glob('core-*'):
        paths.update(p for p in (module / 'src').rglob('*') if p.is_file())
        if (module / 'pom.xml').exists():
            paths.add(module / 'pom.xml')
    for root in [DATASET, LAB / 'dataset/WikiSQL_Where_bak', BACKEND / 'scripts', BACKEND / 'algorithm-freeze']:
        paths.update(p for p in root.rglob('*') if p.is_file())
    paths.update([BACKEND / 'pom.xml', BACKEND / 'WHERE_ENGINEERING.md',
                  BACKEND / 'core-starter/run-scaffold.ps1', LAB / 'RSI/rsi-data-platform/next.config.ts',
                  LAB / 'RSI/rsi-data-platform/package.json',
                  LAB / 'RSI/rsi-data-visual/dist/index.js',
                  (LAB / 'RSI/rsi-data-platform/node_modules/@horsecoder/visual-core/dist/index.js').resolve(),
                  BACKEND / 'core-starter/target/core-starter-1.0.0-executable.jar'])
    return {p.relative_to(LAB).as_posix(): sha(p) for p in sorted(paths)}


before = snapshot()
result = {}
source = (DATASET / 'experiment/run_ablation.py').read_text(encoding='utf-8')
tree = ast.parse(source)
request_function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'request_json')
assert any(isinstance(node, ast.Call) and ast.unparse(node.func) == 'urllib.request.urlopen' for node in ast.walk(request_function))
args = runner.parse_args(['--run-id', 'strict_offline_audit'])
assert args.flow_url == 'http://127.0.0.1:30845/api/engine/flow'
assert not args.execute
result['current_transport'] = {'default_url': args.flow_url, 'function': 'urllib.request.urlopen',
    'frontend_client_executed_by_runner': False, 'frontend_proxy_used_by_default': False}
# Deliberately reserved, nonexistent domain: parse only, no DNS/HTTP request.
other = runner.parse_args(['--run-id', 'strict_offline_audit', '--flow-url', 'https://audit.invalid/another/api/engine/flow'])
assert other.flow_url == 'https://audit.invalid/another/api/engine/flow'
result['url_validation_proves_server_identity'] = False
sample = {'question': 'Who scored 2?'}
table = {'id': 'audit-only', 'header': ['Name', 'Score'], 'types': ['text', 'real'], 'rows': [['Alice', 2]]}
graph = {'structure': '{"id":"audit-only","elements":[],"links":[]}', 'knowledge': {'activeTableId': table['id'], 'atoms': [], 'patterns': [], 'relations': []}}
arms = {}
for arm in ['E1', 'E2', 'E3']:
    body = runner.build_request(arm, sample, table, graph)
    assert body['flowId'] == runner.FLOW_RUN
    view = json.loads(body['params']['structure'])
    assert not view['elements'] and not view['links']
    arms[arm] = {'outer_flow': body['flowId'], 'selected_flow': view['execution']['flowId'],
                 'outer_canvas_empty': True, 'task_created_in_python': True}
result['live_arm_contracts'] = arms
with mock.patch('urllib.request.urlopen', side_effect=AssertionError('Offline audit attempted network')) as network:
    with contextlib.redirect_stdout(io.StringIO()) as output:
        runner.main(['--run-id', 'strict_offline_audit', '--node', NODE])
    result['preflight'] = json.loads(output.getvalue())
    assert result['preflight']['sample_count'] == 410
    network.assert_not_called()
result['E0'] = {'source': 'historical E4 predictions', 'executes_current_frontend': False, 'executes_current_backend': False}
inventory = json.loads((LAB / 'audit/2026-11-28/dataset-restart/backup-before.json').read_text(encoding='utf-8-sig'))
backup = LAB / 'dataset/WikiSQL_Where_bak'
actual_backup = {p.relative_to(backup).as_posix(): p for p in backup.rglob('*') if p.is_file()}
assert set(actual_backup) == {entry['path'] for entry in inventory}
for entry in inventory:
    assert sha(actual_backup[entry['path']]) == entry['sha256']
data = [entry for entry in inventory if entry['path'].startswith('data/')]
assert {p.relative_to(DATASET).as_posix() for p in (DATASET / 'data').rglob('*') if p.is_file()} == {entry['path'] for entry in data}
for entry in data:
    assert sha(DATASET / entry['path']) == entry['sha256']
tests = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', str(DATASET / 'experiment'), '-p', 'test_contracts.py', '-v'], capture_output=True, encoding='utf-8')
(AUDIT / 'experiment-contract-tests.log').write_text(tests.stdout + tests.stderr, encoding='utf-8')
assert tests.returncode == 0, tests.stderr
result['existing_experiment_tests'] = {'passed': 9, 'scope': 'Python request/evaluation contract; no frontend/backend integration execution'}
integrity = subprocess.run([NODE, str(LAB / 'audit/2026-11-28/merge/verify-integrity.cjs')], capture_output=True, encoding='utf-8')
assert integrity.returncode == 0, integrity.stderr
result['integrity'] = json.loads(integrity.stdout)
frontend = subprocess.run([NODE, str(AUDIT / 'frontend-client-contract.cjs')], capture_output=True, encoding='utf-8')
assert frontend.returncode == 0, frontend.stderr
result['frontend_offline_contract'] = json.loads(frontend.stdout)
controller_rel = 'core-web/src/main/java/com/horsecoder/common/whuTalent/core/flow/FlowEngineController.java'
controller = (BACKEND / controller_rel).read_text(encoding='utf-8')
prototype_controller = (LAB / 'Absolute_Prototype/rsi-data-spring-boot' / controller_rel).read_text(encoding='utf-8')
without_cors = lambda value: '\n'.join(line for line in value.splitlines() if 'CrossOrigin' not in line)
assert without_cors(controller) == without_cors(prototype_controller)
starter = (BACKEND / 'core-starter/src/main/java/com/horsecoder/common/whuTalent/core/AppStarter.java').read_text(encoding='utf-8')
assert '@ComponentScan(basePackages = {\n        "com.horsecoder.common.whuTalent.core",\n})' in starter
provider = BACKEND / 'core-integration/src/main/java/com/horsecoder/agentlab/whereprior/WherePriorController.java'
assert provider.read_text(encoding='utf-8').startswith('package com.horsecoder.agentlab.whereprior;')
controllers = {}
for module in BACKEND.glob('core-*'):
    for path in (module / 'src/main/java').rglob('*.java'):
        text = path.read_text(encoding='utf-8')
        if '@RestController' in text and text.startswith('package com.horsecoder.common.whuTalent.core'):
            controllers[path.relative_to(BACKEND).as_posix()] = re.findall(r'@(?:RequestMapping|GetMapping|PostMapping)\(\s*"([^"]*)"', text)
assert not any(route.endswith(('/parse', '/skill', '/prepare')) for routes in controllers.values() for route in routes)
obsolete = json.loads((LAB / 'audit/2026-11-28/merge/obsolete-paths-manifest.json').read_text(encoding='utf-8'))
assert all(not Path(entry['path']).exists() for entry in obsolete)
dependencies = {}
ns = {'m': 'http://maven.apache.org/POM/4.0.0'}
for name in ['core-starter', 'core-web', 'core-flow', 'core-core', 'core-integration']:
    pom = ET.parse(BACKEND / name / 'pom.xml')
    dependencies[name] = [item.text for item in pom.findall('./m:dependencies/m:dependency/m:artifactId', ns) if item.text.startswith('core-')]
for left, right in [('core-starter', 'core-web'), ('core-web', 'core-flow'), ('core-flow', 'core-core'), ('core-core', 'core-integration'), ('core-integration', 'core-common')]:
    assert right in dependencies[left], (left, right)
old_runtime = json.loads((LAB / 'audit/2026-11-28/merge/final-runtime-evidence.json').read_text(encoding='utf-8'))
jar_hash = sha(BACKEND / 'core-starter/target/core-starter-1.0.0-executable.jar')
assert jar_hash == old_runtime['officialExecutableSha256']
result['backend_source_and_prior_evidence'] = {
    'controller_matches_prototype_except_cors': True, 'component_scan_root': 'com.horsecoder.common.whuTalent.core',
    'frozen_provider_package_outside_scan': 'com.horsecoder.agentlab.whereprior',
    'source_controllers_under_scan': controllers, 'obsolete_files_still_absent': len(obsolete),
    'module_dependencies': dependencies, 'jar_sha256': jar_hash, 'jar_matches_prior_runtime_evidence': True,
    'prior_runtime_evidence': 'audit/2026-11-28/merge/final-runtime-evidence.json',
    'backend_executed_during_this_audit': False,
    'runtime_artifact_identity_attested_by_current_experiment': False,
}
result['data_integrity'] = {'backup_unchanged_files': len(inventory), 'copied_data_unchanged_files': len(data)}
for name in ['result', 'reports']:
    assert not any((DATASET / name).iterdir())
after = snapshot()
assert before == after, 'Audited production/data/source files changed during verification'
result['side_effects'] = {'audited_files_unchanged': len(before), 'result_empty': True, 'reports_empty': True,
                        'network_requests': 0, 'model_calls': 0, 'experiments_started': 0}
result['strict_frontend_backend_acceptance'] = 'FAIL'
result['blocking_reasons'] = ['Live experiment calls backend directly via urllib, never the official frontend client or page',
                              'Unchanged prototype page submits knowledge only, without execution task; visual serializer exports only id/elements/links']
result['coverage_exception'] = 'Default E0 is historical replay; it cannot be labelled a fresh run through the current frontend/backend'
(AUDIT / 'source-snapshot.json').write_text(json.dumps(before, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
(AUDIT / 'audit-result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
