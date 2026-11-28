"""Inventory the three proposed repositories without copying or changing project files.

Only files in this script's directory are written. No Git mutation or network request.
"""
from __future__ import annotations

import collections
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ROWS: list[dict] = []
FINDINGS: list[dict] = []
ARTIFACTS: list[dict] = []
MIB = 1024 * 1024
COMPONENT_ROOTS = {
    "platform": "publication/rsi-data-platform/",
    "backend": "publication/rsi-data-spring-boot/",
}


def put(repo, path, action, reason, directory=False):
    relative = path.relative_to(ROOT).as_posix()
    base = COMPONENT_ROOTS.get(repo, "")
    destination = relative.removeprefix(base)
    ROWS.append(dict(repository=repo, action=action, source=relative + ("/" if directory else ""),
                     destination=destination + ("/" if directory else ""),
                     bytes="" if directory else path.stat().st_size, reason=reason))


def excluded_directory(relative, name):
    if relative == "publication":
        return "两个独立仓库的发布目录，分别按组件清单纳入，不在整体仓库重复嵌套"
    if name == ".git":
        return "嵌套 Git 元数据；整体仓库应保存普通源码文件，不能直接加入为 gitlink"
    if name in {"node_modules", ".next", ".cache", ".idea", "__pycache__", ".runtime", "target", "out", ".screenshots"}:
        return "本机依赖、生成物、IDE 或运行目录；可执行 JAR 单列为 Release"
    if relative in {".agentlab-run", ".m2", ".pnpm-store", "tools", "归档", "ps1", "test-output"}:
        return "本机工具、缓存、重复项目或旧启动入口；本地保留，不作为当前仓库入口"
    if relative in {"delivery/relocation test", "delivery/ten check", "delivery/unzip check"}:
        return "交付包解压验证副本，包含重复源码、依赖和数据库"
    if relative in {"audit/2026-11-28/merge/local-db", "audit/2026-11-28/merge/runtime",
                    "audit/2026-11-28/merge/baseline-classes", "audit/2026-11-28/classes",
                    "dataset/WikiSQL/archive/runtime_cache", "RSI/rsi-data-visual/deploy"}:
        return "数据库/运行状态/编译缓存；所需运行时由免安装包或 REPRO_* 路径提供"
    return None


def classify(path):
    rel = path.relative_to(ROOT).as_posix()
    if path.name in {".env", ".json"} or (path.name.startswith(".env.") and not path.name.endswith(".example")):
        return "LOCAL", "真实环境配置或用途未确认文件，不上传"
    if path.suffix in {".pid", ".pyc", ".class", ".tsbuildinfo"} or path.name == "next-env.d.ts":
        return "LOCAL", "本机状态或自动生成文件"
    if rel.startswith("delivery/") and path.suffix == ".zip":
        return "RELEASE", "第三个整体仓库的交付附件；不放普通 Git 提交"
    if rel == "audit/2026-11-28/merge/obsolete-paths.zip":
        return "REVIEW", "废弃链路历史压缩快照；需检查压缩包内容，不能作为当前启动入口"
    if rel.startswith("RSI/rsi-data-platform/"):
        return "GIT", "当前前端源码、配置、锁文件与必需 node_horsecoder 本地包"
    if rel.startswith("RSI/rsi-data-spring-boot/"):
        return "GIT", "当前后端全模块源码、资源、冻结清单和工程脚本"
    if rel.startswith("RSI/rsi-data-visual/"):
        return "GIT", "整体仓库必需的 visual 源码/类型；当前 dist 是前端本地依赖入口"
    if rel.startswith("dataset/"):
        # Preserve historical records and logs byte for byte; do not apply a global *.log ignore.
        if "/data/" in rel and path.suffix in {".db", ".jsonl"}:
            return "LFS", "数据集/SQLite 原始数据，保留原相对路径与字节"
        if rel.startswith("dataset/WikiSQL/results/formal_test/test/") and path.suffix == ".jsonl":
            return "LFS", "历史完整 SQL 对照原始记录；沿用 WikiSQL 已有 LFS 意图"
        if path.stat().st_size >= 10 * MIB:
            return "LFS", "较大的实验原始记录，保留原相对路径与字节"
        return "GIT", "数据清单、实验脚本、逐题结果、评估、报告或历史探索记录"
    if rel.startswith("Absolute_Prototype/"):
        return "GIT", "三个原型源码快照；用于比对，不作为当前启动代码"
    if rel.startswith("audit/"):
        if path.suffix == ".jar":
            return "LOCAL", "审计时的 classpath/编译辅助包，非交付运行入口"
        return "GIT", "工程审计、冻结原始源码/清单、验证脚本或验收记录；不是正式实验结果"
    if rel.startswith("reproduce/"):
        return "GIT", "当前启动、实验、打包和校验材料；运行时与依赖不随源码提交"
    if rel.startswith("delivery/"):
        return "GIT", "交付说明、校验和与工程验收记录"
    if rel.startswith("repository-plan/"):
        return "GIT", "仓库划分材料与只读盘点工具"
    return "GIT", "根目录设计说明、研究文稿、环境记录或知识图"


