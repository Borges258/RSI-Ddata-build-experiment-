"""Prepare reviewed GitHub workspaces and complete release ZIPs. Never push or run models."""
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / 'repository-plan'
PUBLICATION = ROOT / 'publication'
WORK = PUBLICATION / 'push-workspaces'
FULL_NAME = 'RSI-Ddata-build-experiment-'
SKIP = {'.git', '.idea', 'node_modules', '.next', '.standalone', 'target', '__pycache__', 'out'}
TEMPLATES = PLAN / 'templates'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode('utf-8')
    path.write_bytes(data)


def component_docs(name, port, extra):
    directory = PUBLICATION / name
    templates = TEMPLATES / name
    old = directory / 'Requirement.md'
    if not old.exists():
        write(templates / 'Requirement.md', (directory / 'README.md').read_text(encoding='utf-8') + '\n' + extra)
    elif not (templates / 'Requirement.md').exists():
        shutil.copy2(old, templates / 'Requirement.md')
    readme = f'''# {name}

环境与配置见 [Requirement.md](Requirement.md)。

**完整 ZIP：**从 [Releases](https://github.com/Borges258/{name}/releases/latest) 下载 `{name}-Windows-x64.zip`，解压后双击 `START.cmd`。{port}

**clone 源码：**

```powershell
git lfs install
git clone https://github.com/Borges258/{name}.git
cd {name}
git lfs pull
.\\START.cmd
```

停止服务双击 `STOP.cmd`。
'''
    write(templates / 'README.md', readme)
    for filename in ('README.md', 'Requirement.md'):
        shutil.copy2(templates / filename, directory / filename)


