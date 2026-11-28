#!/usr/bin/env python3
"""New scaffold-native WHERE experiment. Offline preflight unless --execute is explicit."""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import closing, nullcontext
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.parse

from browser_transport import BrowserTransport, FrontendContractError, FrontendRequestError

from where_evaluation import (comparison_report, evaluate, safe_completed,
                              validate_conditions, where_rows)

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT.parents[1]
BACKEND = LAB / "RSI/rsi-data-spring-boot"
PLATFORM = LAB / "RSI/rsi-data-platform"
PREFIX = "@com.horsecoder.common.whuTalent.dataTesting.core/"
FLOW_RUN = PREFIX + "FLOW_RUN"
WHERE_FLOW = PREFIX + "WIKISQL_WHERE_GENERATION"
PRIOR_FLOW = PREFIX + "WHERE_PRIOR_PARSE"
DEFAULT_BASELINE = LAB / "dataset/WikiSQL/results/formal_test/test/E4/evaluated.jsonl"
ORIGINAL_TEST = LAB / "dataset/WikiSQL/data/test.jsonl"


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"invalid JSONL at {path}:{number}") from error


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True, help="New result directory; same ID resumes unchanged inputs")
    parser.add_argument("--execute", action="store_true", help="Explicitly allow official backend requests and result/report writes")
    parser.add_argument("--arms", nargs="+", choices=("E0", "E1", "E2", "E3"), default=["E0", "E1", "E2", "E3"])
    parser.add_argument("--split", choices=("train", "dev", "test"), default="test")
    parser.add_argument("--limit", type=int, help="Use only the first N samples; recorded as a partial run")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--retries", type=int, default=0, help="Explicit request retry count; default is no retry")
    parser.add_argument("--retry-inflight", action="store_true", help="Allow retry of a request interrupted before its result was saved")
    parser.add_argument("--model", default="gpt-5.6-sol", help="Expected model identity; the backend owns .env credentials")
    parser.add_argument("--platform-url", default="http://127.0.0.1:3000", help="Real platform page origin; all live requests execute in its browser")
    parser.add_argument("--playwright-module", type=Path, default=Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright")
    parser.add_argument("--browser-channel", default="msedge", choices=("msedge", "chrome", "chromium"))
    parser.add_argument("--browser-executable", type=Path, help="Optional installed Chromium/Edge executable")
    parser.add_argument("--node", default=shutil.which("node") or "node")
    parser.add_argument("--dataset-root", type=Path, default=ROOT, help="Optional other dataset root with a data directory")
    parser.add_argument("--output-root", type=Path, help="Defaults to dataset root; contains result and reports")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE, help="Read-only E4 results for E0 only")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", args.run_id):
        parser.error("run-id must be a short path-safe name")
    if not 1 <= args.concurrency <= 4 or args.timeout <= 0 or args.retries < 0 or (args.limit is not None and args.limit < 1):
        parser.error("invalid concurrency, timeout, retries or limit")
    url = urllib.parse.urlsplit(args.platform_url)
    if url.scheme not in ("http", "https") or not url.netloc or url.username or url.password or url.query or url.fragment or url.path not in ("", "/"):
        parser.error("platform-url must be the frontend origin, without an API path")
    args.platform_url = urllib.parse.urlunsplit((url.scheme, url.netloc, "", "", ""))
    args.flow_url = args.platform_url + "/dataTesting-core/api/engine/flow"
    if "E0" in args.arms and args.split != "test":
        parser.error("E0's frozen baseline is for test only; explicitly select --arms E1 E2 E3 for other splits")
    args.arms = list(dict.fromkeys(args.arms))
    args.dataset_root = args.dataset_root.resolve()
    args.output_root = (args.output_root or args.dataset_root).resolve()
    backup = LAB / "dataset/WikiSQL_Where_bak"
    if args.output_root == backup or backup in args.output_root.parents:
        parser.error("the historical backup is read-only")
    args.baseline = args.baseline.resolve()
    args.playwright_module = args.playwright_module.resolve()
    if args.browser_executable:
        args.browser_executable = args.browser_executable.resolve()
    args.health_url = args.flow_url[:-len("/api/engine/flow")] + "/api/where-prior/health"
    return args