def inspect_tree(directory):
    for entry in sorted(os.scandir(directory), key=lambda e: e.name):
        path = Path(entry.path)
        rel = path.relative_to(ROOT).as_posix()
        if entry.is_symlink() or entry.stat(follow_symlinks=False).st_file_attributes & 0x400:
            put("full", path, "REVIEW", "文件系统符号链接或 junction；需确认目标可移植性", entry.is_dir())
            continue
        if entry.is_dir(follow_symlinks=False):
            reason = excluded_directory(rel, entry.name)
            if reason:
                put("full", path, "LOCAL", reason, True)
            else:
                inspect_tree(path)
        elif entry.is_file(follow_symlinks=False):
            # Inventory files describe the inventory; avoid self-size feedback on regeneration.
            if path.parent == HERE and path.suffix in {".tsv", ".json"}:
                continue
            action, reason = classify(path)
            put("full", path, action, reason)


def inspect_component(directory, repo):
    for entry in sorted(os.scandir(directory), key=lambda e: e.name):
        path = Path(entry.path)
        if entry.is_symlink() or entry.stat(follow_symlinks=False).st_file_attributes & 0x400:
            put(repo, path, "LOCAL", "首次启动后重建的本地依赖链接，不提交", entry.is_dir())
        elif entry.is_dir(follow_symlinks=False):
            if entry.name in SKIP_COMPONENT:
                put(repo, path, "LOCAL", "本机依赖、编译或运行状态；原始依赖包在本仓库 bundled 中", True)
            else:
                inspect_component(path, repo)
        elif entry.is_file(follow_symlinks=False):
            if entry.name.startswith('.env') or path.suffix in {'.tsbuildinfo', '.pyc', '.class'} or entry.name == 'next-env.d.ts':
                put(repo, path, "LOCAL", "真实环境配置或生成文件")
            elif path.parent.name == 'bundled' and path.suffix in {'.zip', '.jar'}:
                put(repo, path, "LFS", "本仓库独立启动必需的已校验二进制材料；必须上传实际 LFS 对象")
            else:
                put(repo, path, "GIT", "独立发布副本：源码、仓库内依赖、启动器或说明")


SKIP_COMPONENT = {'.git', '.idea', 'node_modules', '.next', '.standalone', 'target', '__pycache__', 'out'}


