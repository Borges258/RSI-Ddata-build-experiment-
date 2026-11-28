"""Offline contract checks using synthetic records; never contacts a service or LLM."""
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import run_ablation as runner
from where_evaluation import evaluate, model_calls, safe_completed, validate_conditions


class ScaffoldExperimentContracts(unittest.TestCase):
    def setUp(self):
        self.table = {"id": "fixture", "header": ["Name", "Score"], "types": ["text", "real"], "rows": [["Alice", 2]]}
        self.sample = {"position": 0, "example_id": "test:0:fixture", "table_id": "fixture", "question": "Who scored 2?",
                       "gold_sql": {"sel": 0, "agg": 0, "conds": [[1, 0, 2]]}, "sample_sha256": "synthetic-only"}
        self.graph = {"structure": '{"id":"fixture","elements":[],"links":[]}',
                      "knowledge": {"version": "wikisql-where-prior-v1", "activeTableId": "fixture", "atoms": [], "patterns": [], "relations": []}}

    def test_all_live_arms_use_the_official_envelope(self):
        for arm in ("E1", "E2", "E3"):
            body = runner.expected_request(arm, self.sample, self.table, self.graph)
            self.assertEqual(body["flowId"], runner.FLOW_RUN)
            task = json.loads(body["params"]["structure"])["execution"]
            self.assertEqual(task["flowId"], runner.PRIOR_FLOW if arm == "E1" else runner.WHERE_FLOW)
            request = json.loads(task["params"]["request"])
            self.assertEqual(request["question"], self.sample["question"])
            self.assertEqual(request["table"]["headers"], self.table["header"])
            self.assertNotIn("gold_sql", request)
            self.assertNotIn("sql", request)
            if arm == "E2":
                self.assertEqual(request["knowledgeContext"]["atoms"], [])
                self.assertNotIn("knowledge", request)
                self.assertNotIn("structure", request)
            else:
                self.assertEqual(request["knowledge"], self.graph["knowledge"])
            if arm == "E3":
                self.assertEqual(request["structure"], self.graph["structure"])
        self.assertNotIn("headers", self.table, "caller-owned dataset must not be mutated")
        with self.assertRaises(ValueError):
            runner.expected_request("E0", self.sample, self.table, self.graph)

    def test_network_is_blocked_without_execute(self):
        args = runner.parse_args(["--run-id", "offline"])
        self.assertFalse(args.execute)
        self.assertEqual(args.retries, 0)
        with mock.patch("browser_transport.subprocess.Popen") as process:
            with self.assertRaisesRegex(RuntimeError, "--execute"):
                runner.BrowserTransport(args)
            process.assert_not_called()

    def test_frontend_origin_is_required_and_backend_override_is_removed(self):
        args = runner.parse_args(["--run-id", "frontend"])
        self.assertEqual(args.flow_url, "http://127.0.0.1:3000/dataTesting-core/api/engine/flow")
        for options in (["--flow-url", "http://127.0.0.1:30845/api/engine/flow"],
                        ["--platform-url", "http://127.0.0.1:3000/api/engine/flow"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                runner.parse_args(["--run-id", "bad", *options])

    def test_live_sample_cannot_fall_back_to_direct_backend(self):
        args = runner.parse_args(["--run-id", "offline"])
        with self.assertRaisesRegex(RuntimeError, "browser frontend"):
            runner.run_sample("E3", self.sample, self.table, self.graph, None, args)

    def test_actual_browser_payload_is_checked_and_knowledge_drift_rejected(self):
        args = runner.parse_args(["--run-id", "check"])
        args.frontend = SimpleNamespace(metadata={"bundleSha256": "test"})
        body = runner.expected_request("E3", self.sample, self.table, self.graph)
        returned = {"request": body, "evidence": {"transport": "platform-browser-flowRun-v1", "endpoint": args.flow_url,
                    "method": "POST", "resourceType": "xhr", "requestCount": 1, "httpStatus": 200,
                    "bundleSha256": "test", "pageUrl": args.platform_url + "/"}}
        self.assertEqual(runner.verify_frontend_request("E3", self.sample, self.table, self.graph, returned, args), body)
        view = json.loads(body["params"]["structure"])
        task = json.loads(view["execution"]["params"]["request"])
        task["knowledge"]["atoms"] = [{"id": "changed"}]
        view["execution"]["params"]["request"] = json.dumps(task)
        body["params"]["structure"] = json.dumps(view)
        with self.assertRaisesRegex(RuntimeError, "knowledge differs"):
            runner.verify_frontend_request("E3", self.sample, self.table, self.graph, returned, args)

    def test_only_official_response_envelopes_are_accepted(self):
        response = {"status": "SUCCEEDED", "conds": []}
        envelope = {"result": True, "status": 200, "data": {"value": {"result": json.dumps(response)}}}
        self.assertEqual(runner.decode_response(envelope), response)
        with self.assertRaises(ValueError):
            runner.decode_response(response)
        with self.assertRaises(ValueError):
            runner.decode_response({"result": False, "status": 500})

    def test_completion_requires_model_identity_and_skill_validation(self):
        response = {"status": "SUCCEEDED", "conds": [[1, 0, 2]], "completed": True,
                    "request": {"stageResults": {
                        "WHERE_COLUMN_MATCH": {"modelCall": {"model": "expected", "usage": {"total_tokens": 1}}},
                        "WHERE_CONDITION_VALIDATE": {"status": "SUCCEEDED", "valid": True}}}}
        self.assertTrue(safe_completed(response, "E3", self.table, "expected")[1])
        self.assertEqual(safe_completed(response, "E3", self.table, "wrong")[0], "MODEL_MISMATCH")
        response["completed"] = False
        self.assertFalse(safe_completed(response, "E3", self.table, "expected")[1])
        self.assertEqual(safe_completed({"status": "SUCCEEDED", "conds": []}, "E1", self.table, "expected")[0], "MISSING_MODEL_EVIDENCE")
        self.assertEqual(model_calls({"status": "FAILED"}, "E1"), [])

    def test_invalid_conditions_are_rejected(self):
        for conditions in (None, [[True, 0, "Alice"]], [[1, 3, 2]], [[1, 0, float("nan")]], [[1, 0, "nonnumeric"]]):
            self.assertTrue(validate_conditions(conditions, self.table))

    def test_failed_baseline_cannot_be_counted_as_safe(self):
        baseline = {"example_id": "test:5:fixture", "prediction_sql": {"conds": [[1, 0, 2]]},
                    "api_success": True, "json_valid": True, "structural_valid": False,
                    "validation_errors": [], "request": {"model": "expected"}}
        args = SimpleNamespace(model="expected")
        record = runner.run_sample("E0", self.sample, self.table, None, baseline, args)
        self.assertFalse(record["safe_completed"])
        self.assertEqual(record["model_calls"], [])
        self.assertEqual(record["attempts"], 0)
        baseline.update(structural_valid=True, prediction_sql=None)
        self.assertEqual(runner.run_sample("E0", self.sample, self.table, None, baseline, args)["status"], "BASELINE_FAILED")

    def test_metrics_include_failed_samples_and_do_not_claim_full_sql_ex(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "synthetic.db"
            database = sqlite3.connect(database_path)
            database.execute('CREATE TABLE table_fixture (col0 text, col1 real)')
            database.execute('INSERT INTO table_fixture VALUES (?, ?)', ("alice", 2))
            database.commit()
            database.close()
            second = {**self.sample, "position": 1, "example_id": "test:1:fixture"}
            records = [{"arm": "E3", "position": 0, "example_id": self.sample["example_id"], "status": "SUCCEEDED",
                        "safe_completed": True, "prediction_conds": [[1, 0, 2]], "model_calls": []},
                       {"arm": "E3", "position": 1, "example_id": second["example_id"], "status": "FLOW_ERROR",
                        "safe_completed": False, "prediction_conds": [], "model_calls": []}]
            _, metrics = evaluate(records, [self.sample, second], {"fixture": self.table}, database_path)
            self.assertEqual(metrics["denominator"], 2)
            self.assertEqual(metrics["safe_completion_rate"], 0.5)
            self.assertEqual(metrics["where_execution_match"], 1)
            self.assertEqual(metrics["both_empty_match"], 0)
            self.assertIsNone(metrics["official_full_sql_ex"])

    def test_backup_cannot_be_an_output_root(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            runner.parse_args(["--run-id", "bad", "--output-root", str(runner.LAB / "dataset/WikiSQL_Where_bak")])

    def test_interrupted_requests_require_an_explicit_resume_choice(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "E3").mkdir()
            runner.write_json(root / "E3/0000.inflight.json", {"example_id": self.sample["example_id"]})
            with self.assertRaisesRegex(ValueError, "--retry-inflight"):
                runner.run_arm("E3", [self.sample], {"fixture": self.table}, {}, {}, SimpleNamespace(retry_inflight=False), root)


if __name__ == "__main__":
    unittest.main()