def load_dataset(args):
    data = args.dataset_root / "data"
    source_rows = list(read_jsonl(data / f"{args.split}.jsonl"))
    if not source_rows:
        raise ValueError(f"{args.split} is empty; select the populated test split")
    table_rows = list(read_jsonl(data / f"{args.split}.tables.jsonl"))
    tables = {table["id"]: table for table in table_rows}
    if len(tables) != len(table_rows):
        raise ValueError("duplicate table IDs")
    count = len(source_rows)
    selected = source_rows[:args.limit] if args.limit else source_rows
    samples = []
    with closing(sqlite3.connect((data / f"{args.split}.db").resolve().as_uri() + "?mode=ro", uri=True)) as database:
        for position, row in enumerate(selected):
            table = tables[row["table_id"]]
            if not isinstance(row.get("question"), str) or not row["question"].strip():
                raise ValueError(f"empty question at row {position}")
            if len(table["header"]) != len(table["types"]) or any(len(values) != len(table["header"]) for values in table["rows"]):
                raise ValueError(f"inconsistent table schema at row {position}")
            gold = row["sql"]
            errors = validate_conditions(gold["conds"], table)
            if errors:
                raise ValueError(f"invalid Gold at row {position}: {errors}")
            selected_rows = where_rows(database, table, gold["conds"])
            samples.append({"position": position, "example_id": f"{args.split}:{position}:{row['table_id']}",
                            "table_id": row["table_id"], "question": row["question"], "gold_sql": gold,
                            "sample_sha256": json_hash(row), "gold_row_count": len(selected_rows)})
    return samples, tables, count


def load_baseline(samples, path):
    # Identity mapping uses only question/table plus source SQL for duplicate disambiguation.
    # It does not assume the old cohort's excluded-slot numbering or read backup metadata.
    original = list(read_jsonl(ORIGINAL_TEST))
    lookup = defaultdict(list)
    for index, row in enumerate(original):
        lookup[(row["table_id"], row["question"])].append(index)
    assigned, wanted = set(), {}
    for sample in samples:
        candidates = [index for index in lookup[(sample["table_id"], sample["question"])] if index not in assigned]
        if len(candidates) > 1:
            exact = [index for index in candidates if original[index]["sql"]["agg"] == sample["gold_sql"]["agg"]]
            if len(exact) == 1:
                candidates = exact
        if len(candidates) > 1 and all(original[index] == original[candidates[0]] for index in candidates):
            candidates = candidates[:1]
        if len(candidates) != 1:
            raise ValueError(f"ambiguous or missing original E4 identity: {sample['example_id']}")
        index = candidates[0]
        assigned.add(index)
        wanted[index] = sample
    selected = {}
    for row in read_jsonl(path):
        index = row.get("index")
        if index not in wanted:
            continue
        sample = wanted[index]
        if index in selected or row.get("table_id") != sample["table_id"] or row.get("question") != sample["question"] or row.get("example_id") != f"test:{index}:{sample['table_id']}":
            raise ValueError("baseline identity/provenance mismatch")
        selected[index] = row
    if len(selected) != len(samples):
        raise ValueError("baseline does not cover the complete selected cohort")
    return {sample["example_id"]: selected[index] for index, sample in wanted.items()}


def frozen_sources():
    manifest_path = BACKEND / "algorithm-freeze/where-v1.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sources = {manifest_path}
    for entry in manifest["files"]:
        path = (BACKEND / entry["path"]).resolve()
        if digest(path) != entry["integratedSha256"]:
            raise ValueError(f"frozen algorithm integrity check failed: {path}")
        sources.add(path)
    for folder in ("core-flow/src/main/java", "core-flow/src/main/resources/flow",
                   "core-core/src/main/java", "core-integration/src/main/java", "core-web/src/main/java"):
        sources.update(path for path in (BACKEND / folder).rglob("*") if path.is_file() and path.suffix in (".java", ".json"))
    return sources


