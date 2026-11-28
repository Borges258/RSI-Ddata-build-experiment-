# Where 纳入基座工程

2026-11-28。Where 是基座注册的一组原子能力和组合 Flow；正式入口、部署和页面均使用三个基座原有机制。

## 正式工程链路

```text
visual VisualDiagram（通用库，源码不变）
  → platform 原型页面 getView → flowRun({ structure })
  → POST /dataTesting-core/api/engine/flow（开发代理到 30845）
  → core-web FlowEngineController（标准 Status/data.value 包装）
  → core-flow FlowEngineService → FlowInvocation
  → FLOW_RUN → 已注册的通用/组合 Flow
  → Where 十阶段 Flow → 冻结的原子 Skill
  → core-flow WhereSkillTransport
  → core-core WherePriorService
  → core-integration WherePriorGateway → 冻结的提示词/供应商实现
```

`/facade/engine/flow` 继续使用同一个执行服务，并保留基座原有的原始 Map 返回格式。HTTP 与 Facade 没有被改成 Where 专用接口。原型的 11 个通用 Skill 及 `@cn.edu.whu/FLOW_ADD_ABS` 已同步；注册清单没有重复 ID 或悬空引用。

`core-flow` 显式声明 `core-core` 依赖，使用业务服务类型。`core-core → core-integration → core-common` 沿用基座层次。供应商实现复制进 `core-integration` 后字节不变；该历史类只作实现库使用，不注册为 Web Bean。`core-web` 只保留 Where 就绪检查，Where 业务统一经原有 Flow 控制器。

## 输入契约

页面严格保留原型的画布、运行按钮和标准节点/连线渲染，只将 `user_favorites_display` 换成冻结的 `wikisql_where_knowledge`。`flowRun` 请求文件与原型逐字节一致。页面没有增加问题、表格、结果或其它控件。

原型并未实现把任意知识图自动编译为执行计划。此次补全 `FLOW_RUN`：保留外层唯一参数 `structure: String`，在其画布 JSON 中接受显式任务 `execution: {flowId, params}`。Where 的 `flowId` 与其它注册 Flow 平等处理，公共执行入口不导入 Where 算法。

```json
{
  "flowId": "@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN",
  "params": {
    "structure": "序列化后的 {id,elements,links,execution:{flowId,params}}"
  }
}
```

Where 任务的 `execution` 示例：

```json
{
  "flowId": "@com.horsecoder.common.whuTalent.dataTesting.core/WIKISQL_WHERE_GENERATION",
  "params": {
    "request": {
      "question": "当前问题",
      "table": {"id":"当前表ID","headers":["字段"],"types":["text"],"rows":[["当前取值"]]}
    }
  }
}
```

`request` 可为对象或 JSON 字符串，边界适配器将其转为冻结 Flow 所需的字符串。`header/headers` 只在该工程边界补齐一致的别名，冲突输入被拒绝；不更改原子 Skill。没有显式 `structure/knowledge/knowledgeContext` 时，任务使用当前画布作为知识；已有实验的显式知识上下文保持原样。

纯知识图没有问题和表格任务，`FLOW_RUN` 返回 `result` 字符串，其中 `status=INPUT_REQUIRED`。原型按钮仍只提交知识图，因此当前页面点击运行会得到此状态；页面不显示新增面板。完整生成由业务调用方通过同一个 `FLOW_RUN(structure)` 提供任务。没有硬编码演示问题、默认表或从图中臆造任务，也没有把知识关系当作可执行 DAG。

注册的 `WIKISQL_WHERE_GENERATION(request)`、十个原子 Flow 和原结果结构继续可用。E1 的冻结先验解析由 `WHERE_PRIOR_PARSE` 注册为同级 Flow；工程包装只调用原供应商实现，不修改提示词或推理。

正式后端已删除旧的 `/api/where-prior/prepare`、`/parse`、`/skill` HTTP 业务入口，只保留 `/api/where-prior/health` 就绪检查。独立 `where-prior/` 工程及 18086 启动器、旧前端工作台、自定义知识节点和两个旧冒烟脚本已从 RSI 删除。冻结原始实现保留在审计快照中，运行副本位于 `core-integration`。正常业务统一经基座 HTTP/Facade → FlowEngine → 注册能力。

历史正式实验与当前入口须区分：历史 E1 使用独立 18086 `/parse`，历史 E2/E3 使用基座 `/api/engine/flow` 直接选择 Where Flow，没有经过 `FLOW_RUN(structure)`。这些历史脚本和 2914 项实验资料保持原字节；它们只用于历史追溯，不再作为当前执行入口。

旧 `dataset/WikiSQL_Where` 已按用户要求更名为 `WikiSQL_Where_bak`，完整保留原内容。新 `WikiSQL_Where` 只复制原 `data`，实验脚本在 `experiment` 中重新编写，`reports` 和 `result` 初始为空。算法、先验知识和模型参数不变；评估定义继续区分 SCR、WHERE 结构、选中行一致和完整 SQL EX。

当前 `scripts/run-where-experiment.py formal` 直接委托新 `dataset/WikiSQL_Where/experiment/run_ablation.py`，不再导入或改写旧 runner。E1/E2/E3 均经官方 `FLOW_RUN`；E1 选择 `WHERE_PRIOR_PARSE`，E2/E3 选择 `WIKISQL_WHERE_GENERATION`。formal 新输出位于 `dataset/WikiSQL_Where/{result,reports}/<run-id>`；return 入口也使用新 runner 读取原 400 条数据，输出仍隔离在后端 `engineering-runs/return/{result,reports}`。每次运行的 manifest 记录数据、算法、工程源码、JAR 与配置哈希，不允许不同来源续跑。