def scan_credentials():
    values = []
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if line.lstrip().startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip().strip("\"'")
            if re.search(r"(?i)(api.?key|secret|password|token)", key) and len(value) >= 8:
                values.append(value.encode())
    for row in ROWS:
        if row["action"] not in {"GIT", "LFS"} or row["source"].endswith("/"):
            continue
        path = ROOT / row["source"]
        if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".pdf", ".db", ".zip", ".jar"}:
            continue
        content = path.read_bytes()
        issues = []
        if any(value in content for value in values):
            issues.append("匹配根 .env 的凭据值，值不展示")
        if re.search(rb"\bsk-[A-Za-z0-9_-]{20,}\b", content):
            issues.append("疑似硬编码 API 密钥，值不展示")
        if path.suffix.lower() in {".yaml", ".yml", ".properties", ".xml"}:
            text = content.decode("utf-8-sig", errors="replace")
            for number, line in enumerate(text.splitlines(), 1):
                if line.lstrip().startswith(("#", "//")):
                    continue
                match = re.match(r"\s*(?:[\w.-]*[.])?(?:password|passwd|api[-_]?key|secret|access[-_]?token|auth[-_]?token)\s*[:=]\s*(.*?)\s*$", line, re.I)
                if match:
                    value = match[1].split(" #")[0].strip().strip("\"'")
                    if value and not value.startswith("${"):
                        issues.append(f"第 {number} 行存在非空凭据字段，值不展示")
            if re.search(r"<password>[^<]+</password>", text):
                issues.append("XML 含 password 标签，需核对真实值")
        if issues:
            row["action"] = "REVIEW"
            row["reason"] = "；".join(issues) + "；原文件保留，发布副本处理后才能纳入"
            FINDINGS.append({"path": row["source"], "findings": issues})