def prepare_knowledge(tables, node):
    process = subprocess.run([node, str(Path(__file__).with_name("prepare_knowledge.cjs"))],
                             input=json.dumps(list(tables.values()), ensure_ascii=False),
                             encoding="utf-8", capture_output=True, check=True, timeout=120)
    result = json.loads(process.stdout)
    if set(result) != set(tables):
        raise ValueError("knowledge preparation did not cover all tables")
    for table_id, graph in result.items():
        view = json.loads(graph["structure"])
        if not isinstance(view.get("elements"), list) or not isinstance(view.get("links"), list) or graph["knowledge"].get("activeTableId") != table_id:
            raise ValueError("prepared knowledge has an incompatible canvas/table contract")
    return result


def expected_request(arm, sample, table, graph):
    """Offline oracle only; execution must use browser-generated requests, never this body."""
    if arm not in ("E1", "E2", "E3"):
        raise ValueError("E0 replays saved predictions and has no HTTP request")
    request = {"question": sample["question"], "table": {**table, "headers": table["header"]}}
    if arm == "E1":
        request["knowledge"] = graph["knowledge"]
        selected_flow = PRIOR_FLOW
    elif arm == "E2":
        request["knowledgeContext"] = {"version": "wikisql-where-prior-v1", "activeTableId": table["id"],
                                       "atoms": [], "patterns": [], "relations": []}
        selected_flow = WHERE_FLOW
    else:
        request.update(structure=graph["structure"], knowledge=graph["knowledge"])
        selected_flow = WHERE_FLOW
    view = json.loads(graph["structure"]) if arm != "E2" else {"id": "wikisql-experiment-E2", "elements": [], "links": []}
    view["execution"] = {"flowId": selected_flow, "params": {"request": json.dumps(request, ensure_ascii=False)}}
    return {"flowId": FLOW_RUN, "params": {"structure": json.dumps(view, ensure_ascii=False)}}


def decode_response(body):
    if not isinstance(body, dict) or body.get("status") != 200 or body.get("result") is not True:
        raise ValueError("official Status envelope did not indicate success")
    value = body.get("data", {}).get("value", {})
    if not isinstance(value, dict) or not isinstance(value.get("result"), str):
        raise ValueError("official Flow response must contain data.value.result as JSON text")
    result = json.loads(value["result"])
    if not isinstance(result, dict):
        raise ValueError("Flow result must be an object")
    return result


def verify_frontend_request(arm, sample, table, graph, returned, args):
    """Check the actual browser XHR, including the frontend-created knowledge."""
    evidence = returned.get("evidence", {})
    if (evidence.get("transport") != "platform-browser-flowRun-v1" or evidence.get("endpoint") != args.flow_url
            or evidence.get("method") != "POST" or evidence.get("resourceType") != "xhr"
            or evidence.get("requestCount") != 1 or evidence.get("httpStatus") != 200
            or evidence.get("bundleSha256") != args.frontend.metadata["bundleSha256"]):
        raise FrontendContractError("Missing or mismatched browser frontend evidence")
    if urllib.parse.urlsplit(evidence.get("pageUrl", "")).netloc != urllib.parse.urlsplit(args.platform_url).netloc:
        raise FrontendContractError("Browser page origin mismatch")
    body = returned["request"]
    if set(body) != {"flowId", "params"} or body["flowId"] != FLOW_RUN or set(body["params"]) != {"structure"}:
        raise FrontendContractError("Frontend FLOW_RUN envelope mismatch")
    actual = json.loads(body["params"]["structure"])
    expected = json.loads(expected_request(arm, sample, table, graph)["params"]["structure"])
    actual_request = json.loads(actual["execution"]["params"]["request"])
    expected_task = json.loads(expected["execution"]["params"]["request"])
    if arm == "E3":
        if json.loads(actual_request["structure"]) != json.loads(expected_task["structure"]):
            raise FrontendContractError("Frontend knowledge graph differs from the frozen fixture")
        actual_request.pop("structure")
        expected_task.pop("structure")
    if actual_request != expected_task:
        raise FrontendContractError("Frontend task/knowledge differs from the frozen experimental contract")
    actual["execution"]["params"]["request"] = actual_request
    expected["execution"]["params"]["request"] = expected_task
    if actual != expected:
        raise FrontendContractError("Frontend canvas/execution differs from the experimental contract")
    return body


