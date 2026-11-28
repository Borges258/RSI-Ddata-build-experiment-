"""Offline WHERE evaluation. No service or model access is implemented here."""
from collections import Counter
from contextlib import closing
import math
import re
import sqlite3


def validate_conditions(conditions, table):
    if not isinstance(conditions, list) or len(conditions) > 4:
        return ["conds must contain at most four triples"]
    errors = []
    for index, item in enumerate(conditions):
        if not isinstance(item, list) or len(item) != 3:
            errors.append(f"condition {index}: expected a triple")
            continue
        column, operator, value = item
        column_valid = type(column) is int and 0 <= column < len(table["header"])
        if not column_valid:
            errors.append(f"condition {index}: invalid column")
        if type(operator) is not int or operator not in (0, 1, 2):
            errors.append(f"condition {index}: invalid WikiSQL operator")
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            errors.append(f"condition {index}: invalid scalar value")
        elif isinstance(value, float) and not math.isfinite(value):
            errors.append(f"condition {index}: non-finite value")
        elif isinstance(value, str):
            if not value.strip():
                errors.append(f"condition {index}: empty value")
            elif column_valid and table["types"][column].lower() == "real" and not re.fullmatch(r"-?\d[\d,]*(?:\.\d+)?%?", value):
                errors.append(f"condition {index}: nonnumeric value for real column")
    return errors


def where_rows(database, table, conditions):
    """Compare selected row identities, using the existing WikiSQL WHERE convention."""
    errors = validate_conditions(conditions, table)
    if errors:
        raise ValueError("; ".join(errors))
    name = table["id"] if table["id"].startswith("table") else "table_" + table["id"].replace("-", "_")
    quoted = '"' + name.replace('"', '""') + '"'
    schema = [str(row[2]).lower() for row in database.execute(f"PRAGMA table_info({quoted})")]
    if len(schema) != len(table["header"]):
        raise ValueError(f"missing or incompatible SQLite table: {name}")
    predicates, values = [], []
    for column, operator, value in conditions:
        predicates.append(f"col{column} {('=', '>', '<')[operator]} ?")
        if schema[column] == "real":
            text = str(value).strip().replace(",", "")
            try:
                number = float(text)
            except ValueError:
                match = re.search(r"[-+]?\d*\.?\d+", text)
                if match is None:
                    raise ValueError(f"invalid numeric WHERE value: {value!r}")
                number = float(match.group())
            values.append(number)
        else:
            values.append(str(value).lower())
    suffix = " WHERE " + " AND ".join(predicates) if predicates else ""
    return sorted(row[0] for row in database.execute(f"SELECT rowid FROM {quoted}{suffix}", values))


def condition_key(conditions):
    return Counter((column, operator, value.casefold() if isinstance(value, str) else value)
                   for column, operator, value in conditions)


def model_calls(response, arm):
    if arm == "E1":
        return ([{"stage": "WHERE_PRIOR_PARSE", "model": response.get("model"), "usage": response.get("usage")}]
                if response.get("model") or response.get("usage") else [])
    if arm == "E0":
        return []
    calls = []
    for stage, details in response.get("request", {}).get("stageResults", {}).items():
        if not isinstance(details, dict):
            continue
        for call in details.get("reviewModelCalls") or ([details["modelCall"]] if "modelCall" in details else []):
            calls.append({"stage": stage, "model": call.get("model"), "usage": call.get("usage")})
    return calls


def safe_completed(response, arm, table, expected_model):
    errors = validate_conditions(response.get("conds"), table)
    calls = model_calls(response, arm)
    observed = [call.get("model") for call in calls]
    status = response.get("status", "UNKNOWN")
    if any(model is not None and model != expected_model for model in observed):
        status = "MODEL_MISMATCH"
        errors.append("observed model does not match --model")
    if status == "SUCCEEDED" and (not calls or any(not model for model in observed)):
        status = "MISSING_MODEL_EVIDENCE"
        errors.append("successful response has no complete model identity evidence")
    if arm in ("E2", "E3") and status == "SUCCEEDED":
        validation = response.get("request", {}).get("stageResults", {}).get("WHERE_CONDITION_VALIDATE", {})
        if response.get("completed") is not True or validation.get("status") != "SUCCEEDED" or validation.get("valid") is not True:
            errors.append("Where Flow did not complete its condition validation")
    return status, status == "SUCCEEDED" and not errors, errors, calls


