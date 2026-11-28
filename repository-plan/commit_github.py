"""Stage only validated files; preserve target history and commit without pushing."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('rsi-data-spring-boot', 'rsi-data-platform', 'RSI-Ddata-build-experiment-')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repo', choices=NAMES)
    args = parser.parse_args()
    directory = ROOT / 'publication/push-workspaces' / args.repo
    git = shutil.which('git')
    def run(*options, capture=True):
        result = subprocess.run([git, '-C', str(directory), *options], check=True, capture_output=capture)
        return result.stdout if capture else b''
    pathspec = ROOT / 'publication' / (args.repo + '-pathspec.bin')
    expected = set(pathspec.read_bytes().split(b'\x00')) - {b''}
    run('add', '-f', '--pathspec-from-file=' + str(pathspec), '--pathspec-file-nul')
    staged = set(run('ls-files', '-z').split(b'\x00')) - {b''}
    assert expected == staged, 'Staged file set differs from reviewed publication'
    entries = run('ls-files', '--stage', '-z').split(b'\x00')
    assert not any(entry.startswith(b'160000 ') for entry in entries), 'Nested Git repository would omit source files'
    lfs = json.loads(run('lfs', 'ls-files', '--json'))['files']
    for item in lfs:
        import hashlib
        with (directory / item['name']).open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == item['oid']
    for relative in expected:
        if (directory / relative.decode('utf-8')).stat().st_size >= 100 * 1024 * 1024:
            assert any(item['name'].encode() == relative for item in lfs), 'Large file missing LFS attributes'
    run('commit', '-q', '-m', 'Publish independently runnable scaffold and reproducible WHERE materials', capture=False)
    run('lfs', 'fsck', capture=False)
    report = {'repo': args.repo, 'commit': run('rev-parse', 'HEAD').decode().strip(), 'files': len(staged), 'lfs_objects': len(lfs), 'nested_gitlinks': 0}
    (ROOT / 'publication' / ('commit-' + args.repo + '.json')).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
