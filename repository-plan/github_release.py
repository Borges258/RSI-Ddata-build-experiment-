"""Publish approved release ZIPs using Git's credential helper; never log credentials."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OWNER = 'Borges258'
REPOS = ('rsi-data-spring-boot', 'rsi-data-platform', 'RSI-Ddata-build-experiment-')
TAG = 'v2026.11.28'


def credential():
    environment = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
    result = subprocess.run([shutil.which('git'), 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n', text=True, capture_output=True, env=environment, timeout=45)
    values = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    if result.returncode or not values.get('password'):
        raise RuntimeError('No usable GitHub credential is available from the configured Git credential helper.')
    return values['password']


def api(token, path, method='GET', data=None, missing=False):
    headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'RSI-publication'}
    if data is not None:
        data = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request('https://api.github.com' + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as error:
        if missing and error.code == 404:
            return None
        try:
            message = json.loads(error.read()).get('message', '')
        except Exception:
            message = ''
        raise RuntimeError(f'GitHub API {method} {path}: HTTP {error.code}: {message}') from None


def upload_file(token, url, path):
    parsed = urllib.parse.urlsplit(url)
    connection = http.client.HTTPSConnection(parsed.hostname, timeout=180)
    try:
        target = parsed.path + '?' + urllib.parse.urlencode({'name': path.name})
        connection.putrequest('POST', target)
        connection.putheader('Authorization', 'Bearer ' + token)
        connection.putheader('User-Agent', 'RSI-publication')
        connection.putheader('Accept', 'application/vnd.github+json')
        connection.putheader('Content-Type', 'application/zip' if path.suffix == '.zip' else 'text/plain')
        connection.putheader('Content-Length', str(path.stat().st_size))
        connection.endheaders()
        sent = 0
        progress = 0
        with path.open('rb') as stream:
            while chunk := stream.read(1024 * 1024):
                connection.send(chunk)
                sent += len(chunk)
                if sent // (100 * 1024 * 1024) > progress:
                    progress = sent // (100 * 1024 * 1024)
                    print(f'{path.name}: sent {sent}/{path.stat().st_size} bytes', flush=True)
        response = connection.getresponse()
        data = json.loads(response.read())
        if response.status != 201:
            raise RuntimeError(f'GitHub upload {path.name}: HTTP {response.status}: {data.get("message", "")}')
        return data
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('inspect', 'upload', 'verify'))
    parser.add_argument('--repo', choices=REPOS)
    args = parser.parse_args()
    token = credential()
    if args.action == 'inspect':
        for name in REPOS:
            data = api(token, f'/repos/{OWNER}/{name}')
            print(json.dumps({'repo': data['full_name'], 'default_branch': data['default_branch'], 'private': data['private'], 'permissions': data.get('permissions')}), flush=True)
        return
    assert args.repo, '--repo is required'
    base = f'/repos/{OWNER}/{args.repo}'
    release = api(token, base + '/releases/tags/' + TAG, missing=True)
    if args.action == 'upload':
        if release is None:
            release = api(token, base + '/releases', 'POST', {'tag_name': TAG, 'target_commitish': 'main', 'name': 'Windows x64 完整启动包 · 2026-11-28', 'body': '下载下方 ZIP，解压后按 README 启动；环境与配置见 Requirement.md。完整包包含源码及实际运行依赖。', 'draft': False, 'prerelease': False})
        prefix = args.repo.rstrip('-')
        path = ROOT / 'publication/packages' / (prefix + '-Windows-x64.zip')
        for item in (path, path.with_suffix('.zip.sha256')):
            assets = api(token, base + f'/releases/{release["id"]}/assets')
            existing = next((asset for asset in assets if asset['name'] == item.name), None)
            with item.open('rb') as stream:
                digest = 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest()
            if existing:
                if existing.get('digest') == digest and existing['size'] == item.stat().st_size and existing['state'] == 'uploaded':
                    print('Already uploaded and hash matches: ' + item.name, flush=True)
                    continue
                raise RuntimeError('An existing release asset differs; preserved without replacement: ' + item.name)
            uploaded = upload_file(token, release['upload_url'].split('{')[0], item)
            assert uploaded['size'] == item.stat().st_size
            if uploaded.get('digest'):
                assert uploaded['digest'] == digest, item.name
            print(json.dumps({'asset': uploaded['name'], 'bytes': uploaded['size'], 'url': uploaded['browser_download_url'], 'digest': uploaded.get('digest')}), flush=True)
    release = api(token, base + '/releases/tags/' + TAG)
    assets = api(token, base + f'/releases/{release["id"]}/assets')
    report = {'repo': args.repo, 'release': release['html_url'], 'assets': [{'name': a['name'], 'size': a['size'], 'state': a['state'], 'digest': a.get('digest')} for a in assets]}
    output = ROOT / 'publication' / ('release-' + args.repo + '.json')
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
