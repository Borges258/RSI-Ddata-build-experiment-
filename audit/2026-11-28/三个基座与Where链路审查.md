# 三个基座原型与 RSI Where 改动对照审查

审查日期：2026 年 11 月 28 日（Asia/Shanghai）。本次只审查、比对和离线诊断；未修改六个项目的源码、配置或依赖，未提交、合并、启动服务或调用模型。新增材料仅位于 `F:/Agent_LAB/audit/2026-11-28/`。

## 1. 审查结论

你的核心判断成立：Where 应当作为基座工程所承载的一个场景能力及其组合流程，不能以独立实验服务通过验证，替代三个基座的接口闭合与原有能力保留。

当前实现需要准确描述为：**Where 已注册进基座的 Flow 引擎，并经过统一 HTTP 入口，但首页被绑定到 Where 专用入口，多个原子事件仍强依赖一个未纳入基座父工程的独立 Spring 服务；通用画布运行入口仍未实现。** 因而不能说它完全没用基座，也不能说它已经完成了基座整合。

另一个重要事实：后端原型与 RSI 并非同一提交基线。原型比 RSI 多一个 `feat: examples` 提交，包含 11 个通用技能及其 Flow。它们在 RSI 中缺失，属于确定的“原型能力尚未同步”；Git 证据不支持直接说这是此次本地 Where 改动删除了它们。后续合并必须区分提交基线差异、本地已暂存改动和未提交 Where 扩展。

## 2. 范围、基线与证据

完整比对了三个项目的源码、声明文件、Flow JSON、构建清单和配置；检查了后端 11 个 Maven 模块、前端本地库依赖、画布读写 API、HTTP API 与 Feign Facade、流程注册及引用、Where 输入输出和外置模型服务。为还原实验的真实消费者，补充阅读了两组实验 runner 的请求构造与 README，没有重新运行实验或重新评价数据。

| 项目 | Absolute_Prototype HEAD | RSI HEAD | 关系 |
| --- | --- | --- | --- |
| platform | `29ecb6c` | `29ecb6c` | 同一提交，RSI 有本地扩展 |
| visual | `b80f121` | `b80f121` | 同一提交，源码与声明相同 |
| spring-boot | `f6d6dba` | `58051d9` | 原型多出 `f6d6dba feat: examples`，25 个文件变动 |

六个项目中，三个原型的 Git 工作区均干净。RSI 的历史和工作区状态均已保存到 [audit-evidence.json](F:/Agent_LAB/audit/2026-11-28/audit-evidence.json)。未提交文件的作者和先后归属不能仅凭当前 Git 状态确定，因此本报告不把所有本地差异归到同一个人或同一轮任务。

排除 `.git`、`.idea`、依赖安装目录、构建目录、缓存与二进制后，文件比较如下。这里的新增/缺失是目录快照差异，不等于 Git 新增/删除动作。

| 项目 | 原型文件数 | RSI 文件数 | 同路径内容变化 | RSI 新增 | RSI 缺少原型文件 |
| --- | ---: | ---: | ---: | ---: | ---: |
| platform | 104 | 111 | 2 | 7 | 0 |
| visual | 84 | 87 | 0 | 3 | 0 |
| spring-boot | 63 | 77 | 5 | 36 | 22 |

visual 的 3 项新增为 `analyze.txt`、`pnpm-lock.yaml`、`pnpm-workspace.yaml`。platform 新增数包含生成的 `next-env.d.ts`。逐文件列表和 SHA-256 见证据 JSON 及 [source-inventory-before.json](F:/Agent_LAB/audit/2026-11-28/source-inventory-before.json)。这些数字不是业务源文件的净增减统计。

## 3. 原型规定的真实工程链路

### 3.1 三个项目的角色与依赖方向

