# rsi-data-spring-boot

环境与配置见 [Requirement.md](Requirement.md)。

**完整 ZIP：**从 [Releases](https://github.com/Borges258/rsi-data-spring-boot/releases/latest) 下载 `rsi-data-spring-boot-Windows-x64.zip`，解压后双击 `START.cmd`。健康检查：http://127.0.0.1:30845/api/where-prior/health 。

**clone 源码：**

```powershell
git lfs install
git clone https://github.com/Borges258/rsi-data-spring-boot.git
cd rsi-data-spring-boot
git lfs pull
.\START.cmd
```

停止服务双击 `STOP.cmd`。
