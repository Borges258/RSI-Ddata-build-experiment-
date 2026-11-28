import { flowRun } from '../../../flows/com.horsecoder.common.whuTalent.dataTesting.core/Run';
import request from '../../../utils/axios';
import {
  createWikiSqlWhereKnowledgeView, extractWikiSqlWhereKnowledge,
  type WhereKnowledgeView, type WhereKnowledgeTable,
} from '../test/wikisql_where_knowledge';
import preset from './preset-ten.json';

export const FLOW_ENDPOINT = '/dataTesting-core/api/engine/flow';
export const WHERE_FLOW = '@com.horsecoder.common.whuTalent.dataTesting.core/WIKISQL_WHERE_GENERATION';
export const STAGES = [
  'WHERE_CONDITION_EXTRACT', 'WHERE_MULTI_CONDITION_EXTRACT', 'WHERE_COMPLETENESS_CHECK',
  'WHERE_COLUMN_MATCH', 'WHERE_OPERATOR_RECOGNIZE', 'WHERE_VALUE_EXTRACT',
  'WHERE_SCHEMA_VALUE_MATCH', 'WHERE_VALUE_NORMALIZE', 'WHERE_CONDITION_VALIDATE', 'WHERE_CONDITION_ASSEMBLE',
] as const;

export type Cond = [number, number, string | number];
type JsonObject = Record<string, any>;
interface Sample {
  position: number; exampleId: string; question: string; tableId: string;
  goldSql: { sel: number; agg: number; conds: Cond[] };
  questionType: string; history: JsonObject;
}
interface Table extends Omit<WhereKnowledgeTable, 'headers'> { header: string[]; [key: string]: unknown }
interface Preset {
  id: string; arm: string; expectedModel: string; selection: string;
  sourceSha256: Record<string, string>; samples: Sample[]; tables: Record<string, Table>;
  historyEvaluation: JsonObject;
}
export const tenPreset = preset as unknown as Preset;

export interface SampleResult {
  position: number; exampleId: string; question: string; tableId: string; goldConds: Cond[];
  questionType: string; history: JsonObject;
  predictionConds: Cond[] | null; status: string; safeCompleted: boolean;
  exact: boolean; normalized: boolean; errors: string[]; elapsedMs: number;
  requestSha256?: string; response?: JsonObject; modelCalls: JsonObject[];
}
export interface TenReport {
  runId: string; presetId: string; arm: string; expectedModel: string;
  startedAt: string; finishedAt?: string; pageUrl: string; endpoint: string;
  entryFlow: string; selectedFlow: string; sourceSha256: Record<string, string>;
  historyEvaluation: JsonObject;
  completed: boolean; results: SampleResult[];
  metrics: { denominator: number; attempted: number; safeCompleted: number; exact: number; normalized: number };
}

const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value));
const stable = (value: any): string => JSON.stringify(value, (_key, item) =>
  item && typeof item === 'object' && !Array.isArray(item)
    ? Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]])) : item);

// Read the actual canvas. This entry deliberately refuses changed priors during the freeze.
export function snapshotKnowledge(canvas: unknown): WhereKnowledgeView {
  if (!canvas || typeof canvas !== 'object' || !Array.isArray((canvas as WhereKnowledgeView).elements)
    || !Array.isArray((canvas as WhereKnowledgeView).links)) {
    throw new Error('先验知识画布尚未就绪，请稍后再运行。');
  }
  const view = clone(canvas) as WhereKnowledgeView;
  const knowledge = extractWikiSqlWhereKnowledge(view);
  const frozen = extractWikiSqlWhereKnowledge(createWikiSqlWhereKnowledgeView());
  if (stable(knowledge) !== stable(frozen) || view.elements.length !== frozen.atoms.length + frozen.patterns.length) {
    throw new Error('当前画布与冻结先验知识不一致，本次实验未启动。');
  }
  return view;
}