| 项目 | 实际职责 | 工程依赖 |
| --- | --- | --- |
| `rsi-data-visual` | 通用画布组件库；管理节点、连线、布局及视图状态 | 不依赖 platform，不依赖 Java 服务，不执行 Flow |
| `rsi-data-platform` | 页面、业务节点渲染、画布数据组装、请求适配与结果处理 | 通过 `file:../rsi-data-visual` 使用画布库；使用本地 `@horsecoder/flow@1.0.3`；HTTP 调用后端 |
| `rsi-data-spring-boot` | Flow 注册、组合流程、原子事件、统一 HTTP/Facade、业务与集成模块 | Java 8、Spring Boot `2.1.9.RELEASE`、Flow `0.4.14`，以及配置对应的基础设施 |

前后端不是 Maven/npm 互相引用，而是在 HTTP、Flow ID、参数、结果包装这些边界上耦合。visual 也不是单独的执行服务。

```mermaid
flowchart LR
    V[visual 画布库] --> P[platform 页面与业务适配]
    P -->|getView / JSON structure| R[flowRun 请求]
    R --> H[POST api/engine/flow]
    H --> S[FlowEngineService]
    F[Feign FlowEngineFacade] --> FH[facade/engine/flow]
    FH --> S
    S --> E[FlowEngine 按 flowId 执行]
    J[resources/flow JSON] --> E
    C[FlowComponent / Flow 事件] --> E
    E --> O[组合 Flow 与原子能力]
```

### 3.2 后端 Maven 依赖图

父 POM 聚合 11 个模块。以下是源码 POM 的直接内部依赖，不能把整个后端误解成只有 `core-flow` 一个目录。

| 模块 | 直接内部依赖 | 关键外部依赖/角色 |
| --- | --- | --- |
| core-common | 无 | auth、Spring Web、Lombok |
| core-domain | 无 | Eureka、OpenFeign、Feign HTTP、Lombok；对外契约基础 |
| core-integration | core-common | 外部系统集成层脚手架 |
| core-dal | core-common | MyBatis、MySQL、Druid、mapping |
| core-core | core-dal、core-integration、core-domain | Flow starter、业务层 |
| core-flow-common | core-core | Flow starter、流程公共能力 |
| core-flow-domain | core-domain | FlowRequest/FlowEngine/FlowScan 相关 provided 依赖、Facade 契约 |
| core-flow | core-flow-common、core-flow-domain | 流程资源、组合流程和事件实现 |
| core-web | core-core、core-flow | HTTP/Facade 实现、Swagger |
| core-starter | core-web | 正式 Spring 启动入口及运行配置 |
| core-test | core-starter | Spring 测试、TestNG、MariaDB4j |

`core-domain` 与 `core-flow-domain` 是独立发布的 POM，不直接继承根父 POM；不能假定根上的所有版本设置自动作用于它们。Where 独立服务也不继承此工程父 POM。

`AppStarter` 的 `@ComponentScan` 和 `@FlowScan` 覆盖基座包，Where 类所在包在此范围内。Flow JSON 放在 `core-flow/src/main/resources/flow/**`，原型 POM 对此资源路径声明 bundle。基座通过资源流程定义与 Java 事件注册配对执行；仅有 Java 类或仅有画布都不能代替这套注册链路。

运行还要区分 profile 与基础设施：主配置默认 `prod`，随附配置为 `dev/test/remote`；数据源、服务注册等由 profile 和环境配置提供。本轮未启动数据库、Redis、注册中心或任一 Spring 服务，也不宣称验证了这些外部依赖的可达性。

### 3.3 页面到后端的实际契约

1. `app/layout.tsx` 装配 `ReduxProvider`；store 初始化调用 `loadAll()`，注册前端 Flow 元数据与远程 facade。
2. `app/page.tsx` → `LoginWrapper` → `LoginPage`。
3. 页面通过 `VisualDiagram` 的 `setView/getView` 读写 `{id, elements, links}`。
4. 原型按钮直接调用 `flowRun({structure: JSON.stringify(getView(...))})`。它没有先调用前端 `execute()`，也没有在浏览器解释执行画布。
5. `flowRun` 向 `/dataTesting-core/api/engine/flow` POST：

