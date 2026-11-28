# rsi-data-spring-boot：独立后端

Windows 10/11 x64。本仓库包含正式 AppStarter 源码、已构建 JAR、Java 8 和 MariaDB 运行包。启动不需要前端、整体实验仓库、主机数据库、Maven 或重新构建。

1. 下载本仓库完整文件。使用 Git 时先 `git lfs install`、`git lfs pull`，确保 `bundled/` 是实际二进制文件。
2. 双击 `START.cmd`，出现 SUCCESS 即启动完成。健康接口：http://127.0.0.1:30845/api/where-prior/health 。
3. 双击 `STOP.cmd` 停止此后端及它的本地数据库。数据与日志保留在 `.standalone/`。

命令行：`powershell -NoProfile -ExecutionPolicy Bypass -File .\standalone.ps1 -Action up`。本地 MariaDB 只监听 127.0.0.1:40846，首次初始化独立空数据目录；不连接开发主机的数据库或注册中心。服务入口仍为官方 `/api/engine/flow` 和原 Facade，不增加 Where 平级业务接口。

默认禁用模型，不执行实验。需要真实业务调用时，复制 `model.env.example` 为本仓库根目录 `.env`，填自己的配置，先 STOP，再使用 `START-LLM.cmd`。执行页面上的十题时再另外启动前端到 3000；密钥只由后端读取。

## 源码与冻结边界

冻结算法、提示词、十阶段顺序及 Skill 字节未改。`algorithm-freeze/where-v1.json` 未改。原校验依赖的前端先验已原字节随仓库存入 `algorithm-freeze/fixtures/`，校验测试在此处查找该文件，仍检查同一哈希，不依赖另一个前端仓库。

源配置和运行 JAR 中的两个历史密码字段已在此发布副本改为环境占位符。JAR 中所有 class 与其它条目保持原字节；它是独立发布版本，不能冒用旧实验 JAR 的 SHA256。原研究工作区和旧 JAR 完全保留。

源码重建使用 Java 8 和 Maven 3.9.9：在此仓库根执行 `mvn clean verify`。非公共依赖的既有 JAR/POM 保存在本仓库 `vendor/maven/`，POM 的 releases 源已指向这个本地目录；其它公共依赖首次构建需访问 Maven 仓库。启动使用 `bundled/core-starter.jar`，重建不会默默替换已验证发布包。需要切换到重建版本时应另做发布和验收。

完整数据集实验的脚本和已完成结果归整体实验仓库；它们不参与本后端启动。历史 `WHERE_ENGINEERING.md` 及实验委托脚本用于解释工程来源，当前独立启动以本 README 和根 `START.cmd` 为准。

`bundled/*.zip`、`bundled/*.jar` 是本仓库必需的 LFS 文件；`.standalone/` 和各模块 `target/` 不提交。


## 环境与版本

Windows 10/11 x64、系统 Windows PowerShell 5.1；放在较短、可写的目录，预留约 1 GB 磁盘空间。端口 30845、40846 必须空闲。完整 ZIP 无需 Git；clone 需要 Git/Git LFS，并成功执行 git lfs pull。GitHub Code 页的 Download ZIP 不能代替 Release 完整包。

附带 Java 8 Temurin 1.8.0_512、MariaDB 10.2.11 和正式 executable JAR。框架为 Spring Boot 2.1.9.RELEASE、Spring Cloud 2.1.3.RELEASE、Flow 0.4.14、MySQL Connector 8.0.17；传递依赖以各 POM 为准。运行无需本机 Java、Maven、Redis、Eureka 或数据库，不需要 Python/Playwright。源码构建需要完整 JDK 8（附带的是运行 JRE）、Maven 3.9.9 及可下载公共依赖的网络。

不需要执行实验时使用 START.cmd；需要模型时先将 model.env.example 复制到仓库根 .env，填写 base_url、api_key、model=gpt-5.6-sol，STOP 后使用 START-LLM.cmd。base_url 使用真实供应商接口前缀（含所需 /v1）；密钥不上传 GitHub。健康检查 READY 表示服务启动完成，不代表已执行模型实验。
