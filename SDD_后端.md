# 后端软件设计说明（SDD）

本文适用于采用相同低代码生成结构的后端项目，说明模块职责、流程契约与 FlowCode 补全约定。模块示例取自 `com-horsecoder-platform-mall-dialogue`。

核心约束：业务实现默认只补在 FlowCode 中。其他模块和文件用于理解流程契约、类型、字段、服务能力和既有行为；除非需求明确要求修改流程契约，否则不要改 JSON、模型、Service、DAO、Controller、配置或生成代码。

受控例外：如果需求涉及新增整个流程、调整流程节点、修改节点入参、出参或类型，可以修改流程 JSON，但必须同步修改对应 FlowCode，并严格对齐低代码平台现有生成格式。流程 JSON 一旦变更，不能只停留在本地代码，还必须通过低代码平台 API 更新平台侧流程 JSON；未实际调用成功时，需要在交付说明中明确标记“待调用低代码平台 API 同步 JSON”。

## 前置上下文：master 模板持续合并

低代码平台持续向各项目的 `master` 分支推送最新模板代码、流程 JSON、模型、Service、DAO、Facade、Controller、公共转换和请求流程等生成物。开发新需求时，当前开发分支会持续合并 `master`，再基于最新模板进行 FlowCode 补全。

补 FlowCode 前必须查看当前开发分支最近从 `master` 合入的记录。最近一次或几次从 `master` 合并进来的文件，通常代表低代码平台对需求、字段、流程契约和模块能力的最新迭代。

重点关注：

1. 最近合并新增或修改的流程 JSON，可能定义了本次要补全的新流程、新节点、入参和出参。
2. 最近合并新增或修改的 FlowCode，可能是待补全节点，也可能是相似节点的最新模板写法。
3. 最近合并新增或修改的实体、FilterMapper、Service、DAO、Facade、Controller，可能说明低代码平台新增了字段、查询能力或外部接口。
4. 最近合并新增或修改的 `_convert`、`_request` 公共流程，可能提供了可复用的转换或 CRUD 请求能力。
5. 最近合并新增的 SQL、测试数据或配置，只用于理解新模型和数据结构；默认不要为了补 FlowCode 去修改它们。
6. 最近合并生成的 JSON 格式、字段顺序、命名方式、节点结构和 FlowCode 方法签名，是后续手动修改流程契约时必须对齐的格式基准。

建议先查看：

```bash
git log --merges --date=short --pretty=format:'%h %ad %s' -n 10
git show --name-status --pretty=format:'%h %ad %s' --date=short --first-parent <merge_commit>
```

如果最近合并记录中出现与当前需求同名、同实体、同流程或同接口的文件，应优先读取这些文件。它们比更早的相似代码更能反映当前需求的持续迭代结果。

## 工作顺序

补 FlowCode 前按这个顺序读代码：

1. 看最近合并记录：确认 `master` 新合入了哪些流程、模型、服务和接口。
2. 读与当前需求相关的合并文件：优先看最近合入的同名流程、同实体、同接口和同业务域文件。
3. 读当前流程 JSON：确认流程 `id/name`、入参、出参、节点、路由。
4. 找当前节点：确认节点 `reference` 对应哪个 `@Flow` 方法。
5. 看上游和下游：多节点流程要确认当前节点能拿到什么、必须产出什么。
6. 看出参模型：确认字段类型和字段语义。
7. 看实体模型和 FilterMapper：确认字段来源、可查条件、排序和分页能力。
8. 看 Service：确认已有查询、写入、批量、详情组装能力。
9. 看相似 FlowCode、ExtendsService、Controller 或 FacadeImpl：参考既有语义，优先参考最近由 `master` 合入的版本。
10. 判断需求是否涉及流程、节点、入参、出参或类型变更。普通业务实现只修改 FlowCode。需求明确改变流程契约时，同步调整流程 JSON 和对应 FlowCode。

默认情况下最后只改 FlowCode。只有需求明确要求流程契约变化时，才允许改 JSON 并同步 FlowCode。

## 模块能力

下文用 `<模块前缀>` 表示各项目在根 `pom.xml` 中声明的模块名前缀。处理业务流程请求时，Web 提供入口，Flow 按 JSON 中的节点和路由执行业务，Core 提供实体与 Service，DAL 负责映射查询条件和访问数据库。

| 模块或目录                                                 | 对补 FlowCode 的帮助                                   | 使用方式                                           |
| ---------------------------------------------------------- | ------------------------------------------------------ | -------------------------------------------------- |
| 根 `pom.xml`                                             | 模块列表、依赖管理                                     | 只读，判断模块关系                                 |
| `<模块前缀>-flow`                                        | 流程 JSON、业务 FlowCode、节点私有模型、业务辅助类     | 主要补代码位置                                     |
| `<模块前缀>-flow/src/main/resources/flow`                | 入口流程和业务流程的入参、出参、节点与路由             | 必读；流程契约变更时同步对应 FlowCode 和平台       |
| `<模块前缀>-flow/src/main/java/**/flow/<FlowName>/code`  | 业务节点实现                                           | 只在这里补业务代码                                 |
| `<模块前缀>-flow/src/main/java/**/flow/<FlowName>/model` | 节点内部模型                                           | 只读，确认节点私有类型                             |
| `<模块前缀>-flow-domain`                                 | 供第三方服务依赖的 Java Facade 接口和对外流程 DTO       | 模块仅存放 Java 调用契约，流程 JSON 统一放在 Flow 模块 |
| `<模块前缀>-flow-common`                                 | 公共 `_convert`、`_request` 流程和转换服务         | 只读参考，可复用转换思路                           |
| `<模块前缀>-core`                                        | 实体模型、FilterMapper、Service、核心业务服务          | FlowCode 可注入调用 service；不要改 core           |
| `<模块前缀>-core/src/main/java/**/model/sys`             | 实体字段、Mapper、FilterMapper                         | 必读字段和可过滤条件                               |
| `<模块前缀>-core/src/main/java/**/service/sys`           | CRUD、批量查询、detail/simple map、group/count 方法    | 优先调用这些服务                                   |
| `<模块前缀>-dal`                                         | DO、DAO、Filter 到 SQL 条件的映射                      | 只读，用来确认 filter、排序、分页如何生效          |
| `<模块前缀>-domain`                                      | 对外 Facade、Request、TO 类型                          | 只读，确认外部 DTO 字段                            |
| `<模块前缀>-web`                                         | Controller、FacadeImpl、扩展接口                       | 只读，参考接口语义和既有扩展行为                   |
| `<模块前缀>-starter`                                     | 启动配置、应用入口                                     | 不用于补 FlowCode                                  |
| `<模块前缀>-test`                                        | 测试用例和测试上下文                                   | 只读参考，必要时运行验证                           |
| `<模块前缀>-common` / `<模块前缀>-integration`         | 通用能力或外部集成                                     | 有明确调用需求时再读                               |

当前项目尚无第三方服务调用方。工作台通过 Web 模块的 `POST /api/engine/flow` 按流程 ID 调用会话流程。每项会话操作在 `core-flow/src/main/resources/flow/<FlowName>/` 下有一份流程 JSON。例如，`CreateConversation/flow-create-conversation.json` 定义 `FLOW_CREATE_CONVERSATION`，其 `event` 节点的 `reference` 直接匹配 `FlowCodeCreateConversation` 上的 `@Flow` 值。

## 模块示例：com-horsecoder-platform-mall-dialogue

本例的模块前缀是 `dialogue`。DAL、Core、Flow、Web 四个模块共用「获取对话 Schema 列表」场景。请求带入 `imConversationId`，流程先按该值查询对话，再用查到的 `Dialogue.id` 查询对话关联的 Schema。

`FlowEngineController` → `GetDialogueSchemaList` / `FlowCodeGetDialogueSchemaList` → `DialogueService` → `DialogueFilter` / `DialogueDAO` → `sys_dialogue`

### DAL 示例：将 IM 会话 ID 转成数据库条件

`DialogueFilter.initDOQueryFilter` 从过滤 Map 中读取 `imConversationId`，为 `DialogueDOExample.Criteria` 添加 `im_conversation_id = ?` 条件。随后 `DialogueDAO.selectByExample` 通过 MyBatis 查询 `sys_dialogue`，返回 `DialogueDO` 列表。以下是过滤条件的实现片段。

```java
if (filterMap.get("imConversationId") != null) {
    criteria.andImConversationIdEqualTo((String) filterMap.get("imConversationId"));
}
```

