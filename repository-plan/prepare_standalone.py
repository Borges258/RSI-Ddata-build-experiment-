"""Prepare independent publication snapshots; never edit the research workspace."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'publication'
SKIP = {'.git', '.idea', 'node_modules', '.next', '.cache', 'target', 'out', 'deploy', '__pycache__'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def copy_sources(source, target, skip_gitignore=False):
    for folder, dirs, files in os.walk(source, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for name in files:
            if name.startswith('.env') or name.endswith(('.tsbuildinfo', '.pyc', '.class')) or name == 'next-env.d.ts':
                continue
            if skip_gitignore and name == '.gitignore':
                continue
            path = Path(folder) / name
            dest = target / path.relative_to(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)


def sanitize(data):
    text = data.decode('utf-8')
    return re.sub(r'(?m)^([ \t]*password:[ \t]*)[^\r\n#]+', lambda m: m[1] + '${RSI_DATABASE_PASSWORD:}', text).encode('utf-8')


def relocate_shim(data, path, source):
    if '.bin' not in path.relative_to(source).parts:
        return data
    relative = os.path.relpath(source, path.parent)
    if path.suffix.lower() == '.cmd':
        replacement = '%~dp0' + relative
    else:
        replacement = '$basedir/' + relative.replace('\\', '/')
    text = data.decode('utf-8')
    for prefix in [str(source), source.as_posix(), str(source).replace('\\', '\\\\')]:
        text = text.replace(prefix, replacement)
    return text.encode('utf-8')


def bundle_tree(archive, source, prefix, skip=()):
    for folder, dirs, files in os.walk(source, followlinks=False):
        dirs[:] = [d for d in dirs if d not in skip and not (Path(folder) / d).is_junction() and not (Path(folder) / d).is_symlink()]
        for name in files:
            path = Path(folder) / name
            archive.write(path, (Path(prefix) / path.relative_to(source)).as_posix())


def add_bundle(directory, config, id_, name, probe, writer):
    path = directory / 'bundled' / name
    print('Bundling ' + str(path.relative_to(ROOT)), flush=True)
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
        writer(archive)
    config['bundles'].append({'id': id_, 'file': 'bundled/' + name, 'sha256': sha(path), 'probe': probe})


def setup(directory, component):
    (directory / 'bundled').mkdir(parents=True)
    shutil.copy2(ROOT / 'repository-plan/templates/standalone.ps1', directory / 'standalone.ps1')
    for name, action, enable in [('START.cmd', 'up', False), ('STOP.cmd', 'down', False), ('STATUS.cmd', 'status', False)]:
        text = '@echo off\r\ncd /d "%~dp0"\r\n"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0standalone.ps1" -Action ' + action + '\r\necho.\r\npause\r\n'
        (directory / name).write_bytes(text.encode('utf-8'))
    (directory / '.gitignore').write_text('.env\n.env.*\n!.env.example\n.standalone/\nnode_modules/\n.next/\nout/\n.idea/\n**/target/\n*.tsbuildinfo\nnext-env.d.ts\n', encoding='utf-8')
    (directory / '.gitattributes').write_text('* -text\n/bundled/*.zip filter=lfs diff=lfs merge=lfs -text\n/bundled/*.jar filter=lfs diff=lfs merge=lfs -text\n', encoding='utf-8')
    return {'component': component, 'platform': 'Windows 10/11 x64', 'bundles': []}


def frontend():
    source = ROOT / 'RSI/rsi-data-platform'
    directory = OUT / 'rsi-data-platform'
    copy_sources(source, directory)
    copy_sources(ROOT / 'RSI/rsi-data-visual', directory / 'node_horsecoder/@horsecoder/visual-core', skip_gitignore=True)
    package = json.loads((directory / 'package.json').read_text(encoding='utf-8'))
    package['dependencies']['@horsecoder/visual-core'] = 'file:./node_horsecoder/@horsecoder/visual-core'
    (directory / 'package.json').write_text(json.dumps(package, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lock = (directory / 'pnpm-lock.yaml').read_text(encoding='utf-8')
    lock = lock.replace('file:../rsi-data-visual', 'file:./node_horsecoder/@horsecoder/visual-core').replace('directory: ../rsi-data-visual', 'directory: ./node_horsecoder/@horsecoder/visual-core')
    (directory / 'pnpm-lock.yaml').write_text(lock, encoding='utf-8')
    config = setup(directory, 'frontend')
    def node_bundle(archive):
        archive.write(Path(shutil.which('node')), '.standalone/node/node.exe')
        for name in ['msvcp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll']:
            archive.write(ROOT / 'tools/jdk8/jre/bin' / name, '.standalone/node/' + name)
    add_bundle(directory, config, 'node', 'node-win-x64.zip', '.standalone/node/node.exe', node_bundle)
    links = []
    def dependencies(archive):
        for folder, dirs, files in os.walk(source / 'node_modules', followlinks=False):
            current = Path(folder)
            for name in list(dirs):
                path = current / name
                if path.is_junction() or path.is_symlink():
                    target = path.resolve()
                    if not target.is_relative_to(source):
                        raise ValueError('External dependency link: ' + str(path))
                    links.append({'link': path.relative_to(source).as_posix(), 'target': target.relative_to(source).as_posix()})
                    dirs.remove(name)
            for name in files:
                path = current / name
                if name in {'.modules.yaml', '.pnpm-workspace-state-v1.json'}:
                    continue
                if path == source / 'node_modules/.pnpm/lock.yaml':
                    archive.writestr(path.relative_to(source).as_posix(), lock)
                elif '.bin' in path.relative_to(source).parts:
                    archive.writestr(path.relative_to(source).as_posix(), relocate_shim(path.read_bytes(), path, source))
                else:
                    archive.write(path, path.relative_to(source).as_posix())
    add_bundle(directory, config, 'dependencies', 'frontend-dependencies-win-x64.zip', 'node_modules/.pnpm/lock.yaml', dependencies)
    (directory / 'dependency-links.json').write_text(json.dumps(links, indent=2) + '\n', encoding='utf-8')
    (directory / 'standalone.json').write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')
    for filename in ('README.md', 'Requirement.md'):
        shutil.copy2(ROOT / 'repository-plan/templates/rsi-data-platform' / filename, directory / filename)
    return directory


def backend():
    source = ROOT / 'RSI/rsi-data-spring-boot'
    directory = OUT / 'rsi-data-spring-boot'
    copy_sources(source, directory)
    for name in ['application-remote.yaml', 'application-test.yaml']:
        path = directory / 'core-starter/src/main/resources' / name
        path.write_bytes(sanitize(path.read_bytes()))
    freeze = json.loads((source / 'algorithm-freeze/where-v1.json').read_text(encoding='utf-8'))
    for entry in freeze['files']:
        relative = entry['path']
        if not relative.startswith('../'):
            continue
        external_source = (source / relative).resolve()
        while relative.startswith('../'):
            relative = relative[3:]
        fixture = directory / 'algorithm-freeze/fixtures' / relative
        fixture.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(external_source, fixture)
    test = directory / 'core-test/src/test/java/com/horsecoder/agentlab/whereprior/WhereAlgorithmFreezeTest.java'
    text = test.read_text(encoding='utf-8')
    old = 'Path source = backend.resolve(entry.path("path").asText()).normalize();'
    new = '''Path source = backend.resolve(entry.path("path").asText()).normalize();
            if (entry.path("path").asText().startsWith("../")) {
                String relative = entry.path("path").asText();
                while (relative.startsWith("../")) relative = relative.substring(3);
                source = backend.resolve("algorithm-freeze/fixtures").resolve(relative).normalize();
            }'''
    assert old in text
    test.write_text(text.replace(old, new), encoding='utf-8')
    pom = directory / 'pom.xml'
    text = re.sub(r'\s*<distributionManagement>.*?</distributionManagement>', '', pom.read_text(encoding='utf-8'), flags=re.S)
    text = text.replace('http://central.horsecoder.com:8081/repository/maven-releases/', 'file://${maven.multiModuleProjectDirectory}/vendor/maven')
    pom.write_text(text, encoding='utf-8')
    for sub in ['com/horsecoder', 'cc/eamon/open']:
        origin = ROOT / '.m2/repository' / sub
        for path in origin.rglob('*'):
            if path.is_file() and path.suffix in {'.jar', '.pom', '.sha1', '.md5'}:
                dest = directory / 'vendor/maven' / sub / path.relative_to(origin)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, dest)
    config = setup(directory, 'backend')
    jar = directory / 'bundled/core-starter.jar'
    with zipfile.ZipFile(source / 'core-starter/target/core-starter-1.0.0-executable.jar') as original, zipfile.ZipFile(jar, 'w') as target:
        for entry in original.infolist():
            data = original.read(entry)
            if entry.filename in {'BOOT-INF/classes/application-remote.yaml', 'BOOT-INF/classes/application-test.yaml'}:
                data = sanitize(data)
            target.writestr(entry, data)
    config['bundles'].append({'id': 'backend-jar', 'file': 'bundled/core-starter.jar', 'sha256': sha(jar), 'probe': 'bundled/core-starter.jar'})
    add_bundle(directory, config, 'java', 'java8-win-x64.zip', '.standalone/java/bin/java.exe', lambda z: bundle_tree(z, ROOT / 'tools/jdk8/jre', '.standalone/java'))
    add_bundle(directory, config, 'database', 'mariadb-win-x64.zip', '.standalone/database/bin/mysqld.exe', lambda z: bundle_tree(z, ROOT / 'audit/2026-11-28/merge/local-db/bin', '.standalone/database'))
    (directory / 'standalone.json').write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')
    # This entry delegates only to this repository's launcher; no parent-workspace discovery.
    (directory / 'core-starter/run-scaffold.ps1').write_text('''param([Alias('Profile')][ValidateSet('dev')][string]$SpringProfile='dev', [int]$Port=30845, [string]$EnvironmentFile, [switch]$EnableLlm)
& (Join-Path (Split-Path -Parent $PSScriptRoot) 'standalone.ps1') -Action up -Port $Port -EnvironmentFile $EnvironmentFile -EnableLlm:$EnableLlm
''', encoding='utf-8')
    (directory / 'scripts/run-where-experiment.py').write_text('''"""Explicit delegation to a complete experiment workspace; never infer a parent directory."""
import argparse
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description='Full experiments belong to the complete project repository. This backend starts independently with START.cmd.')
parser.add_argument('cohort', choices=['formal', 'return'])
parser.add_argument('--workspace', type=Path, required=True, help='Explicit root of the complete experiment project')
args, extra = parser.parse_known_args()
entry = args.workspace.resolve() / 'RSI/rsi-data-spring-boot/scripts/run-where-experiment.py'
if not entry.is_file() or entry.resolve() == Path(__file__).resolve():
    parser.error('Select a complete experiment workspace with RSI/ and dataset/. No experiment was started.')
raise SystemExit(subprocess.call([sys.executable, '-B', str(entry), args.cohort, *extra]))
''', encoding='utf-8')
    shutil.copy2(ROOT / 'reproduce/model.env.example', directory / 'model.env.example')
    (directory / 'START-LLM.cmd').write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\n"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0standalone.ps1" -Action up -EnableLlm\r\npause\r\n')
    for filename in ('README.md', 'Requirement.md'):
        shutil.copy2(ROOT / 'repository-plan/templates/rsi-data-spring-boot' / filename, directory / filename)
    return directory


def package_component(directory):
    packages = OUT / 'packages'
    packages.mkdir(exist_ok=True)
    output = packages / (directory.name + '-Windows-x64.zip')
    if output.exists():
        raise RuntimeError('Preserve the existing standalone package: ' + str(output))
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
        for folder, dirs, files in os.walk(directory, followlinks=False):
            dirs[:] = [name for name in dirs if name not in SKIP | {'.standalone'}]
            for name in files:
                if name.startswith('.env') or name.endswith(('.tsbuildinfo', '.pyc', '.class')) or name == 'next-env.d.ts':
                    continue
                path = Path(folder) / name
                archive.write(path, (Path(directory.name) / path.relative_to(directory)).as_posix())
    output.with_suffix('.zip.sha256').write_text(sha(output) + '  ' + output.name + '\n', encoding='ascii')
    return output


def main():
    if OUT.exists():
        raise RuntimeError('Preserve the existing publication directory before preparing a new version.')
    OUT.mkdir()
    front = frontend()
    back = backend()
    for directory in [front, back]:
        package_component(directory)
    record = {'directories': [str(p.relative_to(ROOT)) for p in [front, back]], 'original_projects_modified': False,
              'experiments_started': False, 'git_mutations': False}
    (OUT / 'preparation.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(record), flush=True)


if __name__ == '__main__':
    main()
