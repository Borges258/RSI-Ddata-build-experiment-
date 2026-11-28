// Contract tests use synthetic responses only. No backend or model connection is made here.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const root = path.resolve(__dirname, '..');
const platform = path.join(root, 'RSI/rsi-data-platform');
const ts = require(path.join(platform, 'node_modules/typescript'));
const resolve = Module._resolveFilename;
Module._resolveFilename = function(name, ...rest) {
  if (name.startsWith('@/')) name = path.join(platform, 'src', name.slice(2));
  return resolve.call(this, name, ...rest);
};
for (const extension of ['.ts', '.tsx']) Module._extensions[extension] = (module, filename) => module._compile(
  ts.transpileModule(fs.readFileSync(filename, 'utf8'), {fileName: filename, compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true, jsx: ts.JsxEmit.ReactJSX,
  }}).outputText, filename);
const exp = require(path.join(platform, 'src/xpages/Login/experiment/whereTen.ts'));
const knowledge = require(path.join(platform, 'src/xpages/Login/test/wikisql_where_knowledge.tsx'));
const run = require(path.join(platform, 'src/flows/com.horsecoder.common.whuTalent.dataTesting.core/Run/index.ts'));
const axios = require(path.join(platform, 'src/utils/axios/index.ts')).default;
global.window = {location: {href: 'http://127.0.0.1:3000/', origin: 'http://127.0.0.1:3000'}};
global.crypto = require('node:crypto').webcrypto;
const json = value => JSON.parse(JSON.stringify(value));
const view = exp.snapshotKnowledge(knowledge.createWikiSqlWhereKnowledgeView());
const envelope = result => ({status: 200, result: true, data: {value: {result: JSON.stringify(result)}}});

function success(sample, table) {
  const stageResults = Object.fromEntries(exp.STAGES.map(stage => [stage, {status: 'SUCCEEDED'}]));
  stageResults.WHERE_CONDITION_VALIDATE.valid = true;
  stageResults.WHERE_CONDITION_EXTRACT.modelCall = {model: exp.tenPreset.expectedModel, usage: {total_tokens: 1}};
  return {status: 'SUCCEEDED', completed: true, halt: false, conds: sample.goldSql.conds,
    request: {question: sample.question, table, stageResults}};
}

