# 三基座与 WikiSQL WHERE 实验复现

**点击原页面“运行”执行十题：见 [十题启动说明](点击运行十题实验.md)。** 工作区使用 `reproduce/start-ten.ps1`；免安装交付使用 `delivery/RSI-WhereTen-Windows-x64.zip` 的 `START-EXPERIMENT.cmd`。两者均先启动服务，随后由用户点击原页面按钮开始实验。下面保留全量实验与开发复现方法。

本文对应 2026-11-28 的已合并工程。工作目录为 `F:\Agent_LAB`，以下命令均从工作目录根执行。快速路径使用现有可执行 JAR、visual 构建产物和已安装的前端依赖；无需重建、安装 Python 包或启动独立 Where 服务。脚本支持 Windows PowerShell 7；本机验证为 7.6.9。

算法、先验、原子 Skill、提示词、模型参数和阶段顺序保持冻结。本次另按用户要求接通原页面运行按钮的十题实验和结果弹窗；后端与 visual 不变，前端原布局不变。

## 1. 最快启动

### 已有当前工作区与依赖时

确认根目录 `.env` 已配置现有实验使用的供应商信息。**保留已有值，不要用模板覆盖已有文件。** 新机器需要时参照 `reproduce/model.env.example` 手动创建根目录 `.env`：

```dotenv
base_url=https://你的供应商接口前缀/v1
api_key=你的密钥
model=gpt-5.6-sol
```

`api_key` 也兼容 `apikey`。`base_url` 使用当前实验的真实地址；后端会在未以 `/chat/completions` 结尾时追加该路径，不会自行补 `/v1`。这些配置只由正式后端启动脚本读取，不送入前端。请保持历史实验的模型和额外推理环境变量一致，避免为消除错误随意调整参数。

```powershell
Set-Location F:\Agent_LAB

# 1）只读环境检查：不启动服务、不调用模型
.\reproduce\stack.ps1 -Action check

# 2）一键启动本地数据库、正式后端和前端；允许后续手动实验使用 LLM
.\reproduce\stack.ps1 -Action up -EnableLlm

# 3）离线预检，410 条正式集；无网络请求、无结果写入
.\reproduce\experiment.ps1 -RunId where_repro_001

# 4）开始正式实验（每条金标单独产出结果，可以用RunID断点重跑）
.\reproduce\experiment.ps1 -RunId where_repro_001 -Execute
```

第 2 步只启动服务并进行 GET 就绪检查，不执行样本、不调用 LLM。浏览器访问 `http://127.0.0.1:3000` 可查看原型页面。第 4 步才由真实无头浏览器执行实验，请保留该命令所在终端，等待评估完成。

每次新实验换一个 `RunId`；相同 ID 是严格续跑入口。默认 E0/E1/E2/E3、test 全集、并发 2、单请求 600 秒、重试 0；默认期望模型为 `gpt-5.6-sol`。正式集为 **410 条、358 张表**，不会因为部分失败而缩小分母。

### 状态、停止和重新启动

```powershell
.\reproduce\stack.ps1 -Action status
.\reproduce\stack.ps1 -Action down
```

`down` 仅处理本启动器登记且进程创建时间一致的进程树；数据库优先执行正常关闭。保留数据库、日志和全部实验结果。停止前先让实验结束，或自行中断实验并检查 `.inflight.json`。数据库数据放在新建的 `reproduce/.runtime/mysql/data`，不会使用原审计数据库的数据目录。

如先以 LLM 关闭模式启动，随后要实验，先 `down`，再 `up -EnableLlm`。端口已有占用或有残留登记文件时，启动器会停止并提示，不会杀掉占用端口的其它项目。后台服务日志位于 `reproduce/.runtime/{database,backend,frontend}.{out,err}.log`。

若终端执行策略拦截脚本，可使用单次进程选项，例如 `pwsh -NoProfile -ExecutionPolicy Bypass -File .\reproduce\stack.ps1 -Action check`；无需修改系统级执行策略。

## 2. 三个项目及真实调用路径