```json
{
  "flowId": "@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN",
  "params": { "structure": "序列化后的 ViewState" }
}
```

6. 开发 rewrite 将此前缀转发至 `127.0.0.1:30845` 的 `/api/engine/flow`。生产为静态导出，部署仍需提供对应反向代理或 API baseURL。
7. API Controller 调用 `FlowEngineService.runFlowByFlowId`。服务注册默认作用域参数，运行指定 Flow，读取该 Flow 声明的结果并释放引擎。
8. API 响应由 `Status.successBuilder().addDataValue(...).map()` 包装；前端 axios 按 `StandardResponse` 接收，facade 提取 `data.value`。
9. `/facade/engine/flow` 与 Feign `FlowEngineFacade` 复用相同 Service，但返回原始结果 Map，**不带 API 的 StandardResponse 包装**。这两个协议不能混用。

源码依据：[原型 flowRun](F:/Agent_LAB/Absolute_Prototype/rsi-data-platform/src/flows/com.horsecoder.common.whuTalent.dataTesting.core/Run/index.ts:24)、[API Controller](F:/Agent_LAB/Absolute_Prototype/rsi-data-spring-boot/core-web/src/main/java/com/horsecoder/common/whuTalent/core/flow/FlowEngineController.java)、[Facade 实现](F:/Agent_LAB/Absolute_Prototype/rsi-data-spring-boot/core-web/src/main/java/com/horsecoder/common/whuTalent/core/flow/FlowEngineFacadeImpl.java)。

### 3.4 画布、知识与执行流程是三个不同的数据层

| 层 | 结构 | 语义 |
| --- | --- | --- |
| 通用画布 | `id/elements/links`，坐标、`fromElementId/toElementId`、pendant | 渲染与交互容器 |
| Where 知识 | `knowledge/knowledgeRelation`，作用域、来源、规则、别名、SUPPORTS 等关系 | 为模型提供上下文 |
| 可执行 Flow | `id/params/results/nodes/routes`，`reference`，路由条件 | 引擎执行顺序、事件调用、参数传递 |

原型 `FlowCodeRun` 的注释允许 structure 表达先验知识、原子能力、流程能力或 Agent 编排，但实际代码只是按元素数量选择固定示例；不存在一个已实现的通用 `ViewState → Flow DSL` 编译器。

Where 知识图文件开头也明确写着 “knowledge graph, not an Agent DAG”。其中 26 条知识关系不控制十个技能的执行顺序；执行顺序固定在另一份 Flow JSON。将画布知识关系说成已经驱动了通用工程编排，没有源码依据。

## 4. 原型能力清单及原型自身缺口

### 4.1 可复用能力

后端原型有 13 份流程：1 份 RUN、11 份技能、1 份组合流程。11 个技能为 ADD、SUBTRACT、MULTIPLY、DIVIDE、ABS、MAX、CONCAT、TRIM、UPPERCASE、LENGTH、IS_BLANK；JSON 与有效 `@Flow` 事件引用逐一闭合。组合流程 `@cn.edu.whu/FLOW_ADD_ABS` 调用 ADD 再调用 ABS。

**结果重命名不是错误。** ADD 子 Flow 输出 `result`，父节点将其命名为 `num`；Where 子 Flow 输出 `result`，父节点命名为 `stageResult`。已检查本地 Flow `0.4.14` 的 `FlowExecutable` 字节码，其子流程入参与出参均按声明位置映射，允许这类改名。证据：[flow-executable-bytecode.txt](F:/Agent_LAB/audit/2026-11-28/flow-executable-bytecode.txt)。不能因名称不同就判定接口不匹配。

### 4.2 原型不能直接视为已打通的完整应用

