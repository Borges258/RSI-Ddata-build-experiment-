# 新基座链路的 WikiSQL WHERE 实验

旧实验完整保留在 `dataset/WikiSQL_Where_bak`。新目录只从旧目录复制 `data`；本目录脚本重新编写，不导入备份脚本。`reports`、`result` 初始为空，只有用户显式使用 `--execute` 才写实验记录。脚本不会启动后端或自动运行实验。

需要 Python 3.11+、Node.js、当前 platform 已安装的依赖、Playwright 和已安装的 Edge（也可指定 Chrome/Chromium）。本机使用 Codex 已提供的 Playwright，无需安装依赖或下载浏览器。冻结先验、原子 Skill、提示词和阶段顺序均不在实验脚本内修改。脚本使用已有数据的 Gold，不重新筛选或修正样本。当前只有 `test` 有 410 条数据，train/dev 为空；所有 410 条均参与默认评估。

## 四组定义与正式入口

| 组别 | 能力 | 调用方式 |
| --- | --- | --- |
| E0 | 无 Where 先验、无 Where 原子 Skill 的原 E4 对照 | 只读复用原 E4 预测，不发模型请求 |
| E1 | 先验知识 | 浏览器前端 `flowRun/Axios → platform 代理 → /api/engine/flow → FLOW_RUN → WHERE_PRIOR_PARSE` |
| E2 | 原子 Skill、显式空先验 | 同一前后端链路，选择 `WIKISQL_WHERE_GENERATION` |
| E3 | 先验知识与原子 Skill | 同一前后端链路，从浏览器知识模块生成当次知识后提交 |

Python 只通过标准输入/输出向浏览器驱动传递组别、问题、表格；没有业务 HTTP 直连后端或失败回退模式。驱动加载真实 platform 页面，在浏览器中执行由原有 `flowRun`、原有 Axios 和冻结知识 TS 模块编译的客户端。每条任务的知识在浏览器生成，再由原有前端客户端发出 XHR，经既有 `/dataTesting-core` 代理进入正式后端。E1/E3 的外层画布包含知识节点与连线，E2 保持空先验。

本目录全量实验驱动不点击页面运行按钮，不新增前端页面、按钮、后端接口或服务。按后续用户要求，原页面按钮现已单独接通十题 E3 实验：读取点击时的冻结知识画布，为十种历史成功题型生成表级事实，经相同官方链路执行并弹窗显示结果。该十题入口不是自由编排，也不替代本目录四组全量实验；详见工作区 `reproduce/点击运行十题实验.md`。本目录驱动仍使用原有前端静态知识生成函数。

E0 只读依赖 `dataset/WikiSQL/results/formal_test/test/E4/evaluated.jsonl` 和原始 `dataset/WikiSQL/data/test.jsonl`，不读取旧 Where 结果。脚本依据问题、表 ID 和重复项身份映射复用来源；身份不确定时停止。若不运行对照，可指定 `--arms E1 E2 E3`，不加载 E4。模型请求只包含问题、表格和指定知识，不包含 Gold SQL。

## 离线检查（不会启动实验）

以下命令均在工作区根目录运行；可用实际 Python/Node 绝对路径替换命令名。

```powershell
python -B dataset/WikiSQL_Where/experiment/run_ablation.py --run-id where_v2
python -B -m unittest discover -s dataset/WikiSQL_Where/experiment -p test_contracts.py -v
```

不加 `--execute` 时，只做数据、SQLite Gold、冻结哈希、E0 身份及知识画布预检，不访问健康接口、不调用后端或模型，不写 `reports`、`result`。检查输出只在终端显示。

## 由用户手动启动

先自行启动配置正确的正式 AppStarter 和 platform，数据库依赖按 profile/环境变量设置。后端通过工作区 `.env` 读取模型配置，真实调用须显式启用；实验脚本与浏览器不读取或传递 API Key。

```powershell
# 在 RSI/rsi-data-spring-boot 中，数据库等配置就绪后：
.\core-starter\run-scaffold.ps1 -Profile dev -EnableLlm

# 在另一个终端的 RSI/rsi-data-platform 中：
npm run dev
```

确认要执行后，用户在工作区根目录运行：

```powershell
python -B dataset/WikiSQL_Where/experiment/run_ablation.py --run-id where_v2 --execute
```

也可使用后端启动入口 `python scripts/run-where-experiment.py formal --run-id where_v2 --execute`；它直接调用本目录的新脚本，输出仍在新的 `WikiSQL_Where/result` 和 `reports`。

默认前端为 `http://127.0.0.1:3000`，默认期望模型 `gpt-5.6-sol`。可用 `--platform-url https://你的平台域名` 指定真实前端源站；该站点必须提供原型页面与原有 `/dataTesting-core` 反向代理。已删除 `--flow-url` 后端地址参数。浏览器的业务请求只允许访问同源标准 Flow 和健康检查路径；客户端 API baseURL 固定为空，确保使用 platform 同源代理。生产静态导出部署需要外部反向代理。

Playwright 默认路径为用户目录下 `.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright`，可用 `--playwright-module` 指定已有模块。默认浏览器通道为 `msedge`；可用 `--browser-channel chrome` 或 `--browser-executable C:/实际路径/browser.exe`。入口不会自动安装模块、启动前后端或自动下载浏览器。

需要小规模运行时，由用户自行添加 `--limit N` 并使用独立 run-id，manifest 会标记为部分数据集；不会把部分运行结果标为全部 410 条。默认并发 2、每请求超时 600 秒、自动重试 0。

## 输出与续跑

- `result/<run-id>/manifest.json`：选定样本、数据/算法/工程脚本/官方 JAR 哈希、模型和接口配置。
- `result/<run-id>/knowledge_cache.json`：本次固定的知识图。
- `result/<run-id>/E*/0000.json`：每条请求结果、阶段证据、模型返回和 token 记录。
- `result/<run-id>/E*/metrics.json`、`evaluated.jsonl`：固定分母的指标与逐条评价。
- `reports/<run-id>/`：各组指标和汇总比较。

manifest 还记录前端客户端 bundle 与依赖源码哈希、浏览器/Playwright 版本。逐条结果包含浏览器页面地址、实际 XHR 地址/方法/HTTP 状态、请求体 SHA256 和客户端 bundle 哈希。runner 比较实际浏览器请求与冻结任务/知识预期；缺少前端证据或知识不一致立即中止，留下 inflight 标记，不降级为后端直连。E0 明确标记历史复用，不伪造前端运行证据。

同一 run-id 仅在上述输入完全一致时续跑，已有记录不会自动重发。请求发出前保存 inflight 标记；进程异常中断且没有结果时，先检查该标记，只有用户明确使用 `--retry-inflight` 才允许重发。已存失败结果不会被静默覆盖。`--retries` 也须用户显式指定，超时后重发可能产生额外模型消耗。

指标保留 SCR、严格 WHERE 结构、忽略 AND 顺序/大小写的结构、WHERE 选中行一致、非空选中行一致和双方空结果。失败样本计入分母；E2/E3 的安全完成必须有 Flow 完成、条件校验通过和匹配的模型证据。只生成 WHERE，因此不报告完整 SQL 官方 EX。