def evaluate(records, samples, tables, database_path):
    if len(records) != len(samples):
        raise ValueError("metrics require one persisted record for every selected sample")
    evaluated = []
    with closing(sqlite3.connect(database_path.resolve().as_uri() + "?mode=ro", uri=True)) as database:
        for sample, record in zip(samples, records):
            if record["example_id"] != sample["example_id"] or record["position"] != sample["position"]:
                raise ValueError("result identity does not match selected cohort")
            table = tables[sample["table_id"]]
            gold = sample["gold_sql"]["conds"]
            prediction = record.get("prediction_conds") if record.get("safe_completed") is True else None
            gold_rows = where_rows(database, table, gold)
            error = None
            try:
                predicted_rows = where_rows(database, table, prediction) if prediction is not None else None
            except (ValueError, sqlite3.Error) as exc:
                predicted_rows, error = None, str(exc)
            same_rows = predicted_rows is not None and predicted_rows == gold_rows
            evaluated.append({"example_id": sample["example_id"], "position": sample["position"],
                              "status": record["status"], "safe_completed": record["safe_completed"],
                              "exact": prediction is not None and prediction == gold,
                              "normalized": prediction is not None and condition_key(prediction) == condition_key(gold),
                              "where_execution_match": same_rows, "both_empty": same_rows and not gold_rows,
                              "nonempty_where_execution_match": same_rows and bool(gold_rows),
                              "gold_row_count": len(gold_rows),
                              "prediction_row_count": len(predicted_rows) if predicted_rows is not None else None,
                              "execution_error": error})
    calls = [call for record in records for call in record.get("model_calls", [])]
    usages = [call.get("usage") or {} for call in calls]
    count = len(samples)
    metrics = {"arm": records[0]["arm"], "denominator": count,
               "safe_completed": sum(row["safe_completed"] for row in evaluated),
               "strict_where_match": sum(row["exact"] for row in evaluated),
               "normalized_where_match": sum(row["normalized"] for row in evaluated),
               "where_execution_match": sum(row["where_execution_match"] for row in evaluated),
               "nonempty_where_execution_match": sum(row["nonempty_where_execution_match"] for row in evaluated),
               "nonempty_gold_count": sum(bool(row["gold_row_count"]) for row in evaluated),
               "both_empty_match": sum(row["both_empty"] for row in evaluated),
               "status_counts": dict(Counter(record["status"] for record in records)),
               "new_model_calls_observed": len(calls),
               "new_prompt_tokens_observed": sum(usage.get("prompt_tokens", 0) for usage in usages),
               "new_cached_prompt_tokens_observed": sum((usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) for usage in usages),
               "new_completion_tokens_observed": sum(usage.get("completion_tokens", 0) for usage in usages),
               "official_full_sql_ex": None,
               "official_ex_note": "Only WHERE is generated. Selected-row agreement is not full-SQL official EX."}
    metrics["safe_completion_rate"] = metrics["safe_completed"] / count
    return evaluated, metrics


def comparison_report(metrics):
    output = ["# WikiSQL WHERE 基座链路消融实验", "",
              "E0 复用原始 E4；E1 先验知识；E2 原子 Skill；E3 先验知识与原子 Skill。",
              "所有新模型请求经官方 FLOW_RUN；SCR 分母包含全部选定样本及失败样本。", "",
              "| 组别 | SCR | 严格结构 | 归一化结构 | WHERE 行一致 | 非空行一致 | 双方空结果 | 新模型返回 |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for arm, metric in metrics.items():
        n = metric["denominator"]
        output.append(f"| {arm} | {metric['safe_completed']}/{n} ({metric['safe_completion_rate']:.2%}) | "
                      f"{metric['strict_where_match']}/{n} | {metric['normalized_where_match']}/{n} | "
                      f"{metric['where_execution_match']}/{n} | {metric['nonempty_where_execution_match']}/{metric['nonempty_gold_count']} | "
                      f"{metric['both_empty_match']} | {metric['new_model_calls_observed']} |")
    output += ["", "WHERE 行一致不代表完整 SQL 官方 EX；双方空结果单独列出。E0 不产生新模型调用。", ""]
    return "\n".join(output)
