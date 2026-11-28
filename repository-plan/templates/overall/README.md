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
