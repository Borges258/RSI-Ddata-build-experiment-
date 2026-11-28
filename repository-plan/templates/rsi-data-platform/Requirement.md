# rsi-data-platform：独立前端

Windows 10/11 x64，使用真实 Next 开发服务运行源码。此仓库已包含本地 flow 包、visual 源码/构建产物、Node 和已锁定的前端依赖包；不需要下载其它项目，也不需要 Java、数据库或模型密钥来打开页面。

1. 下载本仓库完整文件。使用 Git 时先 `git lfs install`、`git lfs pull`，确保 `bundled/` 是实际二进制文件。
2. 双击 `START.cmd`，出现 SUCCESS 后打开 http://127.0.0.1:3000 。第一次会解压本仓库的依赖。
3. 双击 `STOP.cmd` 停止本前端。日志在 `.standalone/logs/`。

命令行：`powershell -NoProfile -ExecutionPolicy Bypass -File .\standalone.ps1 -Action up`。只启动前端，不检查或启动后端，不执行实验。

执行 Where 时另外启动后端仓库到 30845，再在页面点击运行。浏览器仍经原 `/dataTesting-core` 代理进入官方 `/api/engine/flow`；没有新增业务接口。后端没有启动时页面可独立打开，但业务调用无法完成。

`node_horsecoder/@horsecoder/visual-core` 是原 visual 的源码、types 和 dist 快照。发布版只将本地依赖位置改成仓库内部，没有改变页面、先验、Skill 或预置题。`pnpm-lock.yaml` 已同步位置。常规源码安装仍可使用已验证版本 pnpm 按锁文件安装；最快启动路径使用本仓库现有依赖包，不访问 npm 或私有服务。

`.standalone/`、`node_modules/`、`.next/` 是首次启动后本机生成内容，不提交。`bundled/*.zip` 是本仓库必需 LFS 文件，不能排除。


## 环境与版本

Windows 10/11 x64、系统 Windows PowerShell 5.1；放在较短、可写的目录。首次解压依赖需要磁盘空间约 3 GB。服务端口 3000 必须空闲。完整 ZIP 无需 Git；clone 需要 Git/Git LFS，并成功执行 git lfs pull。GitHub Code 页的 Download ZIP 不能代替 Release 完整包。

附带 Node 24.18.0、Next 16.2.6、React 19.2.4、TypeScript 5.9.3、Axios 1.21.1。全部传递依赖以 pnpm-lock.yaml 为准；本地 flow 1.0.3、visual-core 0.3.12 随源码附带。启动使用 Node 运行真实源码，无需 npm、pnpm 安装或手动构建。要重新联网安装时使用兼容该锁文件的 pnpm，保留本地包，不运行升级命令。

页面十题使用浏览器即可，无需 Python/Playwright；需要后端另以 START-LLM.cmd 启动在 30845，模型配置参见后端 Requirement.md。其它配置和日志路径见上文。
