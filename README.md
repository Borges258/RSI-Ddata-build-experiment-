# RSI 三基座与实验

环境与模型配置见 [Requirement.md](Requirement.md)。

**完整 ZIP：**从 [Releases](https://github.com/Borges258/RSI-Ddata-build-experiment-/releases/latest) 下载 `RSI-Ddata-build-experiment-Windows-x64.zip`，解压后双击 `START.cmd`，打开 http://127.0.0.1:3000 。

**clone 源码：**

```powershell
git lfs install
git clone https://github.com/Borges258/RSI-Ddata-build-experiment-.git
cd RSI-Ddata-build-experiment-
git lfs pull
.\START.cmd
```

**运行十题：**按 Requirement 配置根目录 `.env`，双击 `STOP.cmd`、`START-LLM.cmd`，在页面点击“运行”，查看并下载结果。停止服务双击 `STOP.cmd`。

**完整实验复现：**先按 [Requirement.md](Requirement.md) 配置模型和全量驱动，运行 `STOP.cmd`、`START-LLM.cmd`，再在项目根目录执行（每次新实验换一个 RunId）：

```powershell
# 离线预检
pwsh -NoProfile -ExecutionPolicy Bypass -File .\reproduce\experiment.ps1 -RunId where_repro_001
# 正式运行：410 题，E0/E1/E2/E3
pwsh -NoProfile -ExecutionPolicy Bypass -File .\reproduce\experiment.ps1 -RunId where_repro_001 -Execute
```

输出：`dataset/WikiSQL_Where/{result,reports}/where_repro_001`；E0 复用历史 E4，E1–E3 经真实前后端运行。
