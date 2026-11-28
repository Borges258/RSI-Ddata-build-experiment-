import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

backend = Path('F:/Agent_LAB/RSI/rsi-data-spring-boot')
spec = importlib.util.spec_from_file_location('transport', backend / 'scripts/run-where-experiment.py')
transport = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)
checks = []
for cohort in ('formal', 'return'):
    runner, formal = transport.load_runner(cohort)
    original_build = formal.build_request
    original_http = formal.request_json
    sent = []
    def capture(url, body, timeout):
        sent.append((url, body))
        return {'data': {'value': {'result': '{"status":"SUCCEEDED","conds":[[0,0,"Alpha"]]}'}}}
    formal.request_json = capture
    transport.install_transport(runner, formal, cohort)
    args = SimpleNamespace(flow_url='http://127.0.0.1:30845/api/engine/flow', prior_url='http://127.0.0.1:30845/api/where-prior')
    sample = {'question': 'Which city is Alpha?'}
    table = {'id': 'transport-table', 'header':['City'], 'types':['text'], 'rows':[['Alpha']]}
    graph = {'structure': '{"elements":[],"links":[]}', 'knowledge': {'activeTableId':table['id'], 'atoms':[], 'patterns':[], 'relations':[]}}
    for arm in ('E1','E2','E3'):
        _, old_body = original_build(arm,sample,table,graph,args)
        url, body = formal.build_request(arm,sample,table,graph,args)
        assert url == args.flow_url
        assert body['flowId'] == transport.PREFIX + 'FLOW_RUN'
        view = json.loads(body['params']['structure'])
        task = view['execution']
        if arm == 'E1':
            assert task['flowId'] == transport.PREFIX + 'WHERE_PRIOR_PARSE'
            assert json.loads(task['params']['request']) == old_body
        else:
            assert task == old_body, 'Frozen experiment input changed'
        response = formal.request_json(url,body,1)
        parsed = response if arm == 'E1' else formal.decode_flow(response)
        assert parsed['conds'] == [[0,0,'Alpha']]
        assert sent[-1][0] == args.flow_url
        checks.append({'cohort':cohort,'arm':arm,'officialFlowRun':True,'frozenPayloadEqual':True,'responseCompatible':True})
    assert formal.PRIOR_SOURCE.is_file()
    assert str(formal.RESULT).startswith(str(backend / 'engineering-runs'))
result = {'callsToProvider':0,'checks':checks}
Path(__file__).with_name('experiment-transport-result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result))