def copy_tree(source, destination):
    for current, dirs, files in os.walk(source, followlinks=False):
        dirs[:] = [name for name in dirs if name not in SKIP and not (Path(current) / name).is_junction() and not (Path(current) / name).is_symlink()]
        for name in files:
            if name.startswith('.env') or name.endswith(('.pyc', '.class', '.tsbuildinfo')) or name == 'next-env.d.ts':
                continue
            path = Path(current) / name
            target = destination / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def prepare():
    component_docs('rsi-data-platform', '浏览器打开 http://127.0.0.1:3000 。', '''
## 环境与版本

Windows 10/11 x64、系统 Windows PowerShell 5.1；放在较短、可写的目录。首次解压依赖需要磁盘空间约 3 GB。服务端口 3000 必须空闲。完整 ZIP 无需 Git；clone 需要 Git/Git LFS，并成功执行 git lfs pull。GitHub Code 页的 Download ZIP 不能代替 Release 完整包。

附带 Node 24.18.0、Next 16.2.6、React 19.2.4、TypeScript 5.9.3、Axios 1.21.1。全部传递依赖以 pnpm-lock.yaml 为准；本地 flow 1.0.3、visual-core 0.3.12 随源码附带。启动使用 Node 运行真实源码，无需 npm、pnpm 安装或手动构建。要重新联网安装时使用兼容该锁文件的 pnpm，保留本地包，不运行升级命令。

页面十题使用浏览器即可，无需 Python/Playwright；需要后端另以 START-LLM.cmd 启动在 30845，模型配置参见后端 Requirement.md。其它配置和日志路径见上文。
''')
    component_docs('rsi-data-spring-boot', '健康检查：http://127.0.0.1:30845/api/where-prior/health 。', '''
## 环境与版本

Windows 10/11 x64、系统 Windows PowerShell 5.1；放在较短、可写的目录，预留约 1 GB 磁盘空间。端口 30845、40846 必须空闲。完整 ZIP 无需 Git；clone 需要 Git/Git LFS，并成功执行 git lfs pull。GitHub Code 页的 Download ZIP 不能代替 Release 完整包。

附带 Java 8 Temurin 1.8.0_512、MariaDB 10.2.11 和正式 executable JAR。框架为 Spring Boot 2.1.9.RELEASE、Spring Cloud 2.1.3.RELEASE、Flow 0.4.14、MySQL Connector 8.0.17；传递依赖以各 POM 为准。运行无需本机 Java、Maven、Redis、Eureka 或数据库，不需要 Python/Playwright。源码构建需要完整 JDK 8（附带的是运行 JRE）、Maven 3.9.9 及可下载公共依赖的网络。

不需要执行实验时使用 START.cmd；需要模型时先将 model.env.example 复制到仓库根 .env，填写 base_url、api_key、model=gpt-5.6-sol，STOP 后使用 START-LLM.cmd。base_url 使用真实供应商接口前缀（含所需 /v1）；密钥不上传 GitHub。健康检查 READY 表示服务启动完成，不代表已执行模型实验。
''')
    # Keep the original snapshot generator aligned with the new documentation.
    generator = PLAN / 'prepare_standalone.py'
    text = generator.read_text(encoding='utf-8')
    for component in ('rsi-data-platform', 'rsi-data-spring-boot'):
        pattern = r"    \(directory / 'README.md'\).write_text\('''# " + re.escape(component) + r".*?''', encoding='utf-8'\)"
        replacement = f"    for filename in ('README.md', 'Requirement.md'):\n        shutil.copy2(ROOT / 'repository-plan/templates/{component}' / filename, directory / filename)"
        text = re.sub(pattern, lambda match: replacement, text, count=1, flags=re.S)
    generator.write_text(text, encoding='utf-8')
    # Refresh planning-only inventory after adding documentation.
    spec = importlib.util.spec_from_file_location('inventory', PLAN / 'build_inventory.py')
    inventory = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inventory)
    inventory.main()
    full = WORK / FULL_NAME
    assert (full / '.git').is_dir(), 'Clone target repositories first; preserve their history.'
    sanitized = []
    omitted = []
    with (PLAN / '仓库三-整体与实验.tsv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            relative = row['source']
            if relative.endswith('/'):
                continue
            source = ROOT / relative
            if row['action'] in ('GIT', 'LFS'):
                target = full / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            elif row['action'] == 'REVIEW' and relative.endswith(('application-remote.yaml', 'application-test.yaml')):
                text = source.read_text(encoding='utf-8')
                text = re.sub(r'(?m)^([ \t]*password:[ \t]*)[^\r\n#]+', lambda m: m[1] + '${RSI_DATABASE_PASSWORD:}', text)
                write(full / relative, text)
                sanitized.append(relative)
            elif row['action'] in ('REVIEW', 'RELEASE', 'RELEASE_REVIEW'):
                omitted.append(relative)
    # Self-contained components are used in all three target repositories.
    for name in ('rsi-data-platform', 'rsi-data-spring-boot'):
        source = PUBLICATION / name
        copy_tree(source, WORK / name)
        copy_tree(source, full / 'RSI' / name)
    # Full experiment delegation retains the original complete-workspace runner.
    relative = 'RSI/rsi-data-spring-boot/scripts/run-where-experiment.py'
    shutil.copy2(ROOT / relative, full / relative)
    for name in ('README.md', 'Requirement.md', 'project.ps1'):
        shutil.copy2(TEMPLATES / 'overall' / name, full / name)
    for name, action, model in (('START.cmd','up',False), ('START-LLM.cmd','up',True), ('STOP.cmd','down',False), ('STATUS.cmd','status',False)):
        command = f'@echo off\ncd /d "%~dp0"\n"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0project.ps1" -Action {action}'
        if model:
            command += ' -EnableLlm'
        write(full / name, (command + '\necho.\npause\n').replace('\n', '\r\n'))
    write(full / 'reproduce/stack.ps1', '''param([ValidateSet('up','down','status','check')][string]$Action='check',[switch]$EnableLlm)
$ErrorActionPreference='Stop'
$operation=if ($Action -eq 'check') {'unpack'} else {$Action}
& (Join-Path (Split-Path -Parent $PSScriptRoot) 'project.ps1') -Action $operation -EnableLlm:$EnableLlm
''')
    common = full / 'reproduce/common.ps1'
    text = common.read_text(encoding='utf-8')
    text = text.replace("@('C:/Program Files/nodejs/node.exe',", "@(\"$root/RSI/rsi-data-platform/.standalone/node/node.exe\", 'C:/Program Files/nodejs/node.exe',")
    text = text.replace('@("$root/tools/jdk8/bin/java.exe")', '@("$root/RSI/rsi-data-spring-boot/.standalone/java/bin/java.exe", "$root/tools/jdk8/bin/java.exe")')
    text = text.replace('else { "$cache/node/node_modules/playwright" }', 'else { "$PSScriptRoot/.runtime/browser/node_modules/playwright" }')
    common.write_text(text, encoding='utf-8')
    for relative in ('dataset/WikiSQL_Where/result', 'dataset/WikiSQL_Where/reports'):
        write(full / relative / '.gitkeep', '')
    write(full / '.gitignore', '.env\n.env.*\n!.env.example\n**/.standalone/\n**/node_modules/\n**/.next/\n**/target/\n**/__pycache__/\n**/.runtime/\n*.pyc\n*.tsbuildinfo\n')
    attrs = ['* -text']
    for path in sorted(full.rglob('*')):
        if path.is_file() and '.git' not in path.relative_to(full).parts and path.stat().st_size >= 10 * 1024 * 1024:
            attrs.append('/' + path.relative_to(full).as_posix() + ' filter=lfs diff=lfs merge=lfs -text')
    # Preserve exact data files already classified for LFS, including smaller SQLite inputs.
    with (PLAN / '仓库三-整体与实验.tsv').open(encoding='utf-8-sig', newline='') as stream:
        attrs += ['/' + row['source'] + ' filter=lfs diff=lfs merge=lfs -text' for row in csv.DictReader(stream, delimiter='\t') if row['action'] == 'LFS']
    write(full / '.gitattributes', '\n'.join(dict.fromkeys(attrs)) + '\n')
    report = {'repositories': {name: 'https://github.com/Borges258/' + name for name in ('rsi-data-spring-boot', 'rsi-data-platform', FULL_NAME)}, 'sanitized_full_source_configs': sanitized, 'omitted_review_or_old_release_artifacts': omitted, 'real_model_calls': 0, 'experiments_started': False, 'research_algorithm_or_history_modified': False}
    write(full / 'repository-plan/github-preparation.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    write(PUBLICATION / 'github-preparation.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=True), flush=True)