2026-11-28 严格审查后修复实验传输：新 runner 不再使用 Python HTTP 直连后端。它通过 IPC 驱动真实浏览器加载 platform 页面，在浏览器中执行原有 `flowRun` 和原有 Axios，经原有 `/dataTesting-core` 代理进入正式后端。客户端由现有前端源码与冻结知识模块编译，实验接入代码仅位于 dataset 的 experiment 目录；没有改动三个基座源码或新增接口/页面。浏览器生成当次知识，E1/E3 的外层 structure 包含真实知识节点和连线；E2 保留显式空先验。算法输入含义保持不变。

这条实验链使用前端客户端，但不点击原型按钮，也没有实现画布编辑/任务编排。原型页面按钮保持现状。实验任务由 dataset 驱动供给浏览器，由浏览器构造 structure.execution；未来从可编辑画布读取知识仍需另行开发。默认实验平台地址为 `http://127.0.0.1:3000`，`--platform-url` 只接收前端源站；已移除后端 `--flow-url` 选项和直连回退。正式运行需用户先启动 platform 与 AppStarter，再显式 `--execute`。

每次运行记录浏览器版本、原有客户端及依赖 bundle 哈希；每条请求记录实际浏览器 XHR 证据，并核对问题、表格、知识图及提取知识与冻结输入一致。E0 继续明确作为历史 E4 复用对照。此次修复的验证使用真实浏览器、真实 platform 代理和正式 JAR；模型关闭，只发合成任务，未启动正式实验。

默认只执行离线预检，不访问服务、不产生实验结果。实验必须由用户显式加 `--execute` 启动。具体命令和输出说明见新 `dataset/WikiSQL_Where/experiment/README.md`。

```powershell
python scripts/run-where-experiment.py formal --run-id NEW_ID
python scripts/run-where-experiment.py return --run-id NEW_ID
# 默认只做离线预检；仅显式追加 --execute 才调用模型。
```

## 冻结与复核

`algorithm-freeze/where-v1.json` 固定 29 项源码/资源哈希。`WhereAlgorithmFreezeTest` 在正常 Maven 测试中检查：先验知识、十阶段编排、原子 Skill、支持逻辑、提示词/供应商实现和测试知识视图。唯一允许的原算法文件编辑是 `WhereLlmSkillClient.post(ObjectNode)` 的传输委托；该方法之前所有字节不变，整合后的完整文件哈希也被锁定。

冻结快照和正式实验文件的完整哈希位于工作区 `audit/2026-11-28/merge/`。`verify-integrity.cjs` 额外检查原型、visual 源码、页面仅两处知识替换、实验文件和注册引用。`differential.cjs` 将冻结源码编译成独立覆盖类，在正式 AppStarter 下运行同组契约测试，与整合版比较所有场景和供应商请求。

## 构建与启动

父工程使用 Java 8，执行 `mvn clean verify`，产物为 `core-starter/target/core-starter-1.0.0-executable.jar`。本机离线缓存的验证设置在 `audit/2026-11-28/merge/maven-offline-settings.xml`，它仅匹配既有 Maven 缓存来源，不修改生产仓库配置。

```powershell
# 在后端根目录；数据库、注册中心等仍按基座 profile / 环境变量配置。
.\core-starter\run-scaffold.ps1 -Profile dev
# 需要真实模型调用时才显式使用 -EnableLlm。
```

启动脚本运行正式 AppStarter；读取工作区 `.env` 的同名模型配置只进入后端环境，默认模型调用关闭。`WHERE_PRIOR_REASONING_EFFORT` 和 `WHERE_PRIOR_TOKEN_FIELD` 继续按冻结实现读取原环境变量，不重设算法参数。前端照常在 platform 执行 `npm run dev`。

生产静态导出仍需部署 `/dataTesting-core` 反向代理到正式后端；这是原型现有部署要求。既有 TypeScript 全量诊断不被 `next build` 覆盖，原型配置仍是 `ignoreBuildErrors=true`。

工程测试使用真实 AppStarter、HTTP/Facade、事务入口和 Flow 注册；只替换数据库连接及外部模型为确定性测试桩。原始冻结版本的 HTTP `/skill` 只在差分测试配置中注册，不进入正式部署。

2026-11-28 已额外验证真实链路：正式可执行 JAR 通过 `run-scaffold.ps1 -EnableLlm` 启动，事务使用隔离的本地 MariaDB 10.2.11，开发代理使用 platform 原有转发，真实模型读取工作区 `.env`。合成问题 “Which cities have population greater than 100?” 经过 `FLOW_RUN → WIKISQL_WHERE_GENERATION` 的十阶段，返回 `SUCCEEDED/completed=true/conds=[[1,1,100]]`，4 次供应商返回模型均为 `gpt-5.6-sol`，总耗时 9643 ms。证据位于工作区 `audit/2026-11-28/merge/live-{request,response,evidence}.json`。

该验证证明本地部署下官方链路与真实模型可达；未连接原 profile 的远程数据库或注册中心，也未重跑正式实验。页面保持原型输入能力，单独点击纯知识图的运行按钮仍为 `INPUT_REQUIRED`；不能将 API 端到端成功描述为页面已具备完整任务输入界面。
