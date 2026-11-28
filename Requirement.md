# 环境与复现

## 快速启动条件

Windows 10/11 x64、系统自带 Windows PowerShell 5.1。解压到较短、可写的本地目录（例如 `D:\RSI`），预留约 8 GB 磁盘空间。前端 3000、后端 30845、本地数据库 40846 端口需要空闲。

完整 ZIP 含全部源码、实际运行依赖、数据集和已完成实验。Git clone 方式需要 Git 与 Git LFS；`git lfs pull` 必须成功取得实际对象。GitHub 的 **Code → Download ZIP** 不代替 Releases 中的完整运行 ZIP。

已附 Node 24.18.0、Java 8（Temurin 1.8.0_512）、MariaDB 10.2.11、前端锁定依赖和正式后端 JAR。启动无需安装 Node、Java、Maven、npm/pnpm，无需主机数据库、Redis 或 Eureka。各组件只使用自己 `.standalone/` 下首次初始化的本地数据库、运行时与日志，允许换盘符和目录。

`START.cmd` 启动真实 Next 源码服务和正式 AppStarter；默认关闭 LLM。`STOP.cmd` 停止本启动器登记的服务，保留本机数据。`STATUS.cmd` 查看状态。单独启动任一端可进入相应 `RSI/rsi-data-platform` 或 `RSI/rsi-data-spring-boot` 双击其 `START.cmd`，它们都有自己的 README 和 Requirement。visual 是画布库，无独立服务端口。

## 点击运行十题

1. 将 `reproduce/model.env.example` 复制到项目根目录 `.env`，填写自己的供应商配置：

   ```dotenv
   base_url=https://你的供应商接口前缀/v1
   api_key=你的密钥
   model=gpt-5.6-sol
   ```

2. 双击 `STOP.cmd`，再双击 `START-LLM.cmd`；打开 http://127.0.0.1:3000 。
3. 点击原页面“运行”，执行预置的十类历史成功金标题；结束后在结果弹窗查看、下载结果。

启动服务不执行实验；点击“运行”才会产生真实模型请求和费用。密钥只由后端读取。`base_url` 应包含供应商实际前缀；不会自动补 `/v1`。`api_key` 兼容 `apikey`。模型、先验、Skill 与实验参数保持冻结。

链路是原页面/画布 → 原 flowRun/Axios → `/dataTesting-core/api/engine/flow` → 前端开发代理 → 正式后端 `/api/engine/flow` → FLOW_RUN → 已注册 Where 能力 → core-core/core-integration → LLM。没有新建平级 Where 业务接口，交付的前端直接运行源码。

## 全量实验（由使用者手动启动）

除上述服务外，安装 Python 3.11+、PowerShell 7、Microsoft Edge，以及 Playwright 1.62.1。Python runner 只用标准库，无需 pip 包。仅全量浏览器驱动需要 Playwright，页面十题不需要它。

准备全量驱动时还需本机 Node/npm，在项目根目录的 PowerShell 7 执行：

```powershell
npm install --prefix .\reproduce\.runtime\browser --no-audit --no-fund playwright@1.62.1
$env:REPRO_PLAYWRIGHT = "$PWD/reproduce/.runtime/browser/node_modules/playwright"
# Python 不在 PATH 时指定实际位置
# $env:REPRO_PYTHON = 'D:/tools/python/python.exe'
# Edge 不在默认位置时指定实际位置
# $env:REPRO_BROWSER = 'D:/tools/Edge/msedge.exe'

# 离线预检，不发模型请求、不写实验结果
pwsh -NoProfile -ExecutionPolicy Bypass -File .\reproduce\experiment.ps1 -RunId where_new_001

# 已使用 START-LLM.cmd 启动后，执行全量实验
pwsh -NoProfile -ExecutionPolicy Bypass -File .\reproduce\experiment.ps1 -RunId where_new_001 -Execute
```

Playwright 不需要下载 Chromium；驱动使用本机 Edge。默认正式集 410 题、E0/E1/E2/E3、并发 2；E0 复用冻结 E4 历史预测，E1/E2/E3 通过真实浏览器前端调用官方后端。每次新实验使用新的 RunId；同 RunId 是输入严格一致时的续跑。结果写 `dataset/WikiSQL_Where/result/<RunId>`，报告写同级 `reports`。回归参数见 `reproduce/experiment.ps1` 及 `dataset/WikiSQL_Where/experiment/README.md`。

## 数据、历史结果与发布边界

`dataset/WikiSQL_Where/data` 是当前正式集；其 `result`、`reports` 发布时为空，仅放 `.gitkeep`。已完成的旧实验完整保留在 `dataset/WikiSQL_Where_bak/result/formal_where_20261127`（E0–E3 各 410 题）、`dataset/WikiSQL_Where_return/result/retention_return_20261127`（E1–E3 各 400 题）及相应 reports。完整 SQL 基线在 `dataset/WikiSQL/results/formal_test/test`。这些历史结果属于原运行链路，不能当作新页面链路的实测结果。

前端 app/src/public、冻结算法清单及 29 项冻结输入、2914 项历史材料均按原字节留存。发布副本的四个历史源码配置密码字段改为环境占位符；发布 JAR 仅两个配置条目脱敏，class 不变。`Absolute_Prototype` 因配置脱敏不再宣称整个目录逐字节相同。真实 `.env`、原数据库、缓存、Git 嵌套元数据、含旧配置密码的旧 ZIP/JAR 均未发布。原材料仍留在作者工作区。

## 源码重建

后端使用 Java 8、Maven 3.9.9，在 `RSI/rsi-data-spring-boot` 执行 `mvn clean verify`。非公共依赖随 `vendor/maven` 附带；公共依赖首次构建需要联网。启动器使用 `bundled/core-starter.jar`，不会自动将新构建冒充已验证发布 JAR。

前端 Next 16.2.6、React 19.2.4、TypeScript 5.9.3、Axios 1.21.1；依赖以本仓库 package.json/pnpm-lock.yaml 和本地 flow/visual 为准。源码重装需要兼容锁文件的 pnpm 及 npm 网络；最快启动直接使用附带依赖。详细组件依赖见各自 Requirement。

原工作区说明与审计仍保留在 `reproduce/README.md`、`audit`、`repository-plan` 中；其中作者本机路径和旧交付包名属于历史记录，当前发布启动以本文件和根 START 入口为准。没有在发布准备过程中启动模型实验。