| 项目 | 用途与依赖 | 本地启动方式 |
| --- | --- | --- |
| `RSI/rsi-data-visual` | 原型画布库 `@horsecoder/visual-core`；由 platform 引用其 `dist/index.js` 与类型文件 | **无单独服务、无单独端口**；复用已存在的构建产物 |
| `RSI/rsi-data-platform` | Next + React；本地引用 `../rsi-data-visual` 和 `node_horsecoder/@horsecoder/flow` | Next 开发服务 `127.0.0.1:3000` |
| `RSI/rsi-data-spring-boot` | Java 8 多模块工程；官方 AppStarter、Flow、core-core、core-integration；事务入口需要数据库连接 | 官方 executable JAR，`127.0.0.1:30845` |
| 本地数据库 | 本地运行用隔离 MariaDB，schema `where_reproduction`；不是 WikiSQL 评价数据集 | `127.0.0.1:40846`，只监听本机 |

```text
实验脚本 Python（只经标准输入/输出传任务）
  → Node / Playwright → Edge 加载真实 platform 页面
  → 浏览器执行冻结知识模块、原有 flowRun 和原有 Axios
  → XHR http://127.0.0.1:3000/dataTesting-core/api/engine/flow
  → platform 原有开发代理 → 正式 AppStarter :30845/api/engine/flow
  → FlowEngineService → FLOW_RUN(structure) → 注册能力
  → E1: WHERE_PRIOR_PARSE / E2、E3: WIKISQL_WHERE_GENERATION
  → 冻结 Skill → core-core → core-integration → 后端持有的供应商配置
```

后端 reactor 的模块为 `core-common`、`core-domain`、`core-integration`、`core-dal`、`core-core`、`core-flow`、`core-flow-common`、`core-flow-domain`、`core-web`、`core-starter`、`core-test`。Where 走这些正式模块和已注册 Flow，不使用独立 parse/skill HTTP 业务接口。

本目录全量实验驱动在真实页面上下文执行原有前端客户端并提交任务，不点击页面按钮，也不进行自由编排。原页面按钮现已按后续要求接通十题 E3 实验：点击后从真实画布读取冻结先验并逐题提交标准 Flow 请求，弹窗显示结果。十题按钮入口与全量脚本入口共用基座链路，分别由用户手动启动。E1/E3 使用冻结静态知识，E2 显式空先验。

E0 明确复用历史 E4 预测，**不重新调用模型，也不声明执行本轮前后端**。E1/E2/E3 的每条记录保留真实浏览器 XHR 和输入校验证据，没有后端直连回退。

## 3. 依赖清单

以下为本机实际读取的版本，完整机器记录和文件 SHA256 见 `environment.json`。优先复用现有依赖，勿运行升级命令或重写 lockfile。

| 依赖 | 当前版本 / 要求 | 说明 |
| --- | --- | --- |
| Windows / PowerShell | Windows；PowerShell **7.6.9** | 启动器使用 Windows 进程管理及本地 MariaDB 二进制 |
| Java | Temurin **1.8.0_512** | 后端 Java 8；默认 `tools/jdk8/bin/java.exe` |
| Maven（仅重建） | **3.9.9** | 当前位于 `归档/tools/apache-maven-3.9.9`；运行已构建 JAR 无需 Maven |
| 后端基础依赖 | Spring Boot **2.1.9.RELEASE**、Spring Cloud **2.1.3.RELEASE**、Flow **0.4.14**、MySQL Connector **8.0.17** | 完整传递依赖由父 POM、各模块 POM 和 `.m2/repository` 确定 |
| MariaDB | **10.2.11**，当前缓存二进制 | 位于 `audit/2026-11-28/merge/local-db/bin`；启动器另建数据目录 |
| Node.js | **24.18.0** | 当前前端与浏览器驱动验证版本；Next 声明最低 20.9.0，复现建议直接使用该已验证版本 |
| 前端 | Next **16.2.6**；React / React DOM **19.2.4** | 使用 `pnpm-lock.yaml` 锁定传递依赖 |
| 前端工具 | TypeScript **5.9.3**；Axios **1.21.1** | Axios 为实际安装与锁文件版本；package.json 的 `^1.16.1` 是范围，不是当前安装版本 |
| 本地库 | visual-core **0.3.12**；flow **1.0.3** | 不能用同名公共包替代本地两个目录 |
| pnpm（仅重装） | 当前 `node_modules` 记录安装器 **12.21.0** | 当前 PATH 中备用命令是 **11.25.0**；两者不等同，直接启动不调用 pnpm |
| Python | **3.12.14**，要求 3.11+ | runner 只使用标准库，含 sqlite3、hashlib；**无 pip 依赖** |
|  |
|  |
| LLM | 与原实验相同的供应商及 `gpt-5.6-sol` | 模型访问只由后端执行 |