| 原型缺口 | 证据与影响 |
| --- | --- |
| 前后端 RUN ID 不同 | 前端 `dataTesting.core/FLOW_RUN`，原型后端 JSON 为 `skillTesting.core/FLOW_RUN`；默认按钮请求不能按文件中定义的同一 ID 解析 |
| 示例组合 ID 不同 | 原型 Java 调用 `@cn.edu.whu.ymxiong/FLOW_ADD_ABS`，原型 JSON 定义 `@cn.edu.whu/FLOW_ADD_ABS`；示例存在错误引用 |
| RUN 没返回真实结果 | Java 初始化 `String result = null`；示例只打印结果并吞异常，最后仍注册 null，且 JSON 声明结果非空 |
| 通用结构解释未实现 | 只按元素数量选固定拼接/数学示例，没有执行画布节点或识别场景类型 |
| 全量类型契约未闭合 | 缺 `@/standard`、`@/pages/Model`、FieldVisual 等；依赖/声明也有不一致 |
| 包版本/发布声明不一致 | platform 为 React 19，visual peer 声明 React/ReactDOM 16；visual 发布 files 仅含 dist/types，但类型文件引用 `../src/...` |
| 构建跳过类型错误 | 原型及 RSI 均设置 `typescript.ignoreBuildErrors=true`；构建成功不能证明接口类型正确 |

这些不是本轮 Where 扩展新增的全部问题。RSI 的 RUN ID 与其克隆提交一致；相对原型的这一差异也来自原型后续 `examples` 提交，不能笼统写成 Where 已经修复了它。

## 5. RSI 当前 Where 的完整实际链路

```mermaid
flowchart TD
    UI[当前首页：问题、表格 JSON、知识画布、运行]
    UI --> AD[flowRunWhereFacade]
    AD -->|统一 HTTP API + Where 专用 flowId| API[FlowEngineController]
    API --> SVC[FlowEngineService]
    SVC --> WF[WIKISQL_WHERE_GENERATION]
    WF --> PRE[WHERE_REQUEST_PREPARE]
    PRE --> CHILD[10 个子 Flow 与对应事件]
    CHILD --> MERGE[各阶段 WHERE_REQUEST_MERGE]
    MERGE --> RES[结果 JSON 字符串]
    CHILD -->|4 个主要语义阶段及条件性复核| CLIENT[WhereLlmSkillClient]
    CLIENT -->|HTTP 18086 api/where-prior/skill| WP[独立 where-prior Spring 服务]
    WP --> LLM[模型供应商]
    OLD[保留的旧工作台组件] -->|prepare / parse| WP
    EXP[实验 Python runner] -->|E1 parse| WP
    EXP -->|E2/E3 Where Flow| API
```

### 5.1 当前首页并非文档描述的“恢复后的原入口”

当前 [Login/index.tsx](F:/Agent_LAB/RSI/rsi-data-platform/src/xpages/Login/index.tsx:19) 引入 `flowRunWhereFacade`，加载演示表和默认问题，显示问题输入、表格文本、载入按钮和输出。点击运行时：

```json
{
  "flowId": "@com.horsecoder.common.whuTalent.dataTesting.core/WIKISQL_WHERE_GENERATION",
  "params": {
    "request": "{question, table, structure: 序列化画布, knowledge: 提取后的知识}"
  }
}
```

这与原型 `params.structure → FLOW_RUN` 不同。开发环境还默认直接请求 `http://127.0.0.1:30845/api/engine/flow`，没有沿用原相对路径配置；新增 `NEXT_PUBLIC_WHERE_FLOW_API_URL` 作为专用覆盖项。Controller 为此加了 localhost:3000 CORS。

`WherePriorWorkbench` 组件本身没有挂载，但首页从同文件导入 `wherePriorDemoTable`。旧工作台中的 prepare/parse 操作不等于当前首页的操作。`WhereKnowledgeNode` 也未作为当前画布的渲染组件使用；当前仍是基座 StandardModelEntity/StandardModelLink。

### 5.2 Where 内部流程