def write_tsv(name, rows):
    columns = ["repository", "action", "source", "destination", "bytes", "reason"]
    with (HERE / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def inspect_artifacts():
    def inspect_zip(archive, prefix=""):
        findings = []
        for item in archive.infolist():
            name = item.filename
            if name.rsplit("/", 1)[-1] == ".env":
                findings.append({"entry": prefix + name, "finding": "包含真实环境文件名，须人工核查"})
            if not name.endswith((".yaml", ".yml", ".properties")) or "/node_modules/" in name or name.startswith('node_modules/'):
                continue
            for number, line in enumerate(archive.read(item).decode("utf-8-sig", errors="replace").splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                match = re.match(r"\s*(?:[\w.-]*[.])?(?:password|passwd|api[-_]?key|secret|access[-_]?token|auth[-_]?token)\s*[:=]\s*(.*?)\s*$", line, re.I)
                if match:
                    value = match[1].split(" #")[0].strip().strip("\"'")
                    if value and not value.startswith("${"):
                        findings.append({"entry": prefix + name, "line": number, "finding": "非空凭据字段，值不展示"})
        return findings

    paths = sorted({row["source"] for row in ROWS if (row["action"] == "RELEASE" and row['source'].endswith(('.zip', '.jar'))) or
                    (row["repository"] in COMPONENT_ROOTS and row["action"] == "LFS" and row["source"].endswith(('.zip', '.jar')))})
    for relative in paths:
        path = ROOT / relative
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        with zipfile.ZipFile(path) as archive:
            findings = inspect_zip(archive)
            if path.suffix == ".zip":
                for name in archive.namelist():
                    if name.endswith(".jar"):
                        with zipfile.ZipFile(io.BytesIO(archive.read(name))) as nested:
                            findings.extend(inspect_zip(nested, name + "!/"))
        ARTIFACTS.append({"path": relative, "bytes": path.stat().st_size, "sha256": digest,
                          "credential_config_findings": findings})
        if findings:
            for row in ROWS:
                if row["source"] == relative and row["action"] in {"RELEASE", "LFS"}:
                    row["action"] = "RELEASE_REVIEW" if row["action"] == "RELEASE" else "REVIEW"
                    row["reason"] += "；包内配置含非空凭据字段，处理发布副本后才能上传"


def main():
    inspect_tree(ROOT)
    for repo, prefix in COMPONENT_ROOTS.items():
        inspect_component(ROOT / prefix, repo)
    scan_credentials()
    jar = ROOT / "RSI/rsi-data-spring-boot/core-starter/target/core-starter-1.0.0-executable.jar"
    if jar.exists():
        put('full', jar, "RELEASE", "原研究工作区 JAR，仅历史附件候选；独立后端使用 publication 内脱敏发布版本")
    for repo, component in [('platform', 'rsi-data-platform'), ('backend', 'rsi-data-spring-boot')]:
        package = ROOT / 'publication/packages' / (component + '-Windows-x64.zip')
        for asset in [package, package.with_suffix('.zip.sha256')]:
            if asset.exists():
                put(repo, asset, 'RELEASE', '此组件的完整独立交付附件；ZIP 含实际依赖对象，下载后解压运行 START.cmd')
                ROWS[-1]['destination'] = '(GitHub Release)/' + asset.name
    inspect_artifacts()
    # Existence of empty output directories must be recorded: Git cannot retain empty directories.
    for relative in ["dataset/WikiSQL_Where/result", "dataset/WikiSQL_Where/reports"]:
        path = ROOT / relative
        if path.is_dir() and not any(path.iterdir()):
            put("full", path, "GIT", "空输出目录；发布副本使用占位文件或运行前创建，不能伪造实验结果", True)
    for repo, name in [("platform", "仓库一-前端.tsv"), ("backend", "仓库二-后端.tsv"), ("full", "仓库三-整体与实验.tsv")]:
        write_tsv(name, [row for row in ROWS if row["repository"] == repo])
    write_tsv("本地保留.tsv", [row for row in ROWS if row["repository"] == "full" and row["action"] == "LOCAL"])
    lfs_paths = sorted(row["source"] for row in ROWS if row["repository"] == "full" and row["action"] == "LFS")
    attributes = ["# Draft only: not active in any existing repository.",
                  "# Preserve source bytes and frozen experiment hashes across Windows checkouts.", "* -text", ""]
    attributes.extend('/' + p + ' filter=lfs diff=lfs merge=lfs -text' for p in lfs_paths)
    (HERE / "整体仓库.gitattributes.example").write_text("\n".join(attributes) + "\n", encoding="utf-8")
    stats = {}
    for repo in ["platform", "backend", "full"]:
        counts = collections.defaultdict(lambda: {"entries": 0, "file_bytes": 0})
        for row in ROWS:
            if row["repository"] == repo:
                counts[row["action"]]["entries"] += 1
                counts[row["action"]]["file_bytes"] += row["bytes"] or 0
        stats[repo] = dict(counts)
    freeze = json.loads((ROOT / "audit/2026-11-28/merge/freeze-manifest.json").read_text())
    selected = {r["source"]: r["action"] for r in ROWS if r["repository"] == "full"}
    historical = [item["path"].replace("dataset/WikiSQL_Where/", "dataset/WikiSQL_Where_bak/") for item in freeze["experiments"]]
    missing = [p for p in historical if selected.get(p) not in {"GIT", "LFS"}]
    summary = {"date": "2026-11-28", "scope": "local publication inventory only; no Git changes or experiments",
               "stats": stats, "credential_findings": FINDINGS,
               "artifacts": ARTIFACTS,
               "historical_manifest_entries": len(historical), "historical_entries_not_in_git_or_lfs": missing,
               "new_formal_results_empty": not any((ROOT / "dataset/WikiSQL_Where/result").iterdir()),
               "new_formal_reports_empty": not any((ROOT / "dataset/WikiSQL_Where/reports").iterdir()),
               "review_note": "REVIEW/RELEASE_REVIEW 不能直接上传；目录排除条目不展开缓存。扫描包括根 env 凭据匹配、文本疑似密钥、配置凭据字段及附件内配置；不等同完整安全审计，未检查 Git 历史。"}
    (HERE / "盘点摘要.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"stats": stats, "credential_config_paths": [x["path"] for x in FINDINGS],
                      "artifact_review_counts": {x["path"]: len(x["credential_config_findings"]) for x in ARTIFACTS},
                      "historical_entries": len(historical), "historical_missing": len(missing)},
                     ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