def run_sample(arm, sample, table, graph, baseline, args):
    record = {"arm": arm, "position": sample["position"], "example_id": sample["example_id"],
              "table_id": sample["table_id"], "question": sample["question"], "gold_sql": sample["gold_sql"],
              "sample_sha256": sample["sample_sha256"], "status": "TRANSPORT_ERROR", "safe_completed": False,
              "prediction_conds": None, "validation_errors": [], "model_calls": [], "attempts": 0}
    started = time.monotonic()
    if arm == "E0":
        prediction = baseline.get("prediction_sql")
        conditions = prediction.get("conds") if isinstance(prediction, dict) else None
        record["validation_errors"] = validate_conditions(conditions, table)
        valid = (isinstance(prediction, dict) and baseline.get("api_success") is True and baseline.get("json_valid") is True and baseline.get("structural_valid") is True and not baseline.get("validation_errors"))
        record.update(status="SUCCEEDED" if valid else "BASELINE_FAILED", prediction_conds=conditions,
                      source="frozen_E4", baseline_example_id=baseline["example_id"], baseline_model=baseline.get("request", {}).get("model"))
        if record["baseline_model"] != args.model:
            record["status"] = "MODEL_MISMATCH"
        record["safe_completed"] = record["status"] == "SUCCEEDED" and not record["validation_errors"]
    else:
        if not args.execute or not getattr(args, "frontend", None):
            raise FrontendContractError("Live experiments require the browser frontend transport")
        record.update(endpoint=args.flow_url, entry_flow=FLOW_RUN, selected_flow=PRIOR_FLOW if arm == "E1" else WHERE_FLOW)
        for attempt in range(args.retries + 1):
            record["attempts"] = attempt + 1
            try:
                returned = args.frontend.run(arm, sample, table)
                body = verify_frontend_request(arm, sample, table, graph, returned, args)
                record.update(request_sha256=json_hash(body), frontend_evidence=returned["evidence"])
                response = decode_response(returned["response"])
                status, safe, errors, calls = safe_completed(response, arm, table, args.model)
                record.update(status=status, safe_completed=safe, prediction_conds=response.get("conds"),
                              response=response, validation_errors=errors, model_calls=calls)
                break
            except FrontendRequestError as error:
                record["error"] = f"HTTP {error.http_status}" if error.http_status else "FRONTEND_REQUEST_FAILED"
                record["frontend_evidence"] = error.evidence
                if error.http_status not in (None, 408, 429, 500, 502, 503, 504):
                    break
            except (TimeoutError, OSError, ValueError) as error:
                # Credentials never enter this client; URLs and backend diagnostics stay server-side.
                record["error"] = type(error).__name__
            if attempt < args.retries:
                time.sleep(min(2 ** attempt, 8))
    record["elapsed_ms"] = round((time.monotonic() - started) * 1000)
    return record