def packages():
    output = PUBLICATION / 'packages'
    output.mkdir(exist_ok=True)
    for name in ('rsi-data-spring-boot', 'rsi-data-platform', FULL_NAME):
        source = WORK / name
        filename = (name.rstrip('-') + '-Windows-x64.zip')
        path = output / filename
        temporary = path.with_suffix('.zip.new')
        count = 0
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=4, allowZip64=True) as archive:
            for current, dirs, files in os.walk(source, followlinks=False):
                dirs[:] = sorted(d for d in dirs if d not in SKIP | {'.runtime'} and not (Path(current) / d).is_junction() and not (Path(current) / d).is_symlink())
                for filename in sorted(files):
                    if filename.startswith('.env') or filename.endswith(('.pyc', '.tsbuildinfo', '.class')) or filename == 'next-env.d.ts':
                        continue
                    item = Path(current) / filename
                    relative = item.relative_to(source)
                    compression = zipfile.ZIP_STORED if item.suffix.lower() in ('.zip', '.jar', '.jpg', '.png', '.pdf') else zipfile.ZIP_DEFLATED
                    archive.write(item, (Path(name) / relative).as_posix(), compress_type=compression)
                    count += 1
        with zipfile.ZipFile(temporary) as archive:
            assert archive.testzip() is None
        os.replace(temporary, path)
        write(path.with_suffix('.zip.sha256'), sha(path) + '  ' + path.name + '\n')
        print(json.dumps({'zip': str(path), 'files': count, 'bytes': path.stat().st_size, 'sha256': sha(path)}), flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare', 'packages'))
    args = parser.parse_args()
    prepare() if args.action == 'prepare' else packages()