export function prepareSample(canvas: WhereKnowledgeView, sample: Sample, table: Table) {
  const scopedTable = { ...table, headers: table.header };
  const generated = createWikiSqlWhereKnowledgeView(scopedTable);
  const tableNodes = generated.elements.filter(element =>
    (element.pendant.data.detail.knowledge as JsonObject).scope === 'TABLE');
  const ids = new Set(tableNodes.map(element => element.id));
  const view = { ...clone(canvas), id: generated.id,
    elements: [...clone(canvas.elements), ...tableNodes],
    links: [...clone(canvas.links), ...generated.links.filter(link => ids.has(link.fromElementId) || ids.has(link.toElementId))],
  };
  const structure = JSON.stringify(view);
  // Explicit allowlist: goldSql and experiment scoring never enter the generation task.
  const task = { question: sample.question, table: scopedTable, structure,
    knowledge: extractWikiSqlWhereKnowledge(view, table.id) };
  return { structure: JSON.stringify({ ...view, execution: {
    flowId: WHERE_FLOW, params: { request: JSON.stringify(task) },
  } }) };
}

function validConds(value: unknown, table: Table): value is Cond[] {
  return Array.isArray(value) && value.length <= 4 && value.every(item =>
    Array.isArray(item) && item.length === 3 && Number.isInteger(item[0]) && item[0] >= 0 && item[0] < table.header.length
    && Number.isInteger(item[1]) && [0, 1, 2].includes(item[1])
    && ((typeof item[2] === 'number' && Number.isFinite(item[2])) || (typeof item[2] === 'string' && !!item[2].trim()
      && (table.types[item[0]].toLowerCase() !== 'real' || /^-?\d[\d,]*(?:\.\d+)?%?$/.test(item[2])))));
}

export function scoreResponse(sample: Sample, table: Table, response: JsonObject): SampleResult {
  const errors: string[] = [];
  let status = typeof response.status === 'string' ? response.status : 'INVALID_RESPONSE';
  const stages = response.request?.stageResults ?? {};
  const modelCalls = Object.entries(stages).flatMap(([stage, details]: [string, any]) =>
    (details?.reviewModelCalls?.length ? details.reviewModelCalls : details?.modelCall ? [details.modelCall] : [])
      .map((call: JsonObject) => ({ stage, ...call })));
  const predictionConds = validConds(response.conds, table) ? response.conds : null;
  if (!predictionConds) errors.push('预测 conds 格式无效。');
  if (status === 'SUCCEEDED') {
    if (response.completed !== true || response.halt !== false || STAGES.some(stage => stages[stage]?.status !== 'SUCCEEDED')
      || stages.WHERE_CONDITION_VALIDATE?.valid !== true) errors.push('Where 十阶段流程未完整通过。');
    if (response.request?.question !== sample.question || response.request?.table?.id !== table.id) errors.push('返回结果的题目或表格身份不一致。');
    if (!modelCalls.length || modelCalls.some(call => !call.model)) {
      status = 'MISSING_MODEL_EVIDENCE'; errors.push('返回结果缺少模型身份记录。');
    } else if (modelCalls.some(call => call.model !== tenPreset.expectedModel)) {
      status = 'MODEL_MISMATCH'; errors.push(`返回模型与预置实验模型 ${tenPreset.expectedModel} 不一致。`);
    }
  }
  if (Array.isArray(response.errors)) errors.push(...response.errors.map(String));
  const safeCompleted = status === 'SUCCEEDED' && errors.length === 0;
  const normalized = (conds: Cond[]) => conds.map(([col, op, value]) =>
    JSON.stringify([col, op, typeof value === 'string' ? value.toLowerCase() : value])).sort();
  return { position: sample.position, exampleId: sample.exampleId, question: sample.question, tableId: table.id,
    questionType: sample.questionType, history: sample.history,
    goldConds: clone(sample.goldSql.conds), predictionConds, status, safeCompleted,
    exact: safeCompleted && stable(predictionConds) === stable(sample.goldSql.conds),
    normalized: safeCompleted && stable(normalized(predictionConds!)) === stable(normalized(sample.goldSql.conds)),
    errors, elapsedMs: 0, response, modelCalls };
}

export function decodeResponse(envelope: JsonObject): JsonObject {
  if (envelope?.status !== 200 || envelope.result !== true || typeof envelope.data?.value?.result !== 'string') {
    throw new Error('基座返回的数据不符合标准 Flow 响应格式。');
  }
  const body: unknown = JSON.parse(envelope.data.value.result);
  if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error('Where 返回结果不是 JSON 对象。');
  return body as JsonObject;
}

