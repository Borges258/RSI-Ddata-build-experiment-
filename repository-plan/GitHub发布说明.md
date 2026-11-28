# GitHub 发布映射

2026-11-28。三个目标均使用 main 分支；后端保留原 Initial commit，不强制推送，不修改原 RSI 子项目的上游远程。

| 目标仓库 | 已审核本地推送目录 | 完整 ZIP（对应仓库 Releases） |
| --- | --- | --- |
| Borges258/rsi-data-spring-boot | publication/push-workspaces/rsi-data-spring-boot | rsi-data-spring-boot-Windows-x64.zip |
| Borges258/rsi-data-platform | publication/push-workspaces/rsi-data-platform | rsi-data-platform-Windows-x64.zip |
| Borges258/RSI-Ddata-build-experiment- | publication/push-workspaces/RSI-Ddata-build-experiment- | RSI-Ddata-build-experiment-Windows-x64.zip |

每个仓库根 README 仅保留 ZIP、clone 快速启动和 Requirement.md 链接；配置、环境、依赖和重建方法统一在 Requirement.md。完整 ZIP 位于本机 publication/packages，带 sha256；不是 GitHub Code 页面自动生成的源码 ZIP。

前后端可各自双击 START.cmd 启动；真实 Where 业务需两端均运行。整体根 START.cmd 启动两个正式项目及本地数据库，START-LLM.cmd 读取根 .env 允许用户随后手动点击原运行按钮。原前端页面源码、算法与 Skill 保持冻结。

整体仓库使用两个已验证独立组件作为 RSI 目录下的正式源码与运行入口；保留第三个 visual 基座、数据、原型比对、历史实验和审计。完整实验 runner 保留原全量入口，不使用独立后端的显式委托脚本。原始配置的四个密码字段仅在发布副本脱敏；旧 JAR/ZIP 及 obsolete-paths.zip 本地留存。前期清单中的 REVIEW 描述针对作者原件，实际发布按脱敏后的独立副本执行。

已完成的历史实验完整留存并标明旧链路。当前 WikiSQL_Where 的 result/reports 仅含 .gitkeep；本次不重跑实验、不调用模型。

prepare_github.py、verify_github.py、commit_github.py 和 github_release.py 分别负责准备、逐字节校验、精确文件清单提交与 Release 附件上传。凭据仅通过 Git 的 credential helper 在内存中用于 GitHub 认证，不写文件或日志。大型运行依赖与数据使用 Git LFS，完整 ZIP 作为 Release 附件。最终验收记录见 validation/github-runtime-verification.json 与 validation/github-verification.json。