不需要独立 Redis 或 Eureka：快捷启动用环境配置关闭本地服务发现和 Spring Cache，并显式覆盖 datasource 及 druid datasource。没有改变应用配置文件。快捷数据库使用本机空密码 root 账户，仅用于该隔离本地实例；不是生产数据库部署模板。WikiSQL 的 `.db` 是 Python 只读 SQLite 评价数据，不应导入这个 MariaDB。

根目录 `requirements.txt` 是历史环境记录，**不是 pip 安装清单**。旧 `requirements&quick_start.txt`、`ps1/start-agent-lab.ps1` 和旧备份中的实验启动器含历史目录或旧链路，本次复现以本目录及当前 `dataset/WikiSQL_Where/experiment` 为准。

## 4. 新机器准备与源码重建

### 需要带走的目录

完整工作区复制最简单。若按最小材料准备，至少保留：

- `RSI/` 的三个项目、所有 POM/lockfile、`node_horsecoder`、visual `dist` / `types` 和后端 `core-starter/target/core-starter-1.0.0-executable.jar`。
- `dataset/WikiSQL_Where/{data,experiment,reports,result}`；正式运行输出可从空目录开始。
- 如做 E0，保留 `dataset/WikiSQL/results/formal_test/test/E4/evaluated.jsonl` 与 `dataset/WikiSQL/data/test.jsonl`。如做回归，保留 `dataset/WikiSQL_Where_return/data`。
- `RSI/rsi-data-spring-boot/algorithm-freeze`、`audit/2026-11-28/merge` 中冻结资料；完整审计复核还需 `Absolute_Prototype`、历史备份和 `audit`，因此审计场景建议保留整个工作区。
- `reproduce/`、JDK 8、Python、Node、Playwright 及 Edge；另行在目标机器配置 `.env`。
- 如离线重建，保留 `.m2/repository`、Maven，以及可用的 pnpm store。**当前前端实际 store 是工作区之外的 `F:\.pnpm-store\v11`，不是简单复制工作区 `.pnpm-store` 就一定足够。**

`node_modules` 含平台相关二进制和目录链接，跨操作系统或换盘符后可能需要按锁文件重装，不能保证直接复制即可使用。当前一键启动脚本仅验证 Windows 路径；其它系统可参考后面的原生命令启动现有项目。

工具不在默认位置时，在启动脚本前按需指定：
**（使用环境路径必须配置，这决定了项目能否正常启动）**
```powershell
$env:REPRO_NODE = 'D:/tools/node/node.exe'
$env:REPRO_PYTHON = 'D:/tools/python/python.exe'
$env:REPRO_JAVA = 'D:/tools/jdk8/bin/java.exe'
$env:REPRO_PLAYWRIGHT = 'D:/tools/browser/node_modules/playwright'
$env:REPRO_BROWSER = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'
$env:REPRO_MARIADB = 'D:/tools/mariadb' # 此目录下应有 bin/mysqld.exe、mysql.exe、mysql_install_db.exe
$env:REPRO_MAVEN = 'D:/tools/apache-maven-3.9.9/bin/mvn.cmd'
```

`REPRO_*` 仅为复现工具路径，不改算法；不需要修改脚本内绝对路径。新机器可自行安装 `playwright@1.62.1` 到独立工具目录并指定 `REPRO_PLAYWRIGHT`，无须加入 platform 的 package.json；使用 Edge 时无须运行 `playwright install`。若使用不同 MariaDB 版本，需自行确认兼容性，不把本机验证结果视为对所有数据库版本的保证。

### 后端：可选离线重建

先停止本启动器，避免 Windows 锁定 JAR，再执行：

```powershell
.\reproduce\stack.ps1 -Action down
.\reproduce\rebuild-backend.ps1
```