十个子 Flow 的 JSON `reference` 与有效 Java `@Flow` 事件均能解析，路由端点均有效。

| 顺序 | 子 Flow / 事件 | 当前执行依赖 |
| --- | --- | --- |
| 1 | WHERE_CONDITION_EXTRACT | 外置 `/skill`，并校验问题中的字面值跨度 |
| 2 | WHERE_MULTI_CONDITION_EXTRACT | 本地逻辑；保留条件身份与顺序 |
| 3 | WHERE_COMPLETENESS_CHECK | 本地覆盖检查；不确定或零条件时可能外置复核 |
| 4 | WHERE_COLUMN_MATCH | 外置 `/skill` |
| 5 | WHERE_OPERATOR_RECOGNIZE | 外置 `/skill`，辅以本地运算符检查/回退 |
| 6 | WHERE_VALUE_EXTRACT | 外置 `/skill` |
| 7 | WHERE_SCHEMA_VALUE_MATCH | 本地 grounding；候选冲突时可能外置复核 |
| 8 | WHERE_VALUE_NORMALIZE | 本地类型与数值标准化 |
| 9 | WHERE_CONDITION_VALIDATE | 本地校验 |
| 10 | WHERE_CONDITION_ASSEMBLE | 本地组装标准 WikiSQL conds，含扩展比较符等价转换 |

PREPARE 建立上下文与阶段索引；每个子 Flow 后面都有 MERGE 事件，检查顺序、跨度和状态，并传递 request、halt、result。其实现固定引用 `WIKISQL_WHERE_GENERATION` 作用域和固定 STAGES 数组，因此它是 Where 组合流程自己的上下文实现，不是通用画布运行器。

WhereLlmSkillClient 默认访问 `18086/api/where-prior/skill`，可由 `WHERE_PRIOR_SKILL_URL` 改写。外置服务再读取服务器端模型配置，并要求 `WHERE_PRIOR_ALLOW_LLM=true`。基座部署本身没有声明或启动这个第二服务。

### 5.3 实验消费者也固化了双服务依赖

`dataset/WikiSQL_Where/experiment/run_ablation.py` 的 E1 直接调用独立 `/parse`；E2/E3 调用基座 Where Flow。回归 runner 复用这套请求与评估逻辑。它们不是通过当前浏览器首页运行。

[build_request](F:/Agent_LAB/dataset/WikiSQL_Where/experiment/run_ablation.py:224) 主动给表复制了 `headers = header`，E2 主动创建空 `knowledgeContext`，E3 提交 structure 与 knowledge。这说明实验客户端适配了专用服务的输入要求；实验跑通不能反证基座原生输入契约已统一。

已有日志确实存在正式 `AppStarter` 的启动记录（例如 `formal-core.out.log:61`），不能说此前全部验证都绕过了正式启动器。但同一日志也记录了 `FLOW_CODE_ADD` 找不到。一次 Where 实验成功不能代替其他注册流程的可执行性检查。

## 6. 发现的问题与严重程度

P1 表示工程整合或调用契约的实质阻断；P2 表示复用、验证或维护方面的明确偏差。本报告不提出具体改动/合并顺序。

### F1 — P1：运行时存在未纳入基座生命周期的必需服务

`where-prior/pom.xml` 自己继承 Spring Boot parent，没有依赖基座模块；根 POM 没有这个 module。`WherePriorApplication` 扫描独立包，配置固定监听本机 18086。基座 Where 事件却通过 HTTP 强依赖它。

结果是：按基座原来的父工程构建、启动、测试，不能获得 Where 的完整执行能力；4 个主要语义阶段及部分复核依赖另行构建、配置、启动的服务。把目录放在基座仓库内不等于加入了基座工程依赖图。

