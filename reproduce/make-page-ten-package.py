"""Build a new ten-question source package, preserving the previous base ZIP unchanged."""
import hashlib
import json
from pathlib import Path
import zipfile

LAB = Path(__file__).resolve().parents[1]
BASE = LAB / 'delivery/RSI-Source-Base-Windows-x64.zip'
OUTPUT = LAB / 'delivery/RSI-WhereTen-Windows-x64.zip'
AUDIT = LAB / 'audit/2026-11-28/page-ten-where'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build():
    assert not OUTPUT.exists(), 'Preserve an existing package before creating a new version'
    with BASE.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == '938cb2ec23fea3fbed928fec9ba2553c0b38f257d04344daf846852818103ddc'
    replacements = {}
    for item in (LAB / 'reproduce/portable').iterdir():
        if item.is_file():
            data = item.read_bytes()
            if item.suffix.lower() == '.cmd':
                data = data.decode('utf-8').replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8')
            replacements['RSI/' + item.name] = data
    source_files = [LAB / 'RSI/rsi-data-platform/src/xpages/Login/index.tsx', LAB / 'RSI/rsi-data-platform/next.config.ts',
                    *(LAB / 'RSI/rsi-data-platform/src/xpages/Login/experiment').iterdir()]
    for item in source_files:
        replacements['RSI/' + item.relative_to(LAB).as_posix()] = item.read_bytes()
    for name in ('contracts.json', 'browser-verification.json', 'integrity.json', 'types.json'):
        replacements['RSI/validation/' + name] = (AUDIT / name).read_bytes()
    with zipfile.ZipFile(BASE) as baseline:
        manifest = json.loads(baseline.read('RSI/package-manifest.json'))
        for item in source_files:
            manifest['source_sha256'][item.relative_to(LAB).as_posix()] = digest(item.read_bytes())
        manifest.update(version='2026-11-28-where-ten-source-runtime',
                        frontend='original scaffold source; authorized Run-button ten-question experiment and results modal; Next dev',
                        no_experiments=True, experiments_automatically_started=False,
                        preset='wikisql-where-historical-success-ten-types-v1', preset_samples=10,
                        historical_predictions_included=False,
                        validation='Real backend LLM-disabled rejection path; synthetic UI success fixtures; zero real model calls')
        replacements['RSI/package-manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        package_check = {'result': 'PASS', 'baseZipSha256Verified': True, 'sourceHashesVerifiedDuringWrite': True,
                         'backendAndRuntimesInheritedUnchanged': True, 'originalPageExperimentSourceIncluded': True,
                         'credentialsIncluded': False, 'historicalPredictionsIncluded': False, 'realModelCalls': 0,
                         'realInferenceQualityVerified': False}
        replacements['RSI/validation/package-check.json'] = (json.dumps(package_check, indent=2) + '\n').encode()
        written = set()
        with zipfile.ZipFile(OUTPUT, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for entry in baseline.infolist():
                if entry.filename.startswith('RSI/validation/'):
                    continue
                data = replacements.pop(entry.filename, None)
                if data is None:
                    data = baseline.read(entry)
                relative = entry.filename.removeprefix('RSI/')
                if relative in manifest['source_sha256']:
                    assert digest(data) == manifest['source_sha256'][relative], relative
                archive.writestr(entry.filename, data)
                written.add(entry.filename)
            for name, data in replacements.items():
                archive.writestr(name, data)
                written.add(name)
        with zipfile.ZipFile(OUTPUT) as archive:
            assert archive.testzip() is None
            for relative, expected in manifest['source_sha256'].items():
                assert digest(archive.read('RSI/' + relative)) == expected, relative
            for name in archive.namelist():
                assert Path(name).name != '.env'
                assert '/.next/' not in name and '/rsi-data-platform/out/' not in name
        with OUTPUT.open('rb') as stream:
            checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
        OUTPUT.with_suffix('.zip.sha256').write_text(f'{checksum}  {OUTPUT.name}\n', encoding='ascii')
        result = {**package_check, 'zip': str(OUTPUT), 'bytes': OUTPUT.stat().st_size,
                  'entries': len(written), 'sha256': checksum, 'crcVerified': True,
                  'sourceFilesVerified': len(manifest['source_sha256'])}
        (AUDIT / 'package-check.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    build()
