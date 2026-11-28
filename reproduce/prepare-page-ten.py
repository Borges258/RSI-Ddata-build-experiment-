"""Pin ten different WHERE types with historical E3 success and correct gold. Offline only."""
import hashlib
import json
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[1]
DATA = LAB / 'dataset/WikiSQL_Where/data'
OUTPUT = LAB / 'RSI/rsi-data-platform/src/xpages/Login/experiment/preset-ten.json'
sys.dont_write_bytecode = True
sys.path.insert(0, str(DATA.parent / 'experiment'))
from where_evaluation import validate_conditions
HISTORY = LAB / 'dataset/WikiSQL_Where_bak/result/formal_where_20261127/E3'
TYPES = [
    ('单文本等值', (1, (0,), ('text',))),
    ('单数值等值', (1, (0,), ('real',))),
    ('单条件大于', (1, (1,), ('real',))),
    ('单条件小于', (1, (2,), ('text',))),
    ('双文本等值', (2, (0, 0), ('text', 'text'))),
    ('双数值等值', (2, (0, 0), ('real', 'real'))),
    ('文本与数值等值', (2, (0, 0), ('real', 'text'))),
    ('大于与小于组合', (2, (1, 2), ('real', 'real'))),
    ('三条件等值组合', (3, (0, 0, 0), ('real', 'real', 'text'))),
    ('三条件等值与大小比较', (3, (0, 1, 2), ('real', 'real', 'real'))),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    examples = [json.loads(line) for line in (DATA / 'test.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    all_tables = {item['id']: item for line in (DATA / 'test.tables.jsonl').read_text(encoding='utf-8').splitlines()
                  if line.strip() and (item := json.loads(line))}
    key = lambda row: (row['table_id'], row['question'], json.dumps(row.get('sql', row.get('gold_sql')), sort_keys=True))
    current = {}
    for position, row in enumerate(examples):
        current.setdefault(key(row), []).append(position)
    eligible = {}
    evaluations = [json.loads(line) for line in (HISTORY / 'evaluated.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    for evaluation in evaluations:
        if not all(evaluation.get(field) is True for field in ('safe_completed', 'exact', 'normalized', 'where_execution_match')):
            continue
        record_path = HISTORY / f"{evaluation['position']:03d}.json"
        record = json.loads(record_path.read_text(encoding='utf-8'))
        positions = current.get(key(record), [])
        if len(positions) != 1:
            continue
        position = positions[0]
        row = examples[position]
        assert record['example_id'] == evaluation['example_id']
        assert record['status'] == 'SUCCEEDED' and record['response']['completed'] is True
        assert record['prediction_conds'] == row['sql']['conds']
        conds = row['sql']['conds']
        shape = (len(conds), tuple(sorted(cond[1] for cond in conds)),
                 tuple(sorted(all_tables[row['table_id']]['types'][cond[0]] for cond in conds)))
        eligible.setdefault(shape, []).append((position, record_path, evaluation))
    samples = []
    for label, shape in TYPES:
        assert shape in eligible, f'No historical correct example for {label}'
        position, record_path, evaluation = min(eligible[shape], key=lambda item: item[0])
        row = examples[position]
        assert not validate_conditions(row['sql']['conds'], all_tables[row['table_id']])
        samples.append({'position': position, 'exampleId': f"test:{position}:{row['table_id']}",
                        'question': row['question'], 'tableId': row['table_id'], 'goldSql': row['sql'], 'questionType': label,
                        'history': {'recordPath': record_path.relative_to(LAB).as_posix(), 'recordSha256': sha(record_path),
                                    'exampleId': evaluation['example_id'],
                                    **{field: evaluation[field] for field in ('safe_completed', 'exact', 'normalized', 'where_execution_match')}}})
    assert len({sample['exampleId'] for sample in samples}) == 10
    tables = {sample['tableId']: all_tables[sample['tableId']] for sample in samples}
    return {'id': 'wikisql-where-historical-success-ten-types-v1', 'arm': 'E3', 'expectedModel': 'gpt-5.6-sol',
            'selection': 'Ten distinct WHERE shapes; historical E3 safe completion, strict gold match and selected-row match; unchanged current gold',
            'sourceSha256': {f'dataset/WikiSQL_Where/data/{name}': sha(DATA / name)
                             for name in ('test.jsonl', 'test.tables.jsonl')},
            'historyEvaluation': {'path': (HISTORY / 'evaluated.jsonl').relative_to(LAB).as_posix(),
                                  'sha256': sha(HISTORY / 'evaluated.jsonl')},
            'samples': samples, 'tables': tables}


if __name__ == '__main__':
    content = json.dumps(build(), ensure_ascii=False, indent=2) + '\n'
    if '--check' in sys.argv:
        assert OUTPUT.read_text(encoding='utf-8') == content, 'Preset differs from the selected original data'
        print('PASS: 10 distinct types; unchanged gold; historical E3 strict match and execution match; no service or model calls')
    else:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(content, encoding='utf-8')
        print(f'Prepared {OUTPUT}')
