# 当前版本说明

下文保留按钮改造前的复现材料验收记录。当前已按后续要求接通原页面按钮的十题 E3 实验；最新实施、测试范围和证据见 [按钮十题验收](../audit/2026-11-28/page-ten-where/实施与验收.md)，启动见 [十题说明](点击运行十题实验.md)。历史 `environment.json` 是改造前的机器和来源快照，不能据此判断当前前端文件应与旧哈希相同。

# 复现材料命令验证记录

验证日期：2026-11-28；Windows / PowerShell 7.6.9；工作区 `F:\Agent_LAB`。

本次只新增 `reproduce/` 材料，没有修改三个基座源码、冻结算法、前端页面、实验 runner、数据或历史备份。正式实验未启动，模型调用数为 **0**。

| 实际验证 | 结果 |
| --- | --- |
| 四个 PowerShell 文件语法解析 | 通过 |
| `stack.ps1 -Action check` | 依赖检查通过，读取实际版本，不显示 `.env` 内容 |
| `experiment.ps1 -RunId reproduction_check` | 410 条正式集、358 张表、410 个历史 E0 身份匹配通过；离线零网络、零输出写入 |
| `experiment.ps1 -Cohort return -RunId reproduction_return_check` | 400 条回归集、388 张表通过；离线零网络、零输出写入 |
| `stack.ps1 -Action up` | 初始化新的本地数据库，启动正式 AppStarter 与 Next；LLM 关闭 |
| 平台页面及同源健康代理 | 页面 HTTP 200；经3000代理的健康状态 READY，llmEnabled=false |
| `node reproduce/check-browser.cjs` | 真实 Edge 158.0.4370.45，真实前端 flowRun/Axios XHR，通过 |
| 合成通用 Flow | 经标准 FLOW_RUN 返回 `5.0` |
| 合成 E1/E2/E3 | 均进入正式注册链路并在 `LLM_DISABLED` 边界停止；未向供应商发请求 |
| 合成 E3 知识传递 | 浏览器发送知识与后端接收知识一致，knowledgeContext 非空 |
| `stack.ps1 -Action down`、再次 `up` | 已验证保留数据库后的再次启动和浏览器检查，通过 |
| 最后一次 `down` + `status` | 无登记实例，3000 / 30845 / 40846 全部关闭 |
| 现有 Python 契约测试 | 12 项通过 |
| `node audit/2026-11-28/merge/verify-integrity.cjs` | 29 项冻结、251 个原型文件、87 个 visual 文件、2914 项历史实验记录完整性通过；25 Flow / 25 Event 无重复、无悬空引用 |

浏览器实际请求、响应及前端 bundle 来源哈希保存在 [validation/browser-chain.json](validation/browser-chain.json)。实际运行版本、关键数据/脚本/产物 SHA256 保存在 [environment.json](environment.json)。最终离线复核记录见 [validation/offline-checks.json](validation/offline-checks.json)。

沙箱内终止 Windows 进程树返回 Access denied，因此本次停止服务使用了已授权的沙箱外执行。停止脚本按 PID 与进程创建时间核对所属实例；数据库正常关闭。新数据库和可覆盖的运行日志保存在 `.runtime`，不参与冻结算法或正式实验结果。

以下内容未在本次执行：`-EnableLlm` 的服务启动、`-Execute` 的正式或少量实验、真实供应商调用、Maven 重建、pnpm/Yarn 安装、visual 重建、其它操作系统或新机器安装。文档明确区分已有依赖的已验证快速路径与新机器依赖准备。此前真实模型验证或历史实验不作为本次调用证据。