证据：[客户端](F:/Agent_LAB/RSI/rsi-data-spring-boot/core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skill/Where/WhereLlmSkillClient.java:203)、[独立 POM](F:/Agent_LAB/RSI/rsi-data-spring-boot/where-prior/pom.xml)、[独立启动器](F:/Agent_LAB/RSI/rsi-data-spring-boot/where-prior/src/main/java/com/horsecoder/agentlab/whereprior/WherePriorApplication.java)。

### F2 — P1：首页特化绕过仍为空的通用运行逻辑

原型以 structure 为输入的 RUN 入口在 RSI 中仍存在，但 [FlowCodeRun](F:/Agent_LAB/RSI/rsi-data-spring-boot/core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Run/code/FlowCodeRun.java:27) 没有业务执行，只注册 null。离线直接调用已复现此行为。

首页则硬编码 Where flowId 和 Where 请求体，没有按画布内容选择知识/能力/组合流程。这样得到一个能调用 Where 的专用页面，却没有实现“基座可承载多个场景，Where 是其中之一”。

这里必须划清边界：基座 `/api/engine/flow` 本来就支持任意已注册 flowId，因此直接调用 Where ID 本身是合法用法。问题在于它替换了首页通用交互、未补齐 structure 到场景执行的适配，并与独立服务共同形成唯一可用的专用路径。原型尚未定义完整通用调度算法，不能假称已有一个完整接口可直接照搬。

### F3 — P1：表头输入契约在两个后端之间不一致

WhereRequestMerge 接受 `table.header`；对 `headers` 输入会补出 `header`，反向不会补。Where 原子支持代码也使用 `header`。外置 [validateAndPrepare](F:/Agent_LAB/RSI/rsi-data-spring-boot/where-prior/src/main/java/com/horsecoder/agentlab/whereprior/WherePriorController.java:244) 只接受 `headers`。

离线探针使用同一份从当前源码编译的代码复现：`header` 请求通过组合 PREPARE，交给外置 `skill()` 返回 422 `INVALID_INPUT`。没有发起任何网络或模型调用。

当前首页示例和实验 runner 恰好提供 `headers` 或双字段，所以这一问题不是“当前示例必然失败”，而是基座原生/独立技能调用者使用已接受的 header 契约时会跨层失败。

### F4 — P1：通用技能与示例链路没有被完整带回 RSI

原型 11 个技能及其 11 份 Flow 在 RSI 缺失。这来自后端落后一个 `examples` 提交，不能直接归因于本地删除。

RSI 现有替代文件还存在三个确定的悬空引用：

| 现有 Flow | 依赖 | 问题 |
| --- | --- | --- |
| `@cn.edu.whu.ymxiong/FLOW_ADD_ABS` | `@cn.edu.whu.ymxiong/FLOW_ADD` | 没有该 ID 的 Flow；现有加法 JSON 是 `@cn.edu.whu/FLOW_ADD` |
| 同上 | `@cn.edu.whu/FLOW_ABS` | RSI 没有此技能 Flow |
| `@cn.edu.whu/FLOW_ADD` | `FLOW_CODE_ADD` | 替代 Java 文件整份处于块注释中，没有有效事件注册 |

源码依据：[组合 JSON](F:/Agent_LAB/RSI/rsi-data-spring-boot/core-flow/src/main/resources/flow/Orchestration/flow-add-abs.json:19)、[被注释的加法类](F:/Agent_LAB/RSI/rsi-data-spring-boot/core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skill/Code/FlowCodeAdd.java:1)。检查器先剥除 Java 注释，再提取 `@Flow`，没有把注释里的注解误计为可执行注册。

这足以判定“原型通用能力未完整保留/同步”，但不据此断言全应用必然无法启动。历史日志已出现该事件缺失的运行错误。

### F5 — P1：通用执行服务反向耦合 Where，并改变异常语义

原型 FlowEngineService 是按 flowId 执行的通用服务。RSI 增加了对 `WhereRequestMerge` 的直接 import，以及仅当 flowId 等于 Where 总流程时的专用 catch，将异常转为一个含 `FLOW_ERROR` 的 result 字符串，再由 Controller 按成功 API 包装返回。

