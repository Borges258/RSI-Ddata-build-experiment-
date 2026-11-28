"""Assemble a Windows source-front-end runtime package without credentials or existing DB data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

LAB = Path(__file__).resolve().parents[1]
NAME = 'RSI-Source-Base-Windows-x64'
DEST = LAB / 'delivery' / 'relocation test' / NAME
SOURCE = LAB / 'RSI/rsi-data-platform'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def copy_tree(source, target, skip=()):
    """Copy actual files only; serialize pnpm directory links for local recreation on extraction."""
    links = []
    count = 0
    for current, dirs, files in os.walk(source, followlinks=False):
        current = Path(current)
        relative = current.relative_to(source)
        destination = target / relative
        destination.mkdir(parents=True, exist_ok=True)
        for name in list(dirs):
            item = current / name
            if name in skip:
                dirs.remove(name)
            elif item.is_junction() or item.is_symlink():
                resolved = item.resolve()
                if not resolved.is_relative_to(source):
                    raise ValueError(f'External dependency link not allowed: {item}')
                links.append({'link': str((destination / name).relative_to(DEST)),
                              'target': str((target / resolved.relative_to(source)).relative_to(DEST))})
                dirs.remove(name)
        for name in files:
            if name in skip or name.startswith('.env'):
                continue
            item = current / name
            if item.is_symlink():
                raise ValueError(f'Unexpected file symlink: {item}')
            shutil.copy2(item, destination / name)
            count += 1
    return links, count


def assemble():
    if DEST.exists():
        raise ValueError(f'Destination exists; preserve or rename it before assembling again: {DEST}')
    DEST.mkdir(parents=True)
    for item in (LAB / 'reproduce/portable').iterdir():
        if item.is_file():
            if item.suffix.lower() == '.cmd':
                (DEST / item.name).write_bytes(item.read_text(encoding='utf-8').replace('\r\n','\n').replace('\n','\r\n').encode('utf-8'))
            else:
                shutil.copy2(item, DEST / item.name)
    shutil.copy2(LAB / 'reproduce/model.env.example', DEST / 'model.env.example')
    (DEST / 'backend').mkdir()
    shutil.copy2(LAB / 'RSI/rsi-data-spring-boot/core-starter/target/core-starter-1.0.0-executable.jar', DEST / 'backend/core-starter.jar')
    print('Copying original frontend source and installed dependencies...', flush=True)
    links, count = copy_tree(SOURCE, DEST / 'RSI/rsi-data-platform',
        skip=('.git', '.idea', '.next', 'out', 'tsconfig.tsbuildinfo'))
    copy_tree(LAB / 'RSI/rsi-data-visual', DEST / 'RSI/rsi-data-visual',
        skip=('.git', '.idea', 'node_modules', '.cache', 'deploy'))
    copy_tree(LAB / 'RSI/rsi-data-spring-boot', DEST / 'RSI/rsi-data-spring-boot',
        skip=('.git', '.idea', 'target', 'engineering-runs', '__pycache__'))
    (DEST / 'dependency-links.json').write_text(json.dumps(links, ensure_ascii=True, indent=2), encoding='utf-8')
    print(f'Copied {count} frontend files; {len(links)} relocatable dependency links.', flush=True)
    copy_tree(LAB / 'tools/jdk8/jre', DEST / 'runtime/java')
    copy_tree(LAB / 'audit/2026-11-28/merge/local-db/bin', DEST / 'runtime/database')
    (DEST / 'runtime/node').mkdir(parents=True)
    node = Path(shutil.which('node') or 'C:/Program Files/nodejs/node.exe')
    shutil.copy2(node, DEST / 'runtime/node/node.exe')
    # Keep the database binary's original archive metadata and notices when present.
    licenses = DEST / 'runtime/notices'
    licenses.mkdir()
    for jar in (LAB / '.m2/repository').glob('ch/vorburger/**/mariaDB4j-db-win*/**/*.jar'):
        with zipfile.ZipFile(jar) as archive:
            for entry in archive.namelist():
                if not entry.endswith('/') and any(word in entry.lower() for word in ('license', 'notice', 'copying')):
                    (licenses / (jar.stem + '-' + Path(entry).name)).write_bytes(archive.read(entry))
    source_hashes = {}
    for directory in ('app', 'src', 'public'):
        for item in (SOURCE / directory).rglob('*'):
            if item.is_file(): source_hashes[f'RSI/rsi-data-platform/{item.relative_to(SOURCE).as_posix()}'] = sha(item)
    for directory in ('src', 'dist', 'types'):
        for item in (LAB / 'RSI/rsi-data-visual' / directory).rglob('*'):
            if item.is_file(): source_hashes[f'RSI/rsi-data-visual/{item.relative_to(LAB / "RSI/rsi-data-visual").as_posix()}'] = sha(item)
    for item in (DEST / 'RSI/rsi-data-spring-boot').rglob('*'):
        if item.is_file(): source_hashes[item.relative_to(DEST).as_posix()] = sha(item)
    manifest = {'version': '2026-11-28-source-runtime', 'platform': 'Windows x64',
        'frontend': 'original source executed by Next dev; no exported/static page deployment',
        'backend': 'original official AppStarter executable JAR, byte-identical',
        'database': 'bundled MariaDB initializes a new local data directory at first start',
        'node': subprocess.check_output([str(node), '--version'], text=True).strip(),
        'personal_env_excluded': True, 'no_existing_database_data': True, 'no_experiments': True,
        'dependency_link_count': len(links), 'source_sha256': source_hashes,
        'runtime_sha256': {relative: sha(DEST / relative) for relative in (
            'runtime/node/node.exe', 'runtime/java/bin/java.exe', 'runtime/database/bin/mysqld.exe')},
        'jar_sha256': sha(DEST / 'backend/core-starter.jar')}
    (DEST / 'package-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Assembled: {DEST}', flush=True)


def archive():
    output = LAB / 'delivery' / f'{NAME}.zip'
    if output.exists(): raise ValueError(f'Archive already exists: {output}')
    # Walk without following junctions: launch-time local links will be reconstructed from the manifest.
    count = 0
    runtime_only = {DEST / 'run', DEST / 'logs', DEST / 'data', DEST / 'RSI/rsi-data-platform/.next'}
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for current, dirs, files in os.walk(DEST, followlinks=False):
            current = Path(current)
            dirs[:] = [name for name in dirs if current / name not in runtime_only
                       and not (current / name).is_junction() and not (current / name).is_symlink()]
            for name in files:
                if name in ('.env', 'OPEN-ME.txt') or name.startswith('.env.'):
                    continue
                item = current / name
                # A short ZIP root also avoids Windows Explorer's traditional path length limit.
                archive.write(item, (Path('RSI') / item.relative_to(DEST)).as_posix())
                count += 1
    digest = sha(output)
    output.with_suffix('.zip.sha256').write_text(f'{digest}  {output.name}\n', encoding='ascii')
    print(json.dumps({'zip': str(output), 'bytes': output.stat().st_size, 'files': count, 'sha256': digest}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('assemble', 'archive'))
    args = parser.parse_args()
    assemble() if args.action == 'assemble' else archive()
