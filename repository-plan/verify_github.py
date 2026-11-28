"""Validate publication bytes, credentials, source links and complete packages without LLM calls."""
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'publication/push-workspaces'
NAMES = ('rsi-data-spring-boot', 'rsi-data-platform', 'RSI-Ddata-build-experiment-')
SKIP = {'.git', 'node_modules', '.next', '.standalone', 'target', '.runtime', '__pycache__', 'out', '.idea'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def selected(directory):
    result = {}
    for current, dirs, files in os.walk(directory, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP and not (Path(current) / d).is_junction()]
        for name in files:
            path = Path(current) / name
            if name.endswith(('.pyc', '.class', '.tsbuildinfo')) or name == 'next-env.d.ts':
                continue
            assert not name.startswith('.env'), 'Personal environment file in publication: ' + str(path)
            result[path.relative_to(directory).as_posix()] = path
    return result


def main():
    credentials = []
    for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
        if not line.lstrip().startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            value = value.strip().strip('"\'')
            if re.search(r'api.?key|secret|password|token', key, re.I) and len(value) >= 8:
                credentials.append(value.encode())
    report = {'repositories': {}, 'real_model_calls': 0, 'formal_experiments_started': 0}
    full = WORK / NAMES[-1]
    source_manifest = json.loads((ROOT / 'RSI/rsi-data-spring-boot/algorithm-freeze/where-v1.json').read_text(encoding='utf-8'))
    for name in NAMES:
        directory = WORK / name
        files = selected(directory)
        for relative, path in files.items():
            if path.suffix.lower() in ('.db', '.png', '.jpg', '.jpeg', '.pdf', '.zip', '.jar'):
                continue
            data = path.read_bytes()
            assert not any(value in data for value in credentials), 'Credential match: ' + relative
            assert not re.search(rb'\bsk-[A-Za-z0-9_-]{20,}\b', data), 'Possible API credential: ' + relative
            if path.suffix.lower() in ('.yaml', '.yml', '.xml', '.properties'):
                for line in data.decode('utf-8-sig', errors='replace').splitlines():
                    if line.lstrip().startswith(('#', '//')):
                        continue
                    match = re.match(r'\s*(?:[\w.-]*[.])?(?:password|passwd|api[-_]?key|secret|access[-_]?token)\s*[:=]\s*(.*?)\s*$', line, re.I)
                    if match:
                        value = match[1].split(' #')[0].strip().strip('"\'')
                        assert not value or value.startswith('${'), 'Plain credential configuration: ' + relative
                assert not re.search(rb'<password>[^<]+</password>', data), 'Password XML in ' + relative
        assert len((directory / 'README.md').read_text(encoding='utf-8').splitlines()) <= 22
        assert (directory / 'Requirement.md').is_file()
        for relative in re.findall(r'\]\(([^)]+)\)', (directory / 'README.md').read_text(encoding='utf-8')):
            if not relative.startswith('http'):
                assert (directory / relative).is_file(), relative
        archive_path = ROOT / 'publication/packages' / (name.rstrip('-') + '-Windows-x64.zip')
        with zipfile.ZipFile(archive_path) as archive:
            entries = {entry.filename.removeprefix(name + '/'): entry for entry in archive.infolist() if not entry.is_dir()}
            assert set(entries) == set(files), {'missing_in_zip': sorted(set(files) - set(entries)), 'extra_in_zip': sorted(set(entries) - set(files))}
            for relative, path in files.items():
                assert hashlib.sha256(archive.read(entries[relative])).hexdigest() == sha(path), 'ZIP byte mismatch: ' + relative
        frozen = 0
        if name in ('rsi-data-spring-boot', NAMES[-1]):
            backend = directory if name == 'rsi-data-spring-boot' else directory / 'RSI/rsi-data-spring-boot'
            assert (backend / 'algorithm-freeze/where-v1.json').read_bytes() == (ROOT / 'RSI/rsi-data-spring-boot/algorithm-freeze/where-v1.json').read_bytes()
            for entry in source_manifest['files']:
                if name == 'rsi-data-spring-boot' and entry['path'].startswith('../'):
                    relative = entry['path']
                    while relative.startswith('../'):
                        relative = relative[3:]
                    path = backend / 'algorithm-freeze/fixtures' / relative
                else:
                    path = backend / entry['path']
                assert sha(path) == entry['integratedSha256'], 'Frozen source mismatch: ' + entry['path']
                frozen += 1
            config = json.loads((backend / 'standalone.json').read_text(encoding='utf-8'))
            for bundle in config['bundles']:
                assert sha(backend / bundle['file']) == bundle['sha256']
        frontend = directory if name == 'rsi-data-platform' else directory / 'RSI/rsi-data-platform' if name == NAMES[-1] else None
        frontend_files = 0
        if frontend:
            for folder in ('app', 'src', 'public'):
                for path in (ROOT / 'RSI/rsi-data-platform' / folder).rglob('*'):
                    if path.is_file():
                        assert sha(frontend / path.relative_to(ROOT / 'RSI/rsi-data-platform')) == sha(path)
                        frontend_files += 1
        # Explicit path list prevents generated state/ignored historical files from affecting staging.
        pathspec = ROOT / 'publication' / (name + '-pathspec.bin')
        pathspec.write_bytes(b''.join(path.encode('utf-8') + b'\x00' for path in sorted(files)))
        report['repositories'][name] = {'files': len(files), 'readme_lines': len((directory / 'README.md').read_text(encoding='utf-8').splitlines()), 'frozen_inputs': frozen, 'frontend_source_files_unchanged': frontend_files, 'zip_sha256': sha(archive_path), 'zip_matches_all_publication_bytes': True, 'credential_checks': 'PASS'}
    freeze = json.loads((ROOT / 'audit/2026-11-28/merge/freeze-manifest.json').read_text(encoding='utf-8'))
    for entry in freeze['experiments']:
        relative = entry['path'].replace('dataset/WikiSQL_Where/', 'dataset/WikiSQL_Where_bak/')
        assert sha(full / relative) == entry['sha256'], 'Historical result changed: ' + relative
    report['historical_files_sha256_verified'] = len(freeze['experiments'])
    for relative in ('dataset/WikiSQL_Where/result', 'dataset/WikiSQL_Where/reports'):
        assert {p.name for p in (full / relative).iterdir()} == {'.gitkeep'}
    (ROOT / 'publication/github-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True, indent=2), flush=True)


if __name__ == '__main__':
    main()