后果：公共执行层依赖具体实验类型；同类异常在普通 Flow 与 Where Flow 中具有不同的返回/抛出语义。客户端若只看 StandardResponse.result 就无法识别 Where 业务失败。既有实验 runner 会继续解码内部状态，但通用调用者没有相同保证。Where 特化 catch 也会使原本基于异常的事务回滚路径不同；当前未发现 Where 数据库写入，因此这里不声称已经造成数据不一致。

同一文件中的 params 空值保护、finally 释放引擎和清理执行器属于有价值的通用健壮性改进，应与 Where 专用错误包装分开评价。证据：[FlowEngineService](F:/Agent_LAB/RSI/rsi-data-spring-boot/core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/FlowEngineService.java:24)。

### F6 — P2：所谓独立原子技能还要求未在 Flow 参数中体现的上下文

Flow JSON 仅声明一个 String request；WhereSkillSupport 注释的请求结构为 question、table、conditions，但实际注册的条件提取/列匹配/运算符/取值事件执行 `run()` 时要求 `knowledgeContext`，并依赖外置服务。直接调用静态 `apply()` 的规则探针不等于运行注册事件 `run()`。

离线探针复现：只按注释提供 question、table 的独立条件提取，立即报 `knowledgeContext is required for WHERE_CONDITION_EXTRACT`。这不表示任意 JSON 字符串必须被接受，而是说明实际可调用契约没有在 Flow 的公开参数/现有注释中表达完整，不能把静态函数测试称为完整原子能力验收。

### F7 — P2：字段级值别名在跨层转换时丢失字段约束

前端声明 `valueAliases: [{column, alias, canonical}]`，知识节点也保留字段归属；PREPARE 却将其转换为 `{alias: canonical}`，丢弃 column，相同 alias 在不同字段中的声明会相互覆盖。

离线对两个真实存在的列设置 `local → A` 和 `local → B` 后，PREPARE 输出仅为 `{"local":"B"}`。后续 grounding 按全表别名处理，不能保持前端的字段级含义。证据：[WhereRequestMerge](F:/Agent_LAB/RSI/rsi-data-spring-boot/core-flow/src/main/java/com/horsecoder/common/whuTalent/core/flow/Skill/Where/WhereRequestMerge.java:44)、[前端类型](F:/Agent_LAB/RSI/rsi-data-platform/src/xpages/Login/test/wikisql_where_knowledge.tsx:38)。

### F8 — P2：变更记录和验收脚本已不描述当前源码

`WHERE_PRIOR_BASE_CHANGELOG.md` 仍声称后端基座“无”修改、首页恢复原 flowRun；实际已修改 FlowEngineService、FlowEngineController 和前端 Run 适配器。

独立服务 README 仍说当前首页只有按钮和知识图，而当前页面存在问题、表格和输出。浏览器烟测断言恰好一个运行按钮且不点击运行，当前源码另有“载入表格”按钮。API 烟测只访问独立 prepare/parse，现有 5 个 Controller 测试也没有覆盖新加 `/skill` 与完整基座回归。

因此历史最小验证记录只能作为对应版本的实验材料，不能作为当前三项目接口已经验收的证据。此结论不否认历史单次真实模型结果，也不等于判定现有所有实验数据无效。

## 7. 可以保留的已有整合基础

以下部分与基座扩展方向一致，不应一概认定为无用代码：

- Where 的 10 个子 Flow、1 个总 Flow 和 12 个事件注册引用在源码层面闭合，组合方式符合引擎的事件/子流程模型。
- 新版知识 fixture 确实填充了基座节点渲染所需的 model/component/fields，24 个节点、26 条连线可提取为 14 个 atoms 和 10 个 patterns；不是完全脱离 visual 接口另画一套组件。
- Where API 外层使用原 StandardResponse 适配，内部 result 仍是 JSON 字符串，基本类型与原 FlowRunResults 一致。
- 来源/作用域校验、条件身份传递、阶段状态、grounding、结果校验等有明确实现，可以在接口归属明确之后评价复用。
- 引擎 finally 释放与线程执行器清理具有通用价值；Where 特例与此应分别审查。

