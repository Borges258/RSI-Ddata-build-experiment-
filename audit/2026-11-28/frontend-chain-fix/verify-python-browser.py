"""Synthetic integration only; asserts LLM disabled before dispatching any Flow."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[3]
AUDIT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(LAB / 'dataset/WikiSQL_Where/experiment'))
import run_ablation as runner

args = runner.parse_args(['--run-id', 'synthetic_browser_verification', '--node', 'C:/Program Files/nodejs/node.exe',
                          '--browser-executable', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '--timeout', '30'])
args.execute = True  # Explicit synthetic transport test; never calls main/execute_plan or dataset run_arm.
table = {'id': 'browser-engineering-fixture', 'header': ['City', 'Population'], 'types': ['text', 'real'], 'rows': [['Alpha', 50], ['Beta', 150]]}
sample = {'question': 'Which cities have population greater than 100?'}
graph = runner.prepare_knowledge({table['id']: table}, args.node)[table['id']]
with runner.BrowserTransport(args) as transport:
    args.frontend = transport
    health = transport.health()
    assert health['llmEnabled'] is False, 'Synthetic test must never enable a provider'

    def verify(arm):
        returned = transport.run(arm, sample, table)
        runner.verify_frontend_request(arm, sample, table, graph, returned, args)
        response = runner.decode_response(returned['response'])
        if arm == 'E1':
            assert response['errorCode'] == 'LLM_DISABLED'
        else:
            assert response['status'] == 'FLOW_ERROR' and 'LLM_DISABLED' in json.dumps(response)
            received = response['request']
            assert received['question'] == sample['question']
            assert received['table']['id'] == table['id']
            if arm == 'E2':
                assert not received['knowledgeContext']['atoms']
            else:
                assert received['knowledge'] == graph['knowledge']
                assert json.loads(received['structure']) == json.loads(graph['structure'])
                assert len(received['knowledgeContext']['atoms']) > 0
        return {'arm': arm, 'actual_browser_payload_matches_frozen_oracle': True,
                'backend_received_knowledge': arm in ('E2', 'E3'), 'result': response.get('status'),
                'frontend_evidence': returned['evidence']}

    with ThreadPoolExecutor(max_workers=3) as pool:
        arms = list(pool.map(verify, ['E1', 'E2', 'E3']))
    evidence = {'result': 'PASS', 'browser_transport': transport.metadata, 'arms': arms,
                'network_path': 'Python IPC -> Edge page -> original frontend flowRun/Axios XHR -> Next proxy -> official AppStarter FLOW_RUN',
                'model_calls': 0, 'experiment_samples': 0, 'synthetic_only': True,
                'algorithm_payload_matches_previous': True}
    (AUDIT / 'python-browser-evidence.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: evidence[key] for key in ['result', 'network_path', 'model_calls', 'experiment_samples', 'algorithm_payload_matches_previous']}))
for name in ['result', 'reports']:
    assert not any((LAB / 'dataset/WikiSQL_Where' / name).iterdir())