脚本仅执行官方 reactor 的 `mvn -o -s <生成的本地settings> clean verify`，用当前工作区 `.m2/repository` 替换原审计 settings 的固定路径，保留已有仓库 ID 与缓存来源；生成文件在 `.runtime`。冻结校验属于 Maven 测试的一部分。构建不会启动实验；重建后的 JAR 哈希可能因构建时间变化，因此不要拿它继续已有 run-id。

后端存在私有 HorseCoder 依赖。只有公共 Maven Central 的全新机器不保证能构建；缺缓存时需要完整交付缓存或有授权的原私服与凭据。不要通过更换同名依赖、跳过冻结测试或升级版本来掩盖依赖缺失。

### 前端：仅依赖缺失时安装

当前工作区已可启动，**无需执行以下安装**。全新环境请准备与原安装器一致的 pnpm 12.21.0，保留锁文件，并保证本地 visual 包的 `dist/index.js` 先存在：

```powershell
Set-Location F:\Agent_LAB\RSI\rsi-data-platform
pnpm --version # 先确认是准备好的 12.21.0，不是当前 PATH 中的备用 11.25.0
pnpm install --frozen-lockfile

# 若已经完整转移原 store，可选择离线安装；路径换成实际转移位置
pnpm install --frozen-lockfile --offline --store-dir F:\.pnpm-store
```

联网安装和离线安装二选一；本次没有执行重装，命令是否成功取决于目标机器的私有包、包缓存和网络。需要新安装 Playwright 时，可在独立目录执行 `npm install --prefix D:\tools\where-browser playwright@1.62.1`，然后将 `REPRO_PLAYWRIGHT` 指向该目录下的 `node_modules/playwright`。

visual 是旧版 Rollup/React 生态，依赖与 platform 不同。快速复现直接保留当前 `dist` 即可。确需从源码重建 visual 时，应使用该项目原有 Yarn 1、Node 16 的隔离构建环境和 `yarn.lock`：

```powershell
# 在为 visual 单独准备的 Node 16 / Yarn 1 环境中；不要在 platform 中执行
Set-Location F:\Agent_LAB\RSI\rsi-data-visual
yarn install --frozen-lockfile
yarn build
```

随后切回 Node 24，按 platform 锁文件重新安装以更新本地包副本，并新建实验 run-id。本次未重建 visual，不能将这些旧构建工具视为新机器上的已验证组合。不要将 visual 的 React peer 警告通过升级到 platform 的 React 版本来“修复”。

## 5. 实验复现命令与结果

### 正式集与回归集

```powershell
# 正式集：410 条，默认 E0/E1/E2/E3
.\reproduce\experiment.ps1 -RunId where_repro_001
.\reproduce\experiment.ps1 -RunId where_repro_001 -Execute

# 回归集：400 条、388 张表，默认 E1/E2/E3
.\reproduce\experiment.ps1 -Cohort return -RunId where_return_001
.\reproduce\experiment.ps1 -Cohort return -RunId where_return_001 -Execute

# 不复用历史 E0：明确仅做三个当前链路组
.\reproduce\experiment.ps1 -RunId where_live_001 -Arms E1,E2,E3 -Execute

# 仅自行检查少量样本时使用独立 ID；会实际调用模型并标记为部分数据
.\reproduce\experiment.ps1 -RunId where_manual_small_001 -Arms E3 -Limit 1 -Execute
```

小规模命令不等于完整实验。正式集 train/dev 为空，只能使用当前有数据的 test；不重新筛样本、不重算 Gold。以上执行命令均留给用户手动启动，本次材料整理没有执行。

| 组别 | 固定定义 |
| --- | --- |
| E0 | 只读历史 E4 预测，通过问题、表 ID 和重复项身份匹配，不发模型请求 |
| E1 | 先验知识，浏览器通过正式 FLOW_RUN 选择 WHERE_PRIOR_PARSE |
| E2 | 原子 Skill，显式空先验，通过同一入口选择 WIKISQL_WHERE_GENERATION |
| E3 | 先验知识 + 原子 Skill，浏览器传入冻结知识及知识图，通过同一入口执行 |

正式集结果：`dataset/WikiSQL_Where/result/<RunId>/`，报告：`dataset/WikiSQL_Where/reports/<RunId>/`。回归结果：`RSI/rsi-data-spring-boot/engineering-runs/return/{result,reports}/<RunId>/`，不会覆盖旧回归目录。