但原型标准组件的部分类型、事件和模型操作仍是脚手架；当前 fixture 的 pendant 回调为空，toolbar 为空。画布可显示、拖动不等于已经完成知识编辑、通用编排或完整结果回写。

## 8. 为什么会形成独立 Where 链路

现有 README 和变更记录明确选择了“独立于原业务 Bean”“不加入父 POM”“最小链路验证”“单独回档”的组织方式。能从证据还原的原因是：此前实现优先追求隔离原有业务环境、快速证明知识注入与模型调用，在独立服务中完成了语义处理；随后增加 Flow 包装，把部分调用接回统一入口。

错误在于把**实验验证的隔离方式当成最终工程边界**，并把“有 Flow 注册、能经过统一 HTTP 入口”当成“依赖和接口已全部回归基座”。后续的统一入口包装没有消除外置进程、专用 schema、首页硬编码、公共服务对 Where 的反向依赖，也没有同步原型通用能力。

用户本次明确的归属要求，与原型所体现的可扩展方向一致：Where 的业务语义应属于基座承载的一个场景；知识输入、技能、组合流程和模型访问必须沿基座边界解释和声明。现有原型尚未实现通用结构调度，所以不能通过原样恢复几个文件就宣称完成这一目标。具体接口取舍、修改与合并顺序留待你安排。

## 9. 本轮验证与限制

| 本轮检查 | 结果 | 解释 |
| --- | --- | --- |
| 六项目文件内容与 Git 基线 | 已完成 | 记录了逐文件 SHA-256 和 Git 状态 |
| 两套后端所有 Flow JSON 解析、路由端点和源码事件引用 | 已完成 | 原型 JSON 引用 0 悬空；RSI 3 个悬空，均在通用数学示例链路 |
| Flow 子结果重命名机制 | 已核对本地依赖字节码 | 允许 result → num/stageResult，未误报 |
| RSI 前端全量 tsc | 失败：85 项诊断，25 个报错文件 | 报错文件全部与原型同内容；没有宣称整个项目类型通过 |
| 当前 core-flow 全部 Java 源码及外置 Controller 的隔离 javac | 通过 | 使用本机缓存依赖，输出在审查目录；不等于完整 Maven reactor 打包 |
| Java 契约探针 | 已复现 | RUN 空结果、header/headers 422、隐藏 knowledgeContext 前提、别名字段信息丢失 |
| 知识图离线提取 | 通过 | 24 节点、26 连线，Standard renderer 数据存在；知识边不是执行路由 |
| 服务启动、数据库/注册中心连通、浏览器点击、LLM 真实生成 | 本轮未执行 | 不将历史日志或既有构建产物当作当前全链路新验证 |
| 代码修改、提交、合并、依赖安装、实验重跑 | 未执行 | 本轮按要求停留于审查 |

复核材料：

- [机器可读比较与 Flow 定义](F:/Agent_LAB/audit/2026-11-28/audit-evidence.json)
- [前端类型检查完整输出](F:/Agent_LAB/audit/2026-11-28/typescript-check.txt)
- [离线契约探针输出](F:/Agent_LAB/audit/2026-11-28/contract-probe.txt)
- [知识图提取结果](F:/Agent_LAB/audit/2026-11-28/knowledge-probe.json)
- [只读审查脚本](F:/Agent_LAB/audit/2026-11-28/scaffold-audit.cjs)
- [审查后项目文件未变更核对](F:/Agent_LAB/audit/2026-11-28/source-integrity-after.json)

此报告确认的是工程结构、接口与依赖的现状，不是最终合并方案，也不是 Where 模型质量或准确率的重新评估。