[DialogueFilter.java](#dal-dialoguefilter-java) · [DialogueDAO.xml](#dal-dialoguedao-xml)

### Core 示例：通过 Service 查询对话实体

`Dialogue` 的映射声明生成 `DialogueFilterMapper`。调用方设置 `imConversationId` 后，`DialogueService.getListByFilter` 将过滤条件交给 DAL，并通过 `DialogueData.convert` 把查询结果转换成 `List<Dialogue>`。FlowCode 可直接使用这个 Service 方法。

```java
DialogueFilterMapper dialogueFilterMapper = new DialogueFilterMapper();
dialogueFilterMapper.imConversationId = imConversationId;
List<Dialogue> dialogueList = dialogueService.getListByFilter(dialogueFilterMapper);
```

[Dialogue.java](#core-dialogue-java) · [DialogueService.java](#core-dialogueservice-java)

### Flow 示例：组装并注册 Schema 列表

流程 `@com.horsecoder.platform.mall.dialogue/FLOW_GET_DIALOGUE_SCHEMA_LIST` 将必填的 `String imConversationId` 交给节点 `FLOW_NODE_GET_DIALOGUE_SCHEMA_LIST`。节点的 `reference` 与下方的 `@Flow` 值一致，输出为必填的 `List<SchemaEntity> schemaEntityList`。

```java
@Flow("FLOW_CODE_GET_DIALOGUE_SCHEMA_LIST")
public void flowCodeGetDialogueSchemaList(String imConversationId)
```

节点要求恰好查到一条对话，否则触发 `DIALOGUE_ERROR`。随后按对话主键查询 Schema，批量查询关联文件，并按 Schema ID 组装结果。对话无 Schema 时返回空列表。节点通过以下语句注册结果。

```java
FlowEngine.instance().register("schemaEntityList", schemaEntityList);
```

[业务流程 JSON](#flow-getdialogueschemalist-json) · [FlowCodeGetDialogueSchemaList.java](#flow-flowcodegetdialogueschemalist-java)

### Web 示例：从通用 HTTP 入口运行流程

`POST /api/engine/flow` 由 `FlowEngineController.flowEntrance` 处理。对于本例，调用方在 `FlowRequest` 中指定上述流程 ID，并传入 `imConversationId`。控制器将请求交给 `FlowEngineService.runFlowByFlowId`，再用项目统一的成功响应格式返回流程结果。控制器中的调用如下。

```java
return Status.successBuilder()
    .addDataValue(flowEngineService.runFlowByFlowId(request))
    .map();
```

[FlowEngineController.java](#web-flowenginecontroller-java)

### 示例项目的实体关系

| 实体                      | 字段和关系                                                                       |
| ------------------------- | -------------------------------------------------------------------------------- |
| `Dialogue`              | 对话主体。服务内的对话主键为 `id`，关联的 IM 会话 ID 为 `imConversationId`。 |
| `DialogueTask`          | 对话任务，通过 `dialogueId` 归属对话，记录发起人、输入、输出和状态。           |
| `DialogueDataSchema`    | 对话关联的 Schema，通过 `dialogueId` 归属对话。                                |
| `DialogueFile`          | 对话文件，通过 `dialogueId` 归属对话。                                         |
| `DialogueFileSchema`    | Schema 与对话文件之间的关联，连接 `dialogueSchemaId` 和 `dialogueFileId`。   |
| `DialogueDatabase`      | 对话数据库信息，通过 `dialogueDataSchemaId` 关联 Schema。                      |
| `DialogueTaskFile`      | 任务文件，通过 `dialogueTaskId` 归属任务。                                     |
| `DialogueTaskStatusLog` | 任务状态日志，通过 `dialogueTaskId` 归属任务。                                 |

查询关联记录前先确认使用的是本地实体主键还是外部系统 ID。例如，输入为 `imConversationId` 时，先查 `Dialogue`，再以 `Dialogue.id` 匹配 `DialogueDataSchema.dialogueId`。

## 流程契约

代码必须服从流程 JSON。重点检查：

1. `id/name`：确认正在实现的是哪个流程。
2. `params`：确认入参名、类型、`notnull`、`defaultValue`。
3. `results`：确认出参名、类型、`notnull`、`defaultValue`。
4. `nodes`：确认当前代码对应哪个节点，节点 `reference` 是否和 `@Flow` 一致。
5. `routes`：确认节点在流程中的上下文。

同一个流程通常有四类信息必须对齐：

1. 流程 JSON 的 `id/name`。
2. 节点 JSON 的 `reference`。
3. Java 方法上的 `@Flow` 值。
4. Facade 调用业务流程时使用的流程 ID。

## 参数和出参

1. 方法入参名必须和 JSON 节点 `params.name` 一致。
2. 注册出参名必须和 JSON 节点 `results.name` 一致。
3. 出参类型必须和 JSON `results.type` 对齐。
4. `notnull: true` 的参数，不要在代码中写业务默认值来掩盖错误调用。
5. JSON 写了 `defaultValue` 时，先判断它是流程引擎默认值还是业务兜底值；不要在代码里重复写一套不同默认值。
6. 出参变量在逻辑开始时初始化，避免最终注册 `null`。
7. 多节点流程中，节点内部结果也必须注册，供后续节点消费。

示例：

```java
filterMapper.page = page.longValue();
filterMapper.rows = rows;
FlowEngine.instance().register("resultDetail", resultDetail);
```

不要在 `notnull: true` 的场景中写成：

```java
filterMapper.page = page == null ? 1L : page.longValue();
```

## 节点边界

1. 一个 FlowCode 方法通常对应 JSON 中的一个节点。
2. 当前节点只实现自己负责的事情，不把其他节点职责混进来。
3. 多节点流程先看路由顺序，再判断当前节点依赖哪些上游参数、产出哪些下游结果。
4. 上游节点的 `results.name/type` 应与下游节点的 `params.name/type` 对齐。
5. 中间结果只服务流程内部时，不要误当最终出参。
6. 当前节点不要重新计算上游已经产出的数据，除非上游结果不满足当前节点语义。
7. 当前节点不要提前产出下游节点负责组装的最终对象。
8. 有 `TODO：开始流程` 和 `结束流程` 标记时，业务逻辑优先写在这个范围内。

## 实体和服务查找

当 FlowCode 需要查数据、组装字段或写入数据时：

1. 读出参模型，确认每个字段的类型和语义。
2. 在 Core 模块中找到当前业务的主实体和关联实体，核实主键、关联字段和外部系统 ID。如果流程接收外部 ID，先根据映射关系定位本地实体，再用本地关联字段查询所需数据。
3. 找对应 `FilterMapper`，确认支持哪些字段、`xxxIn`、`page`、`rows`、`orderBy`。
4. 找对应 `Service`，优先使用已有方法。
5. 查询结果和预期不一致时，再读 `datafilter`，确认 filter 如何转成数据库条件。
6. 字段含义不明确时，看相似 FlowCode、ExtendsService、Controller 或 FacadeImpl。

不要一开始就改 DAO 或新增 Service。补 FlowCode 的目标是利用已有模块能力完成节点逻辑。

## Service 使用

生成 Service 通常提供：

1. `getByPK(String key)`：按主键取实体。
2. `getSimpleMapByPK(String key)`：按主键取简单 Map。
3. `getDetailMapByPK(String key)`：按主键取带关联详情 Map。
4. `getCountByFilter(FilterMapper mapper)`：按过滤条件计数。
5. `getListByFilter(FilterMapper mapper)`：按过滤条件取实体列表。
6. `getListByRelatedXxx(List<String> ids)`：按某个关联字段批量取实体。
7. `getFilterMapList(FilterMapper mapper)`：过滤后转简单 Map。
8. `getFilterDetailMapList(FilterMapper mapper)`：过滤后转详情 Map。
9. `post/postList`：创建。
10. `update/updateList`：更新已有记录。
11. `put/putList`：存在则更新，不存在则创建。
12. `delete/deleteList`：删除。

选择原则：

1. 已有主键列表时，用 `getListByRelatedId` 或对应 related 方法。
2. 需要复杂条件、分页、排序时，用 `FilterMapper + getListByFilter`。
3. 需要关联详情且 Map 结构符合出参时，可参考 `getFilterDetailMapList`。
4. 需要强类型出参时，优先取实体列表后手动组装强类型对象。
5. 需要写操作时，先确认当前流程节点确实负责写入，再调用 `post/update/put/delete`。

## FilterMapper 使用

1. 先看模型上的 `@MapperExtra` 或生成的 FilterMapper 字段，确认支持哪些条件。
2. `xxxIn` 适合批量查询；传空列表通常会导致空结果，要先判断。
3. `orderBy` 是列表，字段写法要和 datafilter 期望一致。
4. `page > 0` 才会分页；分页语义以 datafilter 实现为准。
5. `rows` 是页大小，不是总量。
6. 时间范围字段通常是 long 时间戳，实体字段通常是 `Date`。
7. JSON 已保证 `notnull` 时，不要给 `page/rows` 再写默认值。

## 查询和组装

1. 先查主数据，再收集关联 ID。
2. 关联数据批量查询，不在循环中逐条查询。
3. 批量查出的关联数据转成 `Map`，按 ID 快速组装结果。
4. 需要去重时，用 `Set` 判断是否已处理，用 `List` 保留后续批量查询顺序。
5. 最新记录、关联名称、状态统计等派生字段，应先明确来源表，再写组装逻辑。
6. 如果已有 detail/simple mapper 或 convert flow 可以稳定表达对象转换，应优先复用。
7. 如果 mapper 返回的是 `Map`，再组装强类型出参时要明确 key 名和类型，不做无约束强转。

示例：

```java
List<String> relatedIdList = new ArrayList<>();
Map<String, RelatedEntity> relatedMap = new HashMap<>();

List<RelatedEntity> relatedList = relatedService.getListByRelatedId(relatedIdList);
for (RelatedEntity related : relatedList) {
    if (related.getId() != null) {
        relatedMap.put(related.getId(), related);
    }
}
```

## 排序和分页

1. 排序依据必须来自需求语义，而不是随手沿用主表更新时间。
2. 需求是“按最新消息排序”时，排序字段应来自最新消息或会话最新活跃时间。
3. 需求是“按创建时间排序”时，排序字段应来自创建时间。
4. 多表组装后排序时，要确认排序发生在最终结果维度，而不是中间表维度。
5. 数据库排序字段和 Java 排序字段应表达同一语义；如果不一致，要保留最终结果排序。
6. 分页应作用在需求定义的结果集合上。若先分页再去重，可能导致返回数量不足或结果漏出当前页。
7. 如果受现有 DAO 能力限制只能先分页再组装，应在审查中明确这是业务实现限制，不是通用方法。

## 引用和依赖

1. 需要的服务通过依赖注入获取，不在业务逻辑中临时找全局单例。
2. 类型优先通过 `import` 引用，不在方法体里堆全限定类名。
3. 同一模型包使用较多时，可以按团队规范使用通配导入；服务类建议显式导入。
4. 对象字段相近时，可以使用项目约定的复制工具，例如 `BeanUtils.copyProperties`。
5. 优先使用当前模块已有 service、mapper、convert 工具；不要绕过现有抽象直接访问底层 DAO。
6. Facade 模型和业务节点私有模型不要混用。模型包名不同但字段相似时，也要以 JSON 类型为准。

依赖方向：

1. 业务 FlowCode 可以依赖 service 和流程模型。
2. Facade FlowCode 通常依赖流程入口服务或 FlowEngineFacade。
3. Flow domain 模型不依赖业务服务。
4. 公共 sys convert/request 流程不依赖具体业务 Flow。

## Facade 流程

项目需要向第三方服务提供 Facade 时，Java 接口和 DTO 放在 Flow Domain 模块，Facade 流程 JSON 放在 Flow 模块。

Facade FlowCode 通常不是业务实现位置。它主要负责：

1. 接收对外参数。
2. 构造流程请求参数 Map。
3. 调用业务流程 ID。
4. 将业务流程返回值按原 key 注册到当前 FlowEngine。

注意：

1. 不在 Facade 中补业务查询。
2. 不改变业务流程出参名。
3. Facade JSON 的 params/results 要和对外模型一致。
4. Facade 调用业务流程时，参数名必须和业务流程 JSON params 对齐。
5. 如果业务流程新增出参，Facade JSON 和 Facade 代码都要同步检查。

## 公共转换和请求流程

`_convert`、`_request` 这类公共流程通常是通用转换或通用 CRUD 封装。

1. 能复用公共转换流程时优先复用，减少手写字段复制。
2. 公共流程只能做通用逻辑，不塞特定业务规则。
3. 请求流程返回的对象或 Map 要按其 JSON 类型使用。
4. 业务 FlowCode 中直接调用 service 更简单时，可以直接调用；但不要和公共流程产生两套不一致的转换规则。
5. 修改公共流程会影响多个业务流程；默认不要改。

## 生成代码边界

1. 有明确 TODO 区间时，业务逻辑优先限制在 TODO 区间。
2. 只为当前 FlowCode 必要逻辑新增 import 和注入字段。
3. 不重排生成代码的注释、类名、方法名、Flow ID。
4. 不把 unrelated formatting 混进业务补充。
5. 流程契约变更涉及 JSON、模型、Facade 或业务 FlowCode 时，逐项检查流程 ID、节点引用和出入参是否对齐。
6. 最近从 `master` 合入的生成物默认视为低代码平台最新输出，不要为了适配旧代码习惯随意回改。
7. 如果最近合并的模板代码和当前分支已有手写逻辑冲突，先判断是需求迭代导致的契约变化，还是普通实现差异；不要直接覆盖已有业务补充。
8. 手动修改 JSON 时，不做无关字段重排、格式化、空白调整或命名风格调整；只改需求所需的流程契约内容。
9. JSON 变更后必须同步检查对应 FlowCode、模型类型和平台侧流程 JSON 是否一致。

## 方法问题和业务问题

方法问题通常必须修正：

1. 没读流程 JSON，导致参数名、出参名或节点引用不一致。
2. 忽略 `notnull`、类型、节点上下文等流程契约。
3. 在循环中查数据库，造成明显性能问题。
4. 排序字段和需求语义不一致。
5. 出参可能注册为 `null`。
6. 把 Facade、业务节点、公共转换的职责混在一起。
7. 关联字段来源错误，字段名相似但语义不一致。

业务问题需要结合需求判断：

1. 是否要补 unread count。
2. 是否要过滤某些状态。
3. 是否要返回更多关联对象。
4. 是否要调整分页定义。
5. 是否需要新增 DAO 能力支持复杂查询。

代码补充时先解决方法问题；业务问题不确定时，标出来并向需求方确认。

## 检查清单

提交前至少检查：

1. 已查看最近从 `master` 合入的相关文件，确认当前实现基于最新模板和流程契约。
2. `@Flow` 的值和 JSON 节点 `reference` 一致。
3. 方法入参和 JSON 节点入参一致。
4. 注册出参和 JSON 节点出参一致。
5. `notnull` 契约没有被无意义默认值掩盖。
6. 多节点流程的上游结果和下游参数名称、类型一致。
7. Facade 流程和业务流程的 ID、参数、结果同步。
8. 新增或修改的模型类型和 JSON `type` 完全一致。
9. 查询没有明显 N+1。
10. 排序字段符合需求语义。
11. 出参对象字段来源清楚，关联字段不是误用主表字段。
12. 只修改当前任务需要的 FlowCode，未碰 unrelated 配置和生成物。
13. 如果修改了流程 JSON，已严格对齐低代码平台生成格式，没有无关重排或格式化。
14. 如果修改了流程 JSON，已同步修改对应 FlowCode 方法入参、注册出参、类型和 `@Flow`。
15. 如果修改了流程 JSON，已调用低代码平台 API 更新平台侧 JSON；未实际调用成功时，交付说明已明确标记“待调用低代码平台 API 同步 JSON”。
16. `git diff --check` 无行尾空格等格式问题。

## 附录：示例源码与流程 JSON

本附录收录正文示例所引用的完整文件。原文件路径用于标识示例来源，迁移本 SDD 时可直接复制整个 Markdown 文件。

### DAL DialogueFilter Java

原文件路径为 `dialogue-dal/src/main/java/com/horsecoder/platform/dialogue/datafilter/sys/DialogueFilter.java`。

```java
package com.horsecoder.platform.dialogue.datafilter.sys;

import com.google.common.base.CaseFormat;
import com.horsecoder.platform.dialogue.dataobject.sys.DialogueDOExample;
import java.lang.Integer;
import java.lang.Long;
import java.lang.Object;
import java.lang.String;
import java.util.Date;
import java.util.List;
import java.util.Map;

/**
 * Author: horsecoder
 * Email: eamon@horsecoder.com
 */
public class DialogueFilter {
  public static DialogueDOExample initDOQueryFilter(Map<String, Object> filterMap) {
    DialogueDOExample example = new DialogueDOExample();
    if (filterMap.get("orderBy") != null) {
      List orderBy = (List) filterMap.get("orderBy");
      example.setOrderByClause(CaseFormat.LOWER_CAMEL.to(CaseFormat.LOWER_UNDERSCORE, String.join(",", orderBy)));
    }
    else {
      example.setOrderByClause("gmt_create desc");
    }
    Long page = 0L;
    Integer rows = 0;
    if (filterMap.get("page") != null && filterMap.get("rows") != null) {
      page = (Long) filterMap.get("page");
      rows = (Integer) filterMap.get("rows");
    }
    if (page > 0) {
      Long offset = (page - 1L) * rows;
      example.setLimit(rows);
      example.setOffset(offset);
    }
    DialogueDOExample.Criteria criteria = example.createCriteria();
    if (filterMap.get("id") != null) criteria.andIdEqualTo((String) filterMap.get("id"));
    if (filterMap.get("nameLike") != null) criteria.andNameLike("%" + (String) filterMap.get("nameLike") + "%");
    if (filterMap.get("creatorId") != null) criteria.andCreatorIdEqualTo((String) filterMap.get("creatorId"));
    if (filterMap.get("creatorIdIn") != null && ((List) filterMap.get("creatorIdIn")).size() == 0) return null;
    else if (filterMap.get("creatorIdIn") != null) criteria.andCreatorIdIn((List) filterMap.get("creatorIdIn"));
    if (filterMap.get("type") != null) criteria.andTypeEqualTo((String) filterMap.get("type"));
    if (filterMap.get("typeIn") != null && ((List) filterMap.get("typeIn")).size() == 0) return null;
    else if (filterMap.get("typeIn") != null) criteria.andTypeIn((List) filterMap.get("typeIn"));
    if (filterMap.get("imConversationId") != null) criteria.andImConversationIdEqualTo((String) filterMap.get("imConversationId"));
    if (filterMap.get("imConversationIdIn") != null && ((List) filterMap.get("imConversationIdIn")).size() == 0) return null;
    else if (filterMap.get("imConversationIdIn") != null) criteria.andImConversationIdIn((List) filterMap.get("imConversationIdIn"));
    if (filterMap.get("state") != null) criteria.andStateEqualTo((Integer) filterMap.get("state"));
    if (filterMap.get("stateIn") != null && ((List) filterMap.get("stateIn")).size() == 0) return null;
    else if (filterMap.get("stateIn") != null) criteria.andStateIn((List) filterMap.get("stateIn"));
    if (filterMap.get("gmtUpdateFrom") != null) criteria.andGmtUpdateGreaterThan(new Date((Long) filterMap.get("gmtUpdateFrom")));
    if (filterMap.get("gmtUpdateTo") != null) criteria.andGmtUpdateLessThan(new Date((Long) filterMap.get("gmtUpdateTo")));
    if (filterMap.get("gmtCreateFrom") != null) criteria.andGmtCreateGreaterThan(new Date((Long) filterMap.get("gmtCreateFrom")));
    if (filterMap.get("gmtCreateTo") != null) criteria.andGmtCreateLessThan(new Date((Long) filterMap.get("gmtCreateTo")));
    return example;
  }
}
```

### DAL DialogueDAO XML

原文件路径为 `dialogue-dal/src/main/resources/mapper/sys/DialogueDAO.xml`。

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN" "http://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.horsecoder.platform.dialogue.datainterface.sys.DialogueDAO">
  <resultMap id="BaseResultMap" type="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDO">
    <id column="id" jdbcType="VARCHAR" property="id" />
    <result column="name" jdbcType="VARCHAR" property="name" />
    <result column="creator_id" jdbcType="VARCHAR" property="creatorId" />
    <result column="type" jdbcType="VARCHAR" property="type" />
    <result column="im_conversation_id" jdbcType="VARCHAR" property="imConversationId" />
    <result column="state" jdbcType="INTEGER" property="state" />
    <result column="gmt_update" jdbcType="TIMESTAMP" property="gmtUpdate" />
    <result column="gmt_create" jdbcType="TIMESTAMP" property="gmtCreate" />
  </resultMap>
  <sql id="Example_Where_Clause">
    <where>
      <foreach collection="oredCriteria" item="criteria" separator="or">
        <if test="criteria.valid">
          <trim prefix="(" prefixOverrides="and" suffix=")">
            <foreach collection="criteria.criteria" item="criterion">
              <choose>
                <when test="criterion.noValue">
                  and ${criterion.condition}
                </when>
                <when test="criterion.singleValue">
                  and ${criterion.condition} #{criterion.value}
                </when>
                <when test="criterion.betweenValue">
                  and ${criterion.condition} #{criterion.value} and #{criterion.secondValue}
                </when>
                <when test="criterion.listValue">
                  and ${criterion.condition}
                  <foreach close=")" collection="criterion.value" item="listItem" open="(" separator=",">
                    #{listItem}
                  </foreach>
                </when>
              </choose>
            </foreach>
          </trim>
        </if>
      </foreach>
    </where>
  </sql>
  <sql id="Update_By_Example_Where_Clause">
    <where>
      <foreach collection="example.oredCriteria" item="criteria" separator="or">
        <if test="criteria.valid">
          <trim prefix="(" prefixOverrides="and" suffix=")">
            <foreach collection="criteria.criteria" item="criterion">
              <choose>
                <when test="criterion.noValue">
                  and ${criterion.condition}
                </when>
                <when test="criterion.singleValue">
                  and ${criterion.condition} #{criterion.value}
                </when>
                <when test="criterion.betweenValue">
                  and ${criterion.condition} #{criterion.value} and #{criterion.secondValue}
                </when>
                <when test="criterion.listValue">
                  and ${criterion.condition}
                  <foreach close=")" collection="criterion.value" item="listItem" open="(" separator=",">
                    #{listItem}
                  </foreach>
                </when>
              </choose>
            </foreach>
          </trim>
        </if>
      </foreach>
    </where>
  </sql>
  <sql id="Base_Column_List">
    id, `name`, creator_id, `type`, im_conversation_id, `state`, gmt_update, gmt_create
  </sql>
  <select id="selectByExample" parameterType="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDOExample" resultMap="BaseResultMap">
    select
    <if test="distinct">
      distinct
    </if>
    <include refid="Base_Column_List" />
    from sys_dialogue
    <if test="_parameter != null">
      <include refid="Example_Where_Clause" />
    </if>
    <if test="orderByClause != null">
      order by ${orderByClause}
    </if>
    <if test="limit != null">
      <if test="offset != null">
        limit ${offset}, ${limit}
      </if>
      <if test="offset == null">
        limit ${limit}
      </if>
    </if>
    <if test="forUpdate != null and forUpdate == true">
      for update
    </if>
  </select>
  <select id="selectByPrimaryKey" parameterType="java.lang.String" resultMap="BaseResultMap">
    select 
    <include refid="Base_Column_List" />
    from sys_dialogue
    where id = #{id,jdbcType=VARCHAR}
  </select>
  <delete id="deleteByPrimaryKey" parameterType="java.lang.String">
    delete from sys_dialogue
    where id = #{id,jdbcType=VARCHAR}
  </delete>
  <delete id="deleteByExample" parameterType="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDOExample">
    delete from sys_dialogue
    <if test="_parameter != null">
      <include refid="Example_Where_Clause" />
    </if>
  </delete>
  <insert id="insert" parameterType="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDO">
    insert into sys_dialogue (id, `name`, creator_id, 
      `type`, im_conversation_id, `state`, 
      gmt_update, gmt_create)
    values (#{id,jdbcType=VARCHAR}, #{name,jdbcType=VARCHAR}, #{creatorId,jdbcType=VARCHAR}, 
      #{type,jdbcType=VARCHAR}, #{imConversationId,jdbcType=VARCHAR}, #{state,jdbcType=INTEGER}, 
      #{gmtUpdate,jdbcType=TIMESTAMP}, #{gmtCreate,jdbcType=TIMESTAMP})
  </insert>
  <insert id="insertSelective" parameterType="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDO">
    insert into sys_dialogue
    <trim prefix="(" suffix=")" suffixOverrides=",">
      <if test="id != null">
        id,
      </if>
      <if test="name != null">
        `name`,
      </if>
      <if test="creatorId != null">
        creator_id,
      </if>
      <if test="type != null">
        `type`,
      </if>
      <if test="imConversationId != null">
        im_conversation_id,
      </if>
      <if test="state != null">
        `state`,
      </if>
      <if test="gmtUpdate != null">
        gmt_update,
      </if>
      <if test="gmtCreate != null">
        gmt_create,
      </if>
    </trim>
    <trim prefix="values (" suffix=")" suffixOverrides=",">
      <if test="id != null">
        #{id,jdbcType=VARCHAR},
      </if>
      <if test="name != null">
        #{name,jdbcType=VARCHAR},
      </if>
      <if test="creatorId != null">
        #{creatorId,jdbcType=VARCHAR},
      </if>
      <if test="type != null">
        #{type,jdbcType=VARCHAR},
      </if>
      <if test="imConversationId != null">
        #{imConversationId,jdbcType=VARCHAR},
      </if>
      <if test="state != null">
        #{state,jdbcType=INTEGER},
      </if>
      <if test="gmtUpdate != null">
        #{gmtUpdate,jdbcType=TIMESTAMP},
      </if>
      <if test="gmtCreate != null">
        #{gmtCreate,jdbcType=TIMESTAMP},
      </if>
    </trim>
  </insert>
  <select id="countByExample" parameterType="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDOExample" resultType="java.lang.Long">
    select count(*) from sys_dialogue
    <if test="_parameter != null">
      <include refid="Example_Where_Clause" />
    </if>
  </select>
  <update id="updateByExampleSelective" parameterType="map">
    update sys_dialogue
    <set>
      <if test="record.id != null">
        id = #{record.id,jdbcType=VARCHAR},
      </if>
      <if test="record.name != null">
        `name` = #{record.name,jdbcType=VARCHAR},
      </if>
      <if test="record.creatorId != null">
        creator_id = #{record.creatorId,jdbcType=VARCHAR},
      </if>
      <if test="record.type != null">
        `type` = #{record.type,jdbcType=VARCHAR},
      </if>
      <if test="record.imConversationId != null">
        im_conversation_id = #{record.imConversationId,jdbcType=VARCHAR},
      </if>
      <if test="record.state != null">
        `state` = #{record.state,jdbcType=INTEGER},
      </if>
      <if test="record.gmtUpdate != null">
        gmt_update = #{record.gmtUpdate,jdbcType=TIMESTAMP},
      </if>
      <if test="record.gmtCreate != null">
        gmt_create = #{record.gmtCreate,jdbcType=TIMESTAMP},
      </if>
    </set>
    <if test="_parameter != null">
      <include refid="Update_By_Example_Where_Clause" />
    </if>
  </update>
  <update id="updateByExample" parameterType="map">
    update sys_dialogue
    set id = #{record.id,jdbcType=VARCHAR},
      `name` = #{record.name,jdbcType=VARCHAR},
      creator_id = #{record.creatorId,jdbcType=VARCHAR},
      `type` = #{record.type,jdbcType=VARCHAR},
      im_conversation_id = #{record.imConversationId,jdbcType=VARCHAR},
      `state` = #{record.state,jdbcType=INTEGER},
      gmt_update = #{record.gmtUpdate,jdbcType=TIMESTAMP},
      gmt_create = #{record.gmtCreate,jdbcType=TIMESTAMP}
    <if test="_parameter != null">
      <include refid="Update_By_Example_Where_Clause" />
    </if>
  </update>
  <update id="updateByPrimaryKeySelective" parameterType="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDO">
    update sys_dialogue
    <set>
      <if test="name != null">
        `name` = #{name,jdbcType=VARCHAR},
      </if>
      <if test="creatorId != null">
        creator_id = #{creatorId,jdbcType=VARCHAR},
      </if>
      <if test="type != null">
        `type` = #{type,jdbcType=VARCHAR},
      </if>
      <if test="imConversationId != null">
        im_conversation_id = #{imConversationId,jdbcType=VARCHAR},
      </if>
      <if test="state != null">
        `state` = #{state,jdbcType=INTEGER},
      </if>
      <if test="gmtUpdate != null">
        gmt_update = #{gmtUpdate,jdbcType=TIMESTAMP},
      </if>
      <if test="gmtCreate != null">
        gmt_create = #{gmtCreate,jdbcType=TIMESTAMP},
      </if>
    </set>
    where id = #{id,jdbcType=VARCHAR}
  </update>
  <update id="updateByPrimaryKey" parameterType="com.horsecoder.platform.dialogue.dataobject.sys.DialogueDO">
    update sys_dialogue
    set `name` = #{name,jdbcType=VARCHAR},
      creator_id = #{creatorId,jdbcType=VARCHAR},
      `type` = #{type,jdbcType=VARCHAR},
      im_conversation_id = #{imConversationId,jdbcType=VARCHAR},
      `state` = #{state,jdbcType=INTEGER},
      gmt_update = #{gmtUpdate,jdbcType=TIMESTAMP},
      gmt_create = #{gmtCreate,jdbcType=TIMESTAMP}
    where id = #{id,jdbcType=VARCHAR}
  </update>
</mapper>
```

### Core Dialogue Java

原文件路径为 `dialogue-core/src/main/java/com/horsecoder/platform/dialogue/model/sys/Dialogue.java`。

```java
package com.horsecoder.platform.dialogue.model.sys;

import cc.eamon.open.mapping.mapper.Mapper;
import cc.eamon.open.mapping.mapper.MapperConvert;
import cc.eamon.open.mapping.mapper.MapperExtra;
import cc.eamon.open.mapping.mapper.MapperIgnore;
import cc.eamon.open.mapping.mapper.MapperModify;
import com.horsecoder.platform.dialogue.dataobject.sys.DialogueDO;
import com.horsecoder.platform.dialogue.domain.sys.DialogueTO;
import java.lang.Integer;
import java.lang.Long;
import java.lang.String;
import java.util.Date;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.ToString;

/**
 * Author: horsecoder
 * Email: eamon@horsecoder.com
 */
@Setter
@Getter
@ToString
@NoArgsConstructor
@AllArgsConstructor
@Mapper(
    value = {"data","domain","filter","post","update","simple","detail",},
    name = {"DialogueData","DialogueDomain","DialogueFilterMapper","DialoguePostMapper","DialogueUpdateMapper","DialogueSimpleMapper","DialogueDetailMapper",}
)
@MapperExtra(
    value = {"filter","filter","filter","filter","filter","filter","filter","filter","filter","filter","filter","filter",},
    name = {"page","rows","orderBy","nameLike","creatorIdIn","typeIn","imConversationIdIn","stateIn","gmtUpdateFrom","gmtUpdateTo","gmtCreateFrom","gmtCreateTo",},
    type = {Long.class,Integer.class,String.class,String.class,String.class,String.class,String.class,Integer.class,Long.class,Long.class,Long.class,Long.class,},
    typeArgs = {"null","null","null","null","null","null","null","null","null","null","null","null",},
    list = {false,false,true,false,true,true,true,true,false,false,false,false,}
)
@MapperConvert(
    value = {"data","domain",},
    type = {DialogueDO.class,DialogueTO.class,}
)
public class Dialogue {
  /**
   * 对话ID
   */
  @MapperIgnore({"post",})
  private String id;

  /**
   * 名称
   */
  private String name;

  /**
   * 创建人ID
   */
  private String creatorId;

  /**
   * 类型(单聊 群聊)
   */
  private String type;

  /**
   * IM会话ID
   */
  private String imConversationId;

  /**
   * 状态(0:正常1:删除)
   */
  private Integer state;

  /**
   * 更新时间
   */
  @MapperIgnore({"post","filter", })
  @MapperModify(
      value = {"post", "update", "simple", "detail", "filter",},
      modify = {"modifyTime", "modifyTime", "modifyTime", "modifyTime", "modifyTime",},
      recover = {"recoverTime", "recoverTime", "recoverTime", "recoverTime", "recoverTime",}
  )
  private Date gmtUpdate;

  /**
   * 创建时间
   */
  @MapperIgnore({"post","filter", })
  @MapperModify(
      value = {"post", "update", "simple", "detail", "filter",},
      modify = {"modifyTime", "modifyTime", "modifyTime", "modifyTime", "modifyTime",},
      recover = {"recoverTime", "recoverTime", "recoverTime", "recoverTime", "recoverTime",}
  )
  private Date gmtCreate;

  Long modifyTime(Date date) {
    if (date == null) return null;
    return date.getTime();
  }

  Date recoverTime(Long time) {
    if (time == null) return null;
    return new Date(time);
  }
}
```

### Core DialogueService Java

原文件路径为 `dialogue-core/src/main/java/com/horsecoder/platform/dialogue/service/sys/DialogueService.java`。

```java
package com.horsecoder.platform.dialogue.service.sys;

import cc.eamon.open.flow.core.FlowEngine;
import cc.eamon.open.flow.core.stereotype.Flow;
import cc.eamon.open.flow.spring.FlowComponent;
import com.horsecoder.common.error.Assert;
import com.horsecoder.common.status.StatusException;
import com.horsecoder.platform.dialogue.datafilter.sys.DialogueFilter;
import com.horsecoder.platform.dialogue.datainterface.sys.DialogueDAO;
import com.horsecoder.platform.dialogue.dataobject.sys.DialogueDO;
import com.horsecoder.platform.dialogue.dataobject.sys.DialogueDOExample;
import com.horsecoder.platform.dialogue.model.sys.Dialogue;
import com.horsecoder.platform.dialogue.model.sys.DialogueData;
import com.horsecoder.platform.dialogue.model.sys.DialogueDetailMapper;
import com.horsecoder.platform.dialogue.model.sys.DialogueFilterMapper;
import com.horsecoder.platform.dialogue.model.sys.DialoguePostMapper;
import com.horsecoder.platform.dialogue.model.sys.DialogueSimpleMapper;
import com.horsecoder.platform.dialogue.model.sys.DialogueUpdateMapper;
import java.lang.Integer;
import java.lang.Long;
import java.lang.Object;
import java.lang.String;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;

/**
 * Author: horsecoder
 * Email: eamon@horsecoder.com
 */
@Service
@FlowComponent
public class DialogueService {
  @Autowired
  private DialogueDAO dialogueDAO;

  @Flow("FLOW_CODE_DIALOGUE_RETRIEVE_BY_PK")
  public Dialogue getByPK(String key) {
    DialogueDO entity = dialogueDAO.selectByPrimaryKey(key);
    FlowEngine.instance().register("resultDialogue", DialogueData.convert(entity, null));
    return DialogueData.convert(entity, null);
  }

  @Flow("FLOW_CODE_DIALOGUE_RETRIEVE_SIMPLE_MAP_BY_PK")
  public Map<String, Object> getSimpleMapByPK(String key) {
    return DialogueSimpleMapper.buildMap(getByPK(key));
  }

  @Flow("FLOW_CODE_DIALOGUE_RETRIEVE_DETAIL_MAP_BY_PK")
  public Map<String, Object> getDetailMapByPK(String key) {
    Dialogue modelEntity = getByPK(key);
    if (modelEntity == null) return null;
    return DialogueDetailMapper.buildMap(modelEntity);
  }

  @Flow("FLOW_CODE_DIALOGUE_RETRIEVE_COUNT_BY_FILTER")
  public Long getCountByFilter(DialogueFilterMapper filterMapper) {
    DialogueDOExample example = DialogueFilter.initDOQueryFilter(filterMapper.buildMap());
    if (example == null) {
      FlowEngine.instance().register("resultDialogueCount", 0L);
      return 0L;
    }
    Long count = dialogueDAO.countByExample(example);
    FlowEngine.instance().register("resultDialogueCount", count);
    return count;
  }

  @Flow("FLOW_CODE_DIALOGUE_RETRIEVE_LIST_BY_FILTER")
  public List<Dialogue> getListByFilter(DialogueFilterMapper filterMapper) {
    List<Dialogue> entityList = new ArrayList<>();
    DialogueDOExample example = DialogueFilter.initDOQueryFilter(filterMapper.buildMap());
    if (example == null) {
      FlowEngine.instance().register("resultDialogueList", entityList);
      return entityList;
    }
    for (DialogueDO entity : dialogueDAO.selectByExample(example)) {
      entityList.add(DialogueData.convert(entity, new Dialogue()));
    }
    FlowEngine.instance().register("resultDialogueList", entityList);
    return entityList;
  }

  @Flow("FLOW_CODE_DIALOGUE_RETRIEVE_FILTER_MAP_LIST")
  public List<Map<String, Object>> getFilterMapList(DialogueFilterMapper filterMapper) {
    List<Map<String, Object>> entityMapList = new ArrayList<>();
    getListByFilter(filterMapper).forEach(entity -> entityMapList.add(DialogueSimpleMapper.buildMap(entity)));
    FlowEngine.instance().register("resultDialogueMapList", entityMapList);
    return entityMapList;
  }

  @Flow("FLOW_CODE_DIALOGUE_RETRIEVE_FILTER_DETAIL_MAP_LIST")
  public List<Map<String, Object>> getFilterDetailMapList(DialogueFilterMapper filterMapper) {
    List<Map<String, Object>> entityMapList = new ArrayList<>();
    // query dialogue data;
    List<Dialogue> modelEntityList = getListByFilter(filterMapper);
    // loop & batch find to release database pressure;
    for (Dialogue modelEntity : modelEntityList) {
    }
    // load data from local database or remote service;
    // loop assembly data;
    for (Dialogue modelEntity : modelEntityList) {
      entityMapList.add(DialogueDetailMapper.buildMap(modelEntity));
    }
    FlowEngine.instance().register("resultDialogueDetailMapList", entityMapList);
    return entityMapList;
  }

  @Flow("FLOW_CODE_DIALOGUE_CREATE")
  public Dialogue post(Dialogue postDialogue) {
    postDialogue.setId(UUID.randomUUID().toString().replaceAll("-", "").toUpperCase().substring(0, 32));
    try {
      dialogueDAO.insertSelective(DialogueData.convert(postDialogue, new DialogueDO()));
    }
    catch(DuplicateKeyException e) {
      throw new StatusException("POST_ENTITY_DUPLICATE");
    }
    FlowEngine.instance().register("resultDialogue", getByPK(postDialogue.getId()));
    return getByPK(postDialogue.getId());
  }

  @Flow("FLOW_CODE_DIALOGUE_CREATE_MAPPING")
  public Map<String, Object> postMapping(DialoguePostMapper postMapper) {
    Dialogue entity = post(postMapper.buildEntity());
    return DialogueDetailMapper.buildMap(entity);
  }

  @Flow("FLOW_CODE_DIALOGUE_CREATE_LIST")
  public List<Dialogue> postList(List<Dialogue> postDialogueList) {
    List<Dialogue> entityList = new ArrayList<>();
    for (Dialogue postDialogue : postDialogueList) {
      entityList.add(post(postDialogue));
    }
    FlowEngine.instance().register("resultDialogueList", entityList);
    return entityList;
  }

  @Flow("FLOW_CODE_DIALOGUE_CREATE_MAPPING_LIST")
  public List<Map<String, Object>> postMappingList(List<DialoguePostMapper> postMappers) {
    List<Map<String, Object>> entityMapList = new ArrayList<>();
    for (DialoguePostMapper postMapper : postMappers) {
      entityMapList.add(postMapping(postMapper));
    }
    return entityMapList;
  }

  @Flow("FLOW_CODE_DIALOGUE_UPDATE")
  public Dialogue update(Dialogue updateDialogue) {
    Dialogue modelEntity = getByPK(updateDialogue.getId());
    Assert.notNull(modelEntity, "UPDATE_ENTITY_NULL");
    dialogueDAO.updateByPrimaryKeySelective(DialogueData.convert(updateDialogue, new DialogueDO()));
    FlowEngine.instance().register("resultDialogue", getByPK(updateDialogue.getId()));
    return getByPK(updateDialogue.getId());
  }

  @Flow("FLOW_CODE_DIALOGUE_UPDATE_MAPPING")
  public Map<String, Object> updateMapping(DialogueUpdateMapper updateMapper) {
    Dialogue entity = update(updateMapper.buildEntity());
    return DialogueDetailMapper.buildMap(entity);
  }

  @Flow("FLOW_CODE_DIALOGUE_UPDATE_LIST")
  public List<Dialogue> updateList(List<Dialogue> updateDialogueList) {
    List<Dialogue> entityList = new ArrayList<>();
    for (Dialogue updateDialogue : updateDialogueList) {
      entityList.add(update(updateDialogue));
    }
    FlowEngine.instance().register("resultDialogueList", entityList);
    return entityList;
  }

  @Flow("FLOW_CODE_DIALOGUE_UPDATE_MAPPING_LIST")
  public List<Map<String, Object>> updateMappingList(List<DialogueUpdateMapper> updateMappers) {
    List<Map<String, Object>> entityMapList = new ArrayList<>();
    for (DialogueUpdateMapper updateMapper : updateMappers) {
      entityMapList.add(updateMapping(updateMapper));
    }
    return entityMapList;
  }

  @Flow("FLOW_CODE_DIALOGUE_PUT")
  public Dialogue put(Dialogue putDialogue) {
    if (putDialogue.getId() == null) {
      putDialogue.setId(UUID.randomUUID().toString().replaceAll("-", "").toUpperCase().substring(0, 32));
      dialogueDAO.insertSelective(DialogueData.convert(putDialogue, new DialogueDO()));
    }
    else {
      Dialogue modelEntity = getByPK(putDialogue.getId());
      if (modelEntity == null) {
        dialogueDAO.insertSelective(DialogueData.convert(putDialogue, new DialogueDO()));
      }
      else {
        dialogueDAO.updateByPrimaryKeySelective(DialogueData.convert(putDialogue, new DialogueDO()));
      }
    }
    FlowEngine.instance().register("resultDialogue", getByPK(putDialogue.getId()));
    return getByPK(putDialogue.getId());
  }

  @Flow("FLOW_CODE_DIALOGUE_PUT_MAPPING")
  public Map<String, Object> putMapping(DialogueUpdateMapper putMapper) {
    Dialogue entity = put(putMapper.buildEntity());
    return DialogueDetailMapper.buildMap(entity);
  }

  @Flow("FLOW_CODE_DIALOGUE_PUT_LIST")
  public List<Dialogue> putList(List<Dialogue> putDialogueList) {
    List<Dialogue> entityList = new ArrayList<>();
    for (Dialogue putDialogue : putDialogueList) {
      entityList.add(put(putDialogue));
    }
    FlowEngine.instance().register("resultDialogueList", entityList);
    return entityList;
  }

  @Flow("FLOW_CODE_DIALOGUE_PUT_MAPPING_LIST")
  public List<Map<String, Object>> putMappingList(List<DialogueUpdateMapper> putMappers) {
    List<Map<String, Object>> entityMapList = new ArrayList<>();
    for (DialogueUpdateMapper putMapper : putMappers) {
      entityMapList.add(putMapping(putMapper));
    }
    return entityMapList;
  }

  @Flow("FLOW_CODE_DIALOGUE_DELETE")
  public Integer delete(String key) {
    AtomicInteger count = new AtomicInteger();
    count.addAndGet(dialogueDAO.deleteByPrimaryKey(key));
    return count.get();
  }

  @Flow("FLOW_CODE_DIALOGUE_DELETE_LIST")
  public Integer deleteList(List<String> keys) {
    AtomicInteger count = new AtomicInteger();
    for (String key: keys) {
      count.addAndGet(delete(key));
    }
    return count.get();
  }

  public Map<String, Object> getRateAndCountByFilter(DialogueFilterMapper filterMapper) {
    Map<String, Object> map = new HashMap<>();
    Long countByFilter = getCountByFilter(filterMapper);
    Long totalCount = getCountByFilter(new DialogueFilterMapper());
    map.put("filter", filterMapper);
    map.put("count", countByFilter);
    if (totalCount > 0L) map.put("rate", countByFilter / totalCount.doubleValue());
    else map.put("rate", 0.0);
    return map;
  }

  public List<Map<String, Object>> getRateAndCountListByFilter(List<DialogueFilterMapper> filterMappers) {
    List<Map<String, Object>> rateAndCountMapList = new ArrayList<>();
    for (DialogueFilterMapper filterMapper : filterMappers) {
      rateAndCountMapList.add(getRateAndCountByFilter(filterMapper));
    }
    return rateAndCountMapList;
  }

  public Map<String, Map<String, Object>> getFilterListGroup(DialogueFilterMapper filterMapper,
      List<String> groupBy) {
    Map<String, Map<String, Object>> entityMapGroup = new LinkedHashMap<>();
    if (groupBy.size() == 0) return entityMapGroup;
    List<Map<String, Object>> entityMapList = getFilterMapList(filterMapper);
    Map<String, List<Map<String, Object>>> entityMapListGroup = new LinkedHashMap<>();
    for (Map<String, Object> entityMap : entityMapList) {
      StringBuilder key = new StringBuilder();
      for (String groupTarget : groupBy) {
        key.append(entityMap.get(groupTarget).toString()).append("-");
      }
      key.deleteCharAt(key.length()-1);
      entityMapListGroup.putIfAbsent(key.toString(), new ArrayList<>());
      entityMapListGroup.get(key.toString()).add(entityMap);
    }
    entityMapListGroup.forEach((key, value) -> {
      entityMapGroup.putIfAbsent(key, new LinkedHashMap<>());
      entityMapGroup.get(key).put("data", value);
      entityMapGroup.get(key).put("count", value.size());
      entityMapGroup.get(key).put("rate", value.size() / (double) entityMapList.size());
    } );
    return entityMapGroup;
  }

  public Map<String, Map<String, Object>> getFilterDetailListGroup(DialogueFilterMapper filterMapper,
      List<String> groupBy) {
    Map<String, Map<String, Object>> entityMapGroup = new LinkedHashMap<>();
    if (groupBy.size() == 0) return entityMapGroup;
    List<Map<String, Object>> entityMapList = getFilterDetailMapList(filterMapper);
    Map<String, List<Map<String, Object>>> entityMapListGroup = new LinkedHashMap<>();
    for (Map<String, Object> entityMap : entityMapList) {
      StringBuilder key = new StringBuilder();
      for (String groupTarget : groupBy) {
        key.append(entityMap.get(groupTarget).toString()).append("-");
      }
      key.deleteCharAt(key.length()-1);
      entityMapListGroup.putIfAbsent(key.toString(), new ArrayList<>());
      entityMapListGroup.get(key.toString()).add(entityMap);
    }
    entityMapListGroup.forEach((key, value) -> {
      entityMapGroup.putIfAbsent(key, new LinkedHashMap<>());
      entityMapGroup.get(key).put("data", value);
      entityMapGroup.get(key).put("count", value.size());
      entityMapGroup.get(key).put("rate", value.size() / (double) entityMapList.size());
    } );
    return entityMapGroup;
  }
}
```

### Flow GetDialogueSchemaList JSON

原文件路径为 `dialogue-flow/src/main/resources/flow/GetDialogueSchemaList/flow-get-dialogue-schema-list.json`。

```json
{
  "id":"@com.horsecoder.platform.mall.dialogue/FLOW_GET_DIALOGUE_SCHEMA_LIST",
  "name":"FLOW_GET_DIALOGUE_SCHEMA_LIST",
  "type":"flow",
  "title":"获取对话Schema列表",
  "params":[
    { "title":"IM会话ID", "name":"imConversationId", "type":"String", "notnull":true }
  ],
  "results":[
    { "title":"Schema实体列表", "name":"schemaEntityList", "type":"List(com.horsecoder.platform.dialogue.flow.GetDialogueSchemaList.model.SchemaEntity)", "notnull":true }
  ],
  "nodes":[
    {
      "id":"FLOW_NODE_GET_DIALOGUE_SCHEMA_LIST",
      "type":"event",
      "title":"获取对话Schema列表",
      "reference":"FLOW_CODE_GET_DIALOGUE_SCHEMA_LIST",
      "params":[
        { "title":"IM会话ID", "name":"imConversationId", "type":"String", "notnull":true }
      ],
      "results":[
        { "title":"Schema实体列表", "name":"schemaEntityList", "type":"List(com.horsecoder.platform.dialogue.flow.GetDialogueSchemaList.model.SchemaEntity)", "notnull":true }
      ]
    }
  ],
  "routes":[
    { "source":"start", "target":"FLOW_NODE_GET_DIALOGUE_SCHEMA_LIST", "condition":"true" },
    { "source":"FLOW_NODE_GET_DIALOGUE_SCHEMA_LIST", "target":"end", "condition":"true" }
  ]
}
```

### Flow FlowCodeGetDialogueSchemaList Java

原文件路径为 `dialogue-flow/src/main/java/com/horsecoder/platform/dialogue/flow/GetDialogueSchemaList/code/FlowCodeGetDialogueSchemaList.java`。

```java
package com.horsecoder.platform.dialogue.flow.GetDialogueSchemaList.code;

import cc.eamon.open.flow.core.FlowEngine;
import cc.eamon.open.flow.core.stereotype.Flow;
import cc.eamon.open.flow.spring.FlowComponent;
import cc.eamon.open.auto.config.code.detail.ModelConfig;
import com.alibaba.fastjson.JSONObject;
import com.horsecoder.common.error.Assert;
import com.horsecoder.platform.dialogue.flow.GetDialogueSchemaList.model.DialogueSchemaFile;
import com.horsecoder.platform.dialogue.flow.GetDialogueSchemaList.model.SchemaEntity;
import com.horsecoder.platform.dialogue.model.sys.Dialogue;
import com.horsecoder.platform.dialogue.model.sys.DialogueDataSchema;
import com.horsecoder.platform.dialogue.model.sys.DialogueDataSchemaFilterMapper;
import com.horsecoder.platform.dialogue.model.sys.DialogueFile;
import com.horsecoder.platform.dialogue.model.sys.DialogueFileFilterMapper;
import com.horsecoder.platform.dialogue.model.sys.DialogueFileSchema;
import com.horsecoder.platform.dialogue.model.sys.DialogueFileSchemaFilterMapper;
import com.horsecoder.platform.dialogue.model.sys.DialogueFilterMapper;
import com.horsecoder.platform.dialogue.service.sys.DialogueDataSchemaService;
import com.horsecoder.platform.dialogue.service.sys.DialogueFileSchemaService;
import com.horsecoder.platform.dialogue.service.sys.DialogueFileService;
import com.horsecoder.platform.dialogue.service.sys.DialogueService;
import com.horsecoder.storage.domain.FileDownloadCoreFacade;
import feign.Response;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.util.CollectionUtils;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.lang.String;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import javax.annotation.Resource;


/**
 * 获取对话Schema列表
 * @com.horsecoder.platform.mall.dialogue/FLOW_GET_DIALOGUE_SCHEMA_LIST
 * <p>
 * Author: horsecoder
 * Email: eamon@horsecoder.com
 */
@FlowComponent
public class FlowCodeGetDialogueSchemaList {

    @Autowired
    private DialogueService dialogueService;

    @Autowired
    private DialogueDataSchemaService dialogueDataSchemaService;

    @Autowired
    private DialogueFileSchemaService dialogueFileSchemaService;

    @Autowired
    private DialogueFileService dialogueFileService;

    @Resource
    private FileDownloadCoreFacade fileDownloadCoreFacade;

    /**
     * 获取对话Schema列表
     * FLOW_CODE_GET_DIALOGUE_SCHEMA_LIST
     *
     * @param imConversationId IM会话ID
     * @result schemaEntityList Schema实体列表
     */
    @Flow("FLOW_CODE_GET_DIALOGUE_SCHEMA_LIST")
    public void flowCodeGetDialogueSchemaList(
            String imConversationId
    ) {
        // 初始化流程出参
        List<SchemaEntity> schemaEntityList = new ArrayList<>();
        // TODO：开始流程
        DialogueFilterMapper dialogueFilterMapper = new DialogueFilterMapper();
        dialogueFilterMapper.imConversationId = imConversationId;
        List<Dialogue> dialogueList = dialogueService.getListByFilter(dialogueFilterMapper);
        Assert.isTrue(dialogueList.size() == 1, "DIALOGUE_ERROR");

        DialogueDataSchemaFilterMapper dialogueDataSchemaFilterMapper = new DialogueDataSchemaFilterMapper();
        dialogueDataSchemaFilterMapper.dialogueId = dialogueList.get(0).getId();
        dialogueDataSchemaFilterMapper.orderBy = Collections.singletonList("gmt_create desc");

        List<DialogueDataSchema> dialogueDataSchemaList = dialogueDataSchemaService.getListByFilter(dialogueDataSchemaFilterMapper);
        Map<String, List<DialogueSchemaFile>> schemaId2DialogueSchemaFiles = buildSchemaFileMap(dialogueDataSchemaList);
        schemaEntityList = dialogueDataSchemaList.stream()
                .map(dialogueDataSchema -> buildSchemaEntity(dialogueDataSchema, schemaId2DialogueSchemaFiles))
                .collect(Collectors.toList());


        // 结束流程
        FlowEngine.instance().register("schemaEntityList", schemaEntityList);

    }

    private SchemaEntity buildSchemaEntity(
            DialogueDataSchema dialogueDataSchema,
            Map<String, List<DialogueSchemaFile>> schemaId2DialogueSchemaFiles
    ) {
        SchemaEntity schemaEntity = new SchemaEntity();
        schemaEntity.setDialogueDataSchema(dialogueDataSchema);
        schemaEntity.setDataSchemaModel(downloadModelConfig(dialogueDataSchema.getSchemaUrl()));
        schemaEntity.setDialogueSchemaFileList(schemaId2DialogueSchemaFiles.getOrDefault(dialogueDataSchema.getId(), new ArrayList<>()));
        return schemaEntity;
    }

    private Map<String, List<DialogueSchemaFile>> buildSchemaFileMap(List<DialogueDataSchema> dialogueDataSchemaList) {
        if (CollectionUtils.isEmpty(dialogueDataSchemaList)) {
            return Collections.emptyMap();
        }

        List<String> schemaIds = dialogueDataSchemaList.stream()
                .map(DialogueDataSchema::getId)
                .collect(Collectors.toList());
        DialogueFileSchemaFilterMapper dialogueFileSchemaFilterMapper = new DialogueFileSchemaFilterMapper();
        dialogueFileSchemaFilterMapper.dialogueSchemaIdIn = schemaIds;
        List<DialogueFileSchema> dialogueFileSchemaList = dialogueFileSchemaService.getListByFilter(dialogueFileSchemaFilterMapper);
        if (CollectionUtils.isEmpty(dialogueFileSchemaList)) {
            return Collections.emptyMap();
        }

        List<String> dialogueFileIds = dialogueFileSchemaList.stream()
                .map(DialogueFileSchema::getDialogueFileId)
                .distinct()
                .collect(Collectors.toList());
        DialogueFileFilterMapper dialogueFileFilterMapper = new DialogueFileFilterMapper();
        dialogueFileFilterMapper.idIn = dialogueFileIds;
        Map<String, DialogueFile> dialogueFileMap = dialogueFileService.getListByFilter(dialogueFileFilterMapper).stream()
                .collect(Collectors.toMap(DialogueFile::getId, dialogueFile -> dialogueFile, (a, b) -> a));

        return dialogueFileSchemaList.stream()
                .map(dialogueFileSchema -> buildDialogueSchemaFile(dialogueFileSchema, dialogueFileMap))
                .filter(dialogueSchemaFile -> dialogueSchemaFile.getDialogueFile() != null)
                .collect(Collectors.groupingBy(dialogueSchemaFile -> dialogueSchemaFile.getDialogueFileSchema().getDialogueSchemaId()));
    }

    private DialogueSchemaFile buildDialogueSchemaFile(
            DialogueFileSchema dialogueFileSchema,
            Map<String, DialogueFile> dialogueFileMap
    ) {
        DialogueSchemaFile dialogueSchemaFile = new DialogueSchemaFile();
        dialogueSchemaFile.setDialogueFileSchema(dialogueFileSchema);
        dialogueSchemaFile.setDialogueFile(dialogueFileMap.get(dialogueFileSchema.getDialogueFileId()));
        return dialogueSchemaFile;
    }

    private ModelConfig downloadModelConfig(String schemaUrl) {
        if (schemaUrl == null || schemaUrl.trim().isEmpty()) {
            return null;
        }
        try {
            Response response = fileDownloadCoreFacade.downloadFile("agent", schemaUrl, null);
            String content = readToString(response.body().asInputStream());
            return JSONObject.parseObject(content, ModelConfig.class);
        } catch (Exception e) {
            throw new RuntimeException("Cannot download dialogue schema model: " + schemaUrl, e);
        }
    }

    private String readToString(InputStream inputStream) throws Exception {
        try (InputStream input = inputStream; ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int len;
            while ((len = input.read(buffer)) >= 0) {
                output.write(buffer, 0, len);
            }
            return new String(output.toByteArray(), StandardCharsets.UTF_8);
        }
    }

}
```

### Web FlowEngineController Java

原文件路径为 `dialogue-web/src/main/java/com/horsecoder/platform/dialogue/flow/FlowEngineController.java`。

```java
package com.horsecoder.platform.dialogue.flow;

import cc.eamon.open.flow.remote.FlowRequest;
import com.horsecoder.common.status.Status;
import io.swagger.annotations.Api;
import io.swagger.annotations.ApiOperation;
import java.lang.Exception;
import java.lang.Object;
import java.lang.String;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.ResponseBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * Author: horsecoder
 * Email: eamon@horsecoder.com
 */
@Api(
    value = "flow",
    tags = "流程入口"
)
@RestController
@RequestMapping("api/engine/flow")
public class FlowEngineController {
  @Autowired
  private FlowEngineService flowEngineService;

  @ApiOperation(
      value = "默认流程入口",
      notes = "默认流程入口"
  )
  @RequestMapping(
      value = "",
      method = RequestMethod.POST
  )
  @Transactional(
      rollbackFor = Exception.class
  )
  @ResponseBody
  public Map<String, Object> flowEntrance(@RequestBody FlowRequest request) throws Exception {
    return Status.successBuilder()
        .addDataValue(flowEngineService.runFlowByFlowId(request))
        .map();
  }
}
```