async function main() {
  assert.equal(exp.tenPreset.samples.length, 10);
  assert.equal(new Set(exp.tenPreset.samples.map(s => s.questionType)).size, 10);
  assert.equal(new Set(exp.tenPreset.samples.map(s => s.exampleId)).size, 10);
  for (const sample of exp.tenPreset.samples) {
    const table = exp.tenPreset.tables[sample.tableId];
    const prepared = exp.prepareSample(view, sample, table);
    const canvas = JSON.parse(prepared.structure);
    const task = JSON.parse(canvas.execution.params.request);
    assert.equal(canvas.execution.flowId, exp.WHERE_FLOW);
    assert.deepEqual(Object.keys(task).sort(), ['knowledge', 'question', 'structure', 'table']);
    assert.equal(task.question, sample.question);
    assert.equal(task.table.id, table.id);
    assert.equal(task.knowledge.activeTableId, table.id);
    assert.equal(JSON.stringify(task).includes('goldSql'), false);
    assert.equal(JSON.stringify(task).includes('history'), false);
    // Match the existing E3 experiment's frozen knowledge output exactly.
    assert.deepEqual(task.knowledge, knowledge.extractWikiSqlWhereKnowledge(
      knowledge.createWikiSqlWhereKnowledgeView({...table, headers: table.header}), table.id));
    assert.equal(exp.scoreResponse(sample, table, success(sample, table)).exact, true);
    assert.equal(exp.scoreResponse(sample, table, {status: 'FLOW_ERROR', halt: true, completed: false, conds: []}).safeCompleted, false);
    const missingStage = success(sample, table); delete missingStage.request.stageResults.WHERE_VALUE_NORMALIZE;
    assert.equal(exp.scoreResponse(sample, table, missingStage).safeCompleted, false);
    const wrongQuestion = success(sample, table); wrongQuestion.request.question = 'other question';
    assert.equal(exp.scoreResponse(sample, table, wrongQuestion).safeCompleted, false);
  }
  assert.throws(() => exp.snapshotKnowledge({elements: [], links: []}));
  const changed = json(view); changed.elements[0].pendant.data.detail.knowledge.statement = 'altered';
  assert.throws(() => exp.snapshotKnowledge(changed));
  assert.throws(() => exp.decodeResponse({status: 200, result: true, data: {value: {result: 'null'}}}));
  assert.throws(() => exp.decodeResponse({status: 500, result: true, data: {value: {result: '{}'}}}));
  const sample = exp.tenPreset.samples[0], table = exp.tenPreset.tables[sample.tableId];
  const wrongModel = success(sample, table); wrongModel.request.stageResults.WHERE_CONDITION_EXTRACT.modelCall.model = 'other';
  assert.equal(exp.scoreResponse(sample, table, wrongModel).status, 'MODEL_MISMATCH');
  const unorderedSample = exp.tenPreset.samples.find(s => s.goldSql.conds.length === 2);
  const unorderedTable = exp.tenPreset.tables[unorderedSample.tableId];
  const reordered = success(unorderedSample, unorderedTable); reordered.conds = [...reordered.conds].reverse();
  const scored = exp.scoreResponse(unorderedSample, unorderedTable, reordered);
  assert.equal(scored.exact, false); assert.equal(scored.normalized, true);

  let healthCalls = 0;
  global.fetch = async url => { healthCalls++; assert.equal(url, '/dataTesting-core/api/where-prior/health');
    return {ok: true, json: async () => ({status: 'READY', llmEnabled: false, llmConfigured: true})}; };
  await assert.rejects(() => exp.requireBackend(), /大模型尚未启用/);
  assert.equal(healthCalls, 1);
  axios.defaults.baseURL = 'https://other.invalid';
  await assert.rejects(() => exp.requireBackend(), /同源基座代理/);
  assert.equal(healthCalls, 1); axios.defaults.baseURL = '';

  let calls = 0, active = 0;
  run.flowRun = async params => {
    assert.equal(++active, 1, 'Only one task may be in flight');
    const task = JSON.parse(JSON.parse(params.structure).execution.params.request);
    const item = exp.tenPreset.samples[calls++];
    assert.equal(task.question, item.question);
    await new Promise(resolve => setTimeout(resolve, 1)); active--;
    return envelope(success(item, exp.tenPreset.tables[item.tableId]));
  };
  const previous = axios.defaults.timeout;
  const all = await exp.runTen(view, () => {});
  assert.equal(calls, 10); assert.equal(all.results.length, 10);
  assert.deepEqual(all.metrics, {denominator: 10, attempted: 10, safeCompleted: 10, exact: 10, normalized: 10});
  assert.ok(all.results.every(row => /^[a-f0-9]{64}$/.test(row.requestSha256)));
  assert.equal(axios.defaults.timeout, previous);
  calls = 0;
  run.flowRun = async params => {
    const item = exp.tenPreset.samples[calls++];
    return envelope(calls === 1 ? {status: 'FLOW_ERROR', completed: false, halt: true, conds: []}
      : success(item, exp.tenPreset.tables[item.tableId]));
  };
  const failedStage = await exp.runTen(view, () => {});
  assert.equal(calls, 10); assert.equal(failedStage.metrics.safeCompleted, 9);
  calls = 0; run.flowRun = async () => { calls++; throw new Error('Synthetic timeout'); };
  const interrupted = await exp.runTen(view, () => {});
  assert.equal(calls, 1); assert.equal(interrupted.completed, false);
  assert.equal(interrupted.metrics.denominator, 10);
  assert.equal(interrupted.results.filter(row => row.status === 'NOT_STARTED').length, 9);
  assert.equal(axios.defaults.timeout, previous);
  const output = {result: 'PASS',samples: 10, distinctTypes: 10, requestsSequential: true, goldAbsentFromTask: true,
    frozenKnowledgeEquivalentToExistingE3: true, rejectsIncompleteStagesAndWrongModel: true,
    failedStageContinues: true, transportFailureStopsWithoutRetry: true, disabledModelBlocksStart: true,
    actualModelCalls: 0, realExperimentsStarted: 0, responseSource: 'synthetic test fixtures'};
  fs.writeFileSync(path.join(root, 'audit/2026-11-28/page-ten-where/contracts.json'), JSON.stringify(output, null, 2) + '\n');
  console.log(JSON.stringify(output, null, 2));
}
main().catch(error => {console.error(error.stack); process.exitCode = 1;});