def make_plan(args, samples, total_count, graphs, source_paths):
    paths = set(source_paths)
    paths.update((args.dataset_root / "data").glob("*"))
    paths.update(Path(__file__).parent.glob("*.py"))
    paths.update(Path(__file__).parent.glob("*.cjs"))
    paths.update(Path(__file__).parent.glob("*.ts"))
    for folder in ("src", "app"):
        paths.update(path for path in (PLATFORM / folder).rglob("*") if path.is_file())
    paths.update(PLATFORM / name for name in ("package.json", "pnpm-lock.yaml", "next.config.ts"))
    paths.add(BACKEND / "scripts/run-where-experiment.py")
    if "E0" in args.arms:
        paths.update((args.baseline, ORIGINAL_TEST))
    jar = BACKEND / "core-starter/target/core-starter-1.0.0-executable.jar"
    if jar.exists():
        paths.add(jar)
    elif args.execute:
        raise ValueError("build the official AppStarter JAR before executing experiments")
    return {"version": "scaffold-where-experiment-v3-browser", "run_id": args.run_id, "split": args.split,
            "dataset_root": str(args.dataset_root), "total_dataset_samples": total_count, "sample_count": len(samples),
            "partial_run": len(samples) != total_count, "arms": args.arms, "model": args.model,
            "platform_url": args.platform_url, "flow_url": args.flow_url, "health_url": args.health_url, "entry_flow": FLOW_RUN,
            "transport": "platform-browser-flowRun-v1", "playwright_module": str(args.playwright_module),
            "browser_channel": args.browser_channel, "browser_executable": str(args.browser_executable) if args.browser_executable else None,
            "frontend_runtime": getattr(getattr(args, "frontend", None), "metadata", None),
            "arm_flows": {"E0": "frozen_E4", "E1": PRIOR_FLOW, "E2": WHERE_FLOW, "E3": WHERE_FLOW},
            "concurrency": args.concurrency, "timeout_seconds": args.timeout, "retries": args.retries, "node": args.node,
            "sources_sha256": {str(path.resolve()): digest(path) for path in sorted(paths) if path.is_file()},
            "knowledge_cache_sha256": json_hash(graphs),
            "cohort": [{key: sample[key] for key in ("position", "example_id", "sample_sha256")} for sample in samples],
            "metrics": "SCR / all selected samples; WHERE structure and selected-row agreement; no full SQL EX"}


def run_arm(arm, samples, tables, graphs, baseline, args, run_dir):
    arm_dir = run_dir / arm
    arm_dir.mkdir(exist_ok=True)
    pending = []
    for sample in samples:
        output = arm_dir / f"{sample['position']:04d}.json"
        claim = output.with_suffix(".inflight.json")
        if output.exists():
            record = json.loads(output.read_text(encoding="utf-8"))
            if record.get("arm") != arm or record.get("example_id") != sample["example_id"] or record.get("sample_sha256") != sample["sample_sha256"]:
                raise ValueError("resume result identity mismatch")
        elif claim.exists() and not args.retry_inflight:
            raise ValueError("interrupted request found; inspect it before explicitly using --retry-inflight")
        else:
            pending.append(sample)
    def task(sample):
        output = arm_dir / f"{sample['position']:04d}.json"
        claim = output.with_suffix(".inflight.json")
        write_json(claim, {"example_id": sample["example_id"], "arm": arm, "started_at": datetime.now(timezone.utc).isoformat()})
        record = run_sample(arm, sample, tables[sample["table_id"]], graphs.get(sample["table_id"]), baseline.get(sample["example_id"]), args)
        write_json(output, record)
        claim.unlink()
        return record
    limit = 1 if arm == "E0" else args.concurrency
    iterator = iter(pending)
    with ThreadPoolExecutor(max_workers=limit) as pool:
        running = set()
        for _ in range(limit):
            sample = next(iterator, None)
            if sample is not None:
                running.add(pool.submit(task, sample))
        transport_failures = 0
        while running:
            completed, running = wait(running, return_when=FIRST_COMPLETED)
            batch = [future.result() for future in completed]
            # Stop before scheduling another batch if any completed request shows an interface/model failure.
            for record in batch:
                print(f"{arm} {record['position']:04d} {record['status']} safe={record['safe_completed']}", flush=True)
                if record["status"] == "MODEL_MISMATCH" or record.get("error") in ("HTTP 401", "HTTP 403", "HTTP 404", "HTTP 422"):
                    raise ValueError("model or official endpoint contract mismatch; experiment stopped")
                transport_failures = transport_failures + 1 if record["status"] == "TRANSPORT_ERROR" else 0
                if transport_failures >= 5:
                    raise ValueError("five consecutive transport failures; experiment stopped")
            for _ in batch:
                sample = next(iterator, None)
                if sample is not None:
                    running.add(pool.submit(task, sample))
    return [json.loads((arm_dir / f"{sample['position']:04d}.json").read_text(encoding="utf-8")) for sample in samples]