export async function requireBackend() {
  const configured = new URL(request.defaults.baseURL || '/', window.location.origin);
  if (configured.origin !== window.location.origin || !['/', ''].includes(configured.pathname)) {
    throw new Error('实验必须通过当前前端的同源基座代理，请清除 NEXT_PUBLIC_API_BASE_URL 配置后重启前端。');
  }
  const response = await fetch('/dataTesting-core/api/where-prior/health', { cache: 'no-store', signal: AbortSignal.timeout(10000) });
  if (!response.ok) throw new Error('后端未就绪，请先启动前后端服务。');
  const health = await response.json();
  if (health.status !== 'READY') throw new Error('基座后端尚未就绪。');
  if (health.llmEnabled !== true || health.llmConfigured !== true) {
    throw new Error('大模型尚未启用或配置不完整。请配置后端 .env，并以 EnableLlm / START-LLM.cmd 重启服务后再点击运行。');
  }
}

const sha256 = async (value: unknown) => Array.from(new Uint8Array(await crypto.subtle.digest(
  'SHA-256', new TextEncoder().encode(JSON.stringify(value))))).map(byte => byte.toString(16).padStart(2, '0')).join('');

// Called only by the page button. No automatic start, retry or historical prediction replay.
export async function runTen(canvas: WhereKnowledgeView, publish: (report: TenReport) => void): Promise<TenReport> {
  const startedAt = new Date().toISOString();
  const report: TenReport = { runId: `where-ten-${startedAt.replace(/[:.]/g, '-')}`, presetId: tenPreset.id,
    arm: tenPreset.arm, expectedModel: tenPreset.expectedModel, startedAt, pageUrl: window.location.href,
    endpoint: new URL(FLOW_ENDPOINT, window.location.origin).href,
    entryFlow: '@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN', selectedFlow: WHERE_FLOW,
    sourceSha256: tenPreset.sourceSha256, historyEvaluation: tenPreset.historyEvaluation, completed: false, results: [],
    metrics: { denominator: tenPreset.samples.length, attempted: 0, safeCompleted: 0, exact: 0, normalized: 0 } };
  const emit = () => publish(clone(report));
  emit();
  const previousTimeout = request.defaults.timeout;
  // The official client and Next proxy both allow a multi-stage request up to ten minutes.
  request.defaults.timeout = 600000;
  let transportStopped = false;
  try {
    for (const sample of tenPreset.samples) {
      const table = tenPreset.tables[sample.tableId];
      const started = performance.now();
      let row: SampleResult;
      if (transportStopped) {
        row = { position: sample.position, exampleId: sample.exampleId, question: sample.question, tableId: sample.tableId,
          questionType: sample.questionType, history: sample.history,
          goldConds: clone(sample.goldSql.conds), predictionConds: null, status: 'NOT_STARTED', safeCompleted: false,
          exact: false, normalized: false, errors: ['前一请求的通信失败或返回格式异常；为避免重复或重叠调用，剩余题目未发送。'], elapsedMs: 0, modelCalls: [] };
      } else {
        report.metrics.attempted++;
        try {
          const params = prepareSample(canvas, sample, table);
          const requestSha256 = await sha256({ flowId: report.entryFlow, params });
          const envelope = await flowRun(params);
          row = scoreResponse(sample, table, decodeResponse(envelope));
          row.requestSha256 = requestSha256;
        } catch {
          transportStopped = true;
          row = { position: sample.position, exampleId: sample.exampleId, question: sample.question, tableId: sample.tableId,
            questionType: sample.questionType, history: sample.history,
            goldConds: clone(sample.goldSql.conds), predictionConds: null, status: 'TRANSPORT_ERROR', safeCompleted: false,
            exact: false, normalized: false, errors: ['请求通信失败或响应格式异常。后端可能仍在执行，请检查服务日志；本次不自动重试。'], elapsedMs: 0, modelCalls: [] };
        }
        row.elapsedMs = Math.round(performance.now() - started);
      }
      report.results.push(row);
      report.metrics.safeCompleted += Number(row.safeCompleted);
      report.metrics.exact += Number(row.exact);
      report.metrics.normalized += Number(row.normalized);
      emit();
    }
    report.completed = !transportStopped;
    report.finishedAt = new Date().toISOString();
    emit();
    return report;
  } finally { request.defaults.timeout = previousTimeout; }
}

export function downloadReport(report: TenReport) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url; link.download = `${report.runId}.json`; link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