每次结果包括 `manifest.json`、`knowledge_cache.json`、各组逐条 JSON、`evaluated.jsonl`、`metrics.json` 和 `comparison.md`。manifest 保留样本身份、模型、算法/工程/JAR/前端依赖哈希及浏览器版本；逐条记录含实际 XHR URL、状态、请求体 SHA256 与 bundle 哈希。指标含 SCR、WHERE 结构和选中行一致；只生成 WHERE，不声称完整 SQL 官方 EX。

### 续跑

原命令不变、RunId 不变即可续跑。已有结果不会自动重发。中断时若存在 `.inflight.json`，需先核查是否已消耗模型请求；确定要重发后才执行：

```powershell
.\reproduce\experiment.ps1 -RunId where_repro_001 -RetryInflight -Execute
```

数据、模型、代码、JAR、浏览器/依赖或关键配置发生变化时会拒绝续跑，使用新 ID。请在完整实验期间保持运行环境稳定；不要删除 manifest 或修改哈希绕过检查。已保存的失败结果不会靠续跑静默覆盖。

### 原生 Python 入口与更多参数

快捷脚本使用现有 Python，无需 PATH 中有 python。直接入口等价如下（`python` 替换为实际解释器路径）：

```powershell
python -B dataset/WikiSQL_Where/experiment/run_ablation.py --run-id NEW_ID
python -B RSI/rsi-data-spring-boot/scripts/run-where-experiment.py formal --run-id NEW_ID --execute
python -B RSI/rsi-data-spring-boot/scripts/run-where-experiment.py return --run-id NEW_RETURN_ID --execute
python -B dataset/WikiSQL_Where/experiment/run_ablation.py --help
```

非默认工具路径使用原生参数 `--node`、`--playwright-module`、`--browser-executable` 或 `--browser-channel`；前端地址用 `--platform-url`。只接受前端源站，不接受后端 API 路径；没有 `--flow-url`。快捷脚本提供 `-Model`、`-Concurrency`、`-PlatformUrl`；为延续冻结实验请保持默认模型与并发，更多选项见现有 runner 的帮助。

## 6. 只验证工程链，不做实验

```powershell
# 默认 LLM 关闭；可在没有模型凭据时检查工程链
.\reproduce\stack.ps1 -Action up
node .\reproduce\check-browser.cjs
.\reproduce\stack.ps1 -Action down
```

`check-browser.cjs` 使用真实浏览器和原有前端客户端，验证通用 Flow 计算结果 `5.0`；后端 LLM 关闭时，还用合成问题/表验证 E1/E2/E3 到达 `LLM_DISABLED` 边界并核对 E3 知识接收。若 LLM 已启用，只测通用数学 Flow，跳过 Where 请求，始终不调用模型。输出位于 `.runtime/browser-check.json`，不会读取实验数据或写实验结果。

离线检查无需先启动服务：

```powershell
.\reproduce\experiment.ps1 -RunId offline_formal_check
.\reproduce\experiment.ps1 -Cohort return -RunId offline_return_check
# 本机 Python；其它机器替换解释器路径
& 'C:/Users/Borges/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' -B -m unittest discover -s dataset/WikiSQL_Where/experiment -p test_contracts.py -v
node audit/2026-11-28/merge/verify-integrity.cjs
```

离线预检不证明供应商可达。服务健康 `llmConfigured=true` 只代表配置齐全，不代表密钥有效；真实推理和完整指标须由用户显式执行实验后判断。此前的浏览器合成链路验收记录保留在 `audit/2026-11-28/frontend-chain-fix/`。

## 7. 手动启动已有服务 / 自有数据库

一键启动使用固定 3000/30845/40846，与现有开发代理一致。如需使用自己的 MySQL，在独立终端配置数据库和禁用本地不需要的依赖，再调用正式脚本。该方式无需使用一键数据库实例；不要同时运行两套占用相同端口的后端。

