// Experiment driver only. Imports the unchanged production frontend; adds no UI.
import { flowRun } from '../../../RSI/rsi-data-platform/src/flows/com.horsecoder.common.whuTalent.dataTesting.core/Run';
import request from '../../../RSI/rsi-data-platform/src/utils/axios';
import { createWikiSqlWhereKnowledgeView, extractWikiSqlWhereKnowledge } from '../../../RSI/rsi-data-platform/src/xpages/Login/test/wikisql_where_knowledge';

const prefix = '@com.horsecoder.common.whuTalent.dataTesting.core/';

function prepareWhere(input: {arm: string; question: string; table: any}) {
  if (!['E1', 'E2', 'E3'].includes(input.arm)) throw new Error('A live arm is required');
  if (!input.question || !Array.isArray(input.table?.header)) throw new Error('Missing question/table');
  const table = {...input.table, headers: input.table.header};
  const view = createWikiSqlWhereKnowledgeView(table);
  const structure = JSON.stringify(view);
  const knowledge = extractWikiSqlWhereKnowledge(view, table.id);
  const task: any = {question: input.question, table};
  if (input.arm === 'E1') task.knowledge = knowledge;
  else if (input.arm === 'E2') task.knowledgeContext = {
    version: 'wikisql-where-prior-v1', activeTableId: table.id, atoms: [], patterns: [], relations: [],
  };
  else Object.assign(task, {structure, knowledge});
  // Keep execution outside the frozen knowledge structure. E2 supplies no prior graph.
  const canvas: any = input.arm === 'E2'
    ? {id: 'wikisql-experiment-E2', elements: [], links: []} : JSON.parse(structure);
  canvas.execution = {flowId: prefix + (input.arm === 'E1' ? 'WHERE_PRIOR_PARSE' : 'WIKISQL_WHERE_GENERATION'),
    params: {request: JSON.stringify(task)}};
  return {structure: JSON.stringify(canvas)};
}

(window as any).__whereExperiment = Object.freeze({
  initialize(timeout: number) { request.defaults.timeout = timeout; },
  prepareWhere,
  // This calls the original flowRun and original Axios interceptors in the browser.
  invoke(params: {structure: string}) { return flowRun(params); },
});
