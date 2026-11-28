import React from 'react';
import { Alert, Button, Modal, Progress, Table, Typography } from 'antd';
import { downloadReport, tenPreset, type SampleResult, type TenReport } from './whereTen';

interface Props { open: boolean; running: boolean; error: string; report: TenReport | null; onClose: () => void }

export default function WhereTenResults({ open, running, error, report, onClose }: Props) {
  const count = report?.results.length ?? 0;
  return <Modal title="Where 十题实验结果" open={open} width="90vw" onCancel={onClose}
    mask={{ closable: !running }} keyboard={!running} closable={!running}
    footer={[
      <Button key="download" disabled={!report || !count} onClick={() => report && downloadReport(report)}>下载结果 JSON</Button>,
      <Button key="close" disabled={running} onClick={onClose}>关闭</Button>,
    ]}>
    <Typography.Paragraph>
      E3：先验知识＋原子 Skill；固定使用历史实验成功且金标严格匹配的 10 种题型。金标仅用于评分，不参与生成。
    </Typography.Paragraph>
    {error && <Alert type="error" showIcon title={error} />}
    <Progress percent={Math.round(count / tenPreset.samples.length * 100)}
      status={running ? 'active' : error || (report && report.metrics.safeCompleted < report.metrics.denominator) ? 'exception' : 'normal'} />
    <Typography.Paragraph aria-live="polite">
      {running ? `正在执行第 ${Math.min(count + 1, tenPreset.samples.length)} / ${tenPreset.samples.length} 题，请保持页面打开。` : `已处理 ${count} / ${tenPreset.samples.length} 题。`}
      {report && ` 已发送 ${report.metrics.attempted} 题；安全完成 ${report.metrics.safeCompleted}/10；严格匹配 ${report.metrics.exact}/10；忽略 AND 顺序及大小写匹配 ${report.metrics.normalized}/10。`}
    </Typography.Paragraph>
    <Table<SampleResult> rowKey="exampleId" size="small" pagination={false} dataSource={report?.results ?? []}
      scroll={{ x: 1100, y: 430 }} columns={[
        { title: '题号', dataIndex: 'position', width: 65, render: (_value: number, _row, index) => index + 1 },
        { title: '题型', dataIndex: 'questionType', width: 150 },
        { title: '问题', dataIndex: 'question', width: 300 },
        { title: '金标 conds', dataIndex: 'goldConds', width: 240, render: value => <code>{JSON.stringify(value)}</code> },
        { title: '预测 conds', dataIndex: 'predictionConds', width: 240, render: value => <code>{value === null ? '—' : JSON.stringify(value)}</code> },
        { title: '严格匹配', dataIndex: 'exact', width: 90, render: (value: boolean) => value ? '是' : '否' },
        { title: '执行状态', dataIndex: 'status', width: 170 },
      ]} expandable={{ expandedRowRender: row => <>
        <Typography.Paragraph>样本：{row.exampleId}；历史成功记录：{String(row.history.recordPath)}。</Typography.Paragraph>
        <Typography.Paragraph>耗时：{(row.elapsedMs / 1000).toFixed(1)} 秒；模型调用记录：{row.modelCalls.length} 条。</Typography.Paragraph>
        {row.errors.map((message, index) => <div key={index}>{message}</div>)}
        <pre style={{ whiteSpace: 'pre-wrap', maxHeight: 260, overflow: 'auto' }}>{JSON.stringify(row.response ?? {}, null, 2)}</pre>
      </> }} />
    <Typography.Paragraph type="secondary">
      所有比率分母固定为 10，失败及未发送题目均计入分母。这里只比较 WHERE 条件，不报告完整 SQL 执行准确率。
      结果保留在当前页面，请下载后留存。
    </Typography.Paragraph>
  </Modal>;
}