```powershell
# 终端 A；先在自有数据库中创建 where_reproduction 并授权
Set-Location F:\Agent_LAB
# 将下面三个占位值换成本机已有数据库配置；同时覆盖 druid 绑定
$database = @{
    url = 'jdbc:mysql://127.0.0.1:3306/where_reproduction?useSSL=false&serverTimezone=UTC'
    username = 'YOUR_DB_USER'
    password = 'YOUR_DB_PASSWORD'
}
$env:SPRING_APPLICATION_JSON = @{
    spring = @{ datasource = @{ url = $database.url; username = $database.username; password = $database.password; druid = $database }; cache = @{ type = 'none' } }
    eureka = @{ client = @{ enabled = $false } }
} | ConvertTo-Json -Depth 6 -Compress
$env:JAVA_HOME = 'F:\Agent_LAB\tools\jdk8'
.\RSI\rsi-data-spring-boot\core-starter\run-scaffold.ps1 -Profile dev -EnableLlm

# 终端 B；不要在此终端设置 LLM 密钥
Set-Location F:\Agent_LAB\RSI\rsi-data-platform
$env:NEXT_PUBLIC_API_BASE_URL = ''
npm run dev -- --hostname 127.0.0.1 --port 3000
```

两个前台终端均用 Ctrl+C 停止，随后另开根目录终端启动实验。若手动复用一键实例，可先一键启动再停止全部服务，分别用 `stack.ps1 -Action database/backend/frontend` 在三个终端运行；数据库首次初始化仍需先使用 `up`。一键 `down` 不管理这些自行前台启动的进程。

Next 配置是 `output: export`。快捷路径必须用开发服务，因为 `/dataTesting-core` 代理仅在 development 启用；不要把 `npm run start` 作为等价命令。生产静态导出部署需自行提供同源 `/dataTesting-core` 反向代理，再用 `--platform-url` 指向该前端源站。只访问后端健康接口成功不能证明前端代理链成功。

## 8. 常见问题

| 现象 | 检查与处理 |
| --- | --- |
| `check` 提示工具或文件缺失 | 按依赖表准备工具，或设置 `REPRO_*`；勿通过修改算法去绕过 |
| 启动端口被占用 | `stack.ps1 -Action status`；用 `netstat -ano -p tcp` 确认所属进程；只停止确认属于自己的实例 |
| 有旧 `processes.json` | 先执行 `down`；脚本会核对 PID 和创建时间，跳过失效登记；如果是自行启动的服务，自行停止 |
| 数据库初始化不完整 | 查看 `.runtime/mysql/data` 和日志；脚本不会自动删除数据。确认无需要保留的数据后，自行改名留存该目录再初始化 |
| 后端连接远程数据库 / Eureka | 确认使用新启动脚本，或手动同时覆盖 datasource 与 druid datasource，并关闭 eureka；不要仅执行未经本地配置的 dev profile |
| 代理 502、页面 404、连接拒绝 | 同时检查前后端日志；固定后端 30845；确认前端是 `next dev` 且源站为3000，不是只有静态文件的 HTTP 服务 |
| `llmEnabled=false` | 停服务后用 `up -EnableLlm` 重启；runner 默认拒绝执行模型实验 |
| `llmConfigured=false` / 401 / 403 | 检查根 `.env` 的三个键和值以及供应商授权；不要把密钥写进前端或提交进仓库 |
| 浏览器或 Playwright 缺失 | 指定已有模块和已安装 Edge 路径，或在独立工具目录安装固定版本；runner 不自动下载浏览器 |
| `INPUT_REQUIRED` | 请求缺少 execution 任务。当前十题按钮和全量实验脚本均应提供该字段；若出现此状态，请检查是否使用了旧源码或旧交付包 |
| E0 来源文件缺失 | 带齐两个历史 E4 依赖；或明确 `-Arms E1,E2,E3`，不要用旧 Where 结果冒充 E0 |
| 冻结 / 来源 / 续跑校验失败 | 停止核查变更来源；恢复正确材料或新建 run-id，不跳过校验 |
| `next build` 与类型检查 | 本项目原有配置忽略构建期 TS 错误，不能把构建成功描述成全量 `tsc` 无错；快速复现无需额外构建 |

材料中的实际执行记录见 `VERIFICATION.md`。新启动器不接管旧 `.agentlab-run`，旧实验与 `WikiSQL_Where_bak` 保持留存。
