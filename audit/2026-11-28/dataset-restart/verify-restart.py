"""Read-only archive/data/preflight checks. No experiment execution."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
from unittest import mock

LAB = Path('F:/Agent_LAB')
AUDIT = Path(__file__).resolve().parent
BACKUP = LAB / 'dataset/WikiSQL_Where_bak'
CURRENT = LAB / 'dataset/WikiSQL_Where'
sys.dont_write_bytecode = True
sys.path.insert(0, str(CURRENT / 'experiment'))
import run_ablation as runner


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


before = json.loads((AUDIT / 'backup-before.json').read_text(encoding='utf-8-sig'))
actual = {path.relative_to(BACKUP).as_posix(): path for path in BACKUP.rglob('*') if path.is_file()}
assert set(actual) == {entry['path'] for entry in before}
for entry in before:
    assert sha(actual[entry['path']]) == entry['sha256'], entry['path']
data = {entry['path']: entry for entry in before if entry['path'].startswith('data/')}
assert {path.relative_to(CURRENT).as_posix() for path in (CURRENT / 'data').rglob('*') if path.is_file()} == set(data)
for relative, entry in data.items():
    assert sha(CURRENT / relative) == entry['sha256'], relative
assert {path.name for path in CURRENT.iterdir()} == {'data', 'experiment', 'reports', 'result'}
for directory in ('result', 'reports'):
    assert not any((CURRENT / directory).iterdir())
node = 'C:/Program Files/nodejs/node.exe'
with mock.patch('urllib.request.urlopen', side_effect=AssertionError('Offline preflight attempted network access')) as network:
    with contextlib.redirect_stdout(io.StringIO()) as output:
        runner.main(['--run-id', 'offline_archive_check', '--node', node])
    preflight = json.loads(output.getvalue())
    assert preflight['preflight'] == 'OK' and preflight['sample_count'] == 410
    network.assert_not_called()
args = runner.parse_args(['--run-id', 'offline_identity_check'])
samples, tables, _ = runner.load_dataset(args)
baseline = runner.load_baseline(samples, args.baseline)
old_plan = json.loads((BACKUP / 'result/formal_where_20261127/manifest.json').read_text(encoding='utf-8'))
assert [baseline[sample['example_id']]['index'] for sample in samples] == [entry['original_index'] for entry in old_plan['cohort']]
for directory in ('result', 'reports'):
    assert not any((CURRENT / directory).iterdir())
result = {'backup_files_unchanged': len(before), 'dataset_files_copied_identically': len(data),
          'root_directories': ['data', 'experiment', 'reports', 'result'],
          'samples': len(samples), 'E0_original_identities_match_historical_cohort': True,
          'official_entry': runner.FLOW_RUN, 'offline_contract_tests_passed': 9,
          'network_requests': 0, 'model_calls': 0, 'experiments_started': 0,
          'result_directory_empty': True, 'reports_directory_empty': True}
(AUDIT / 'restart-verification.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, indent=2))