def main(argv=None):
    args = parse_args(argv)
    samples, tables, total_count = load_dataset(args)
    used_tables = {sample["table_id"]: tables[sample["table_id"]] for sample in samples}
    baseline = load_baseline(samples, args.baseline) if "E0" in args.arms else {}
    sources = frozen_sources()
    graphs = prepare_knowledge(used_tables, args.node) if any(arm != "E0" for arm in args.arms) else {}
    plan = make_plan(args, samples, total_count, graphs, sources)
    if not args.execute:
        print(json.dumps({"preflight": "OK", "mode": "offline", "sample_count": len(samples), "partial_run": plan["partial_run"],
                          "arms": args.arms, "entry_flow": FLOW_RUN, "flow_url": args.flow_url,
                          "transport": plan["transport"], "browser_started": False,
                          "canvas_tables_prepared": len(graphs), "baseline_rows_matched": len(baseline),
                          "gold_nonempty_where_count": sum(bool(sample["gold_row_count"]) for sample in samples),
                          "frozen_sources_checked": len(sources), "network_requests": 0, "model_calls": 0,
                          "result_files_written": 0, "report_files_written": 0,
                          "output_root": str(args.output_root), "next": "Review experiment/README.md; add --execute only when starting the experiment yourself."}, ensure_ascii=False, indent=2))
        return
    live = any(arm != "E0" for arm in args.arms)
    with BrowserTransport(args) if live else nullcontext(None) as frontend:
        args.frontend = frontend
        plan = make_plan(args, samples, total_count, graphs, sources)
        execute_plan(args, samples, tables, graphs, baseline, plan)


def execute_plan(args, samples, tables, graphs, baseline, plan):
    run_dir = args.output_root / "result" / args.run_id
    manifest_path = run_dir / "manifest.json"
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        if existing.get("plan") != plan:
            raise ValueError("resume rejected: dataset, algorithm, engineering source, model or run configuration changed")
    elif run_dir.exists() and any(run_dir.iterdir()):
        raise ValueError("run directory is not empty and has no manifest")
    if any(arm != "E0" for arm in args.arms):
        health = args.frontend.health()
        if health.get("status") != "READY" or health.get("llmEnabled") is not True or health.get("llmConfigured") is not True:
            raise ValueError("official backend must be READY with the .env model explicitly enabled")
    else:
        health = None
    run_dir.mkdir(parents=True, exist_ok=True)
    if not manifest_path.exists():
        write_json(manifest_path, {"plan": plan, "created_at": datetime.now(timezone.utc).isoformat(), "backend_health": health})
    cache_file = run_dir / "knowledge_cache.json"
    if cache_file.exists() and json_hash(json.loads(cache_file.read_text(encoding="utf-8"))) != plan["knowledge_cache_sha256"]:
        raise ValueError("persisted knowledge cache differs from the frozen fixture")
    if not cache_file.exists():
        write_json(cache_file, graphs)
    metrics_by_arm = {}
    for arm in args.arms:
        records = run_arm(arm, samples, tables, graphs, baseline, args, run_dir)
        evaluated, metrics = evaluate(records, samples, tables, args.dataset_root / "data" / f"{args.split}.db")
        write_json(run_dir / arm / "metrics.json", metrics)
        (run_dir / arm / "evaluated.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in evaluated), encoding="utf-8")
        metrics_by_arm[arm] = metrics
        report_dir = args.output_root / "reports" / args.run_id
        report_dir.mkdir(parents=True, exist_ok=True)
        write_json(report_dir / f"{arm}.json", metrics)
        (report_dir / "comparison.md").write_text(comparison_report(metrics_by_arm), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
