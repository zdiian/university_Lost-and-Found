# 校园失物招领

学生可以在微信小程序里检索校园失物、发布寻物或招领信息、联系发布人并标记找回。管理人员从 Vue 页面维护用户、角色、菜单、分类和公告，查看物品、会话及统计。找物助手通过 Spring AI 调用 DeepSeek，按问题检索物品，登录后可调用发布和标记完成工具。

## 系统如何连接

```mermaid
flowchart LR
  Browser[Vue 管理端] -->|/base 代理| API[Spring Boot]
  Mini[微信小程序] -->|HTTPS 与 SSE| API
  API -->|MyBatis-Plus| SQL[(MySQL)]
  API --> Files[上传目录]
  API -->|临时登录码| WX[微信登录服务]
  API -->|Spring AI| AI[DeepSeek]
```

**技术栈：**

- **前端**：Web 管理端使用 Vue 3、Vite 7、Pinia、Vue Router、Axios、Tailwind CSS、ECharts、wangEditor；微信小程序使用原生 JavaScript、WXML、WXSS。
- **后端**：Java 21、Spring Boot 3.5、Spring Security、JJWT、MyBatis-Plus、Druid、Spring AI（DeepSeek）、MySQL（保存用户、物品和留言等业务数据，上传文件存放在服务器文件系统）。

| 位置 | 用途 |
| --- | --- |
| `springboot/src/main/java/com/fast` | 系统管理、内容、物品、消息、统计和 AI 服务 |
| `springboot/src/main/resources` | Spring 配置、环境加载注册、MyBatis 映射 |
| `vue/src` | 网页、路由、状态、组件和 API |
| `wx/pages`、`wx/api`、`wx/utils` | 小程序页面、接口和请求封装 |
| `lost-items-init.sql` | 只用于空库的建表和基础数据 |
| `database/migrations` | 旧库增量脚本和独立密码迁移工具 |
| `scripts` | 小程序静态检查、临时数据库验收 |
| `docs` | [接口与联调](docs/API.md)、[表结构与迁移](docs/DATABASE.md) |
| `file/` | 本地上传目录，默认按项目根目录解析 |

## 启动已有环境

已有本机配置时，保留根目录 `.env`、两个微信项目配置、`wx/config.local.js` 和 Vue 的本地环境文件。先确认 MySQL 已启动。打开两个终端，均从项目根目录开始。

**后端**

```sh
cd springboot
mvn spring-boot:run
```

**网页**

```sh
cd vue
npm run dev
```

如果 Maven 的运行插件尚未缓存，可以改用已验证的 Java 启动方式。在 `springboot` 下执行下列 PowerShell 命令。Linux 上使用 `:` 分隔类路径。

```powershell
mvn compile org.apache.maven.plugins:maven-dependency-plugin:3.7.0:build-classpath "-Dmdep.outputFile=target/classpath.txt"
$deps = (Get-Content -LiteralPath target/classpath.txt -Raw).Trim()
java -cp "target/classes;$deps" com.fast.SpringbootApplication
```

开发页面默认在 [本机登录页](http://localhost:90/login)，后端默认监听 8080。访问 [公开分类接口](http://localhost:8080/content/category/selectCategoryAll) 应看到业务码 200。再访问 [代理后的同一接口](http://localhost:90/base/content/category/selectCategoryAll) 比较返回。如果只启动后端，根路径需要登录，返回 401 属正常情况。

## 第一次从干净目录启动

准备 JDK 21、Maven 3.9、MySQL 8 或兼容版本、Node.js 22.13 或兼容 Vite 7 的新版 Node.js、npm 和微信开发者工具。第一次构建需要可用的依赖源或完整缓存。以下复制命令仅用于尚无本地文件的目录。

```powershell
Copy-Item -LiteralPath .env.example -Destination .env
Copy-Item -LiteralPath wx/project.config.example.json -Destination wx/project.config.json
Copy-Item -LiteralPath wx/config.example.js -Destination wx/config.local.js
```

Linux 可使用 `cp -n` 复制同名模板。只使用网页时可以暂缓复制微信客户端文件。后端仍会检查所有必填变量。

1. 由数据库管理员创建独立的空库和业务账号，字符集选 `utf8mb4`。以模板库名为例，在项目根目录运行 `mysql -u <建库账号> -p lost_found`，进入 MySQL 后执行 `SOURCE lost-items-init.sql`。密码由客户端交互读取。已有业务库跳过这一步。
2. 按下表填写根目录 `.env`。请把原有凭据留在本地。生产环境通过进程环境提供配置。
3. 在 `vue` 下执行一次 `npm ci`，再按上节启动后端和网页。
4. 空库没有默认用户。用本机 API 客户端向 `POST /register` 提交 `userName` 和 `password`。新用户始终为普通用户。首次管理账号由获授权的数据库管理员核实用户 ID 后，将该条记录的 `role_id` 设置为 1，再重新登录。不要开放自选角色注册。
5. 用微信开发者工具导入 `wx` 目录，配置本机 AppID 和地址。开发者工具可自行生成 `project.private.config.json`。

## 调整本机配置

`LocalEnvironment` 通过 Spring Boot 的 `EnvironmentPostProcessor` 加载根目录 `.env`。在项目根目录或 `springboot` 目录启动均可。进程环境变量优先。文件使用 UTF-8，每行 `KEY=value`，不要加引号或行尾注释。修改后重启后端。空项会在启动时按变量名提示，不要把包含值的文件贴到工单或聊天。

| 变量 | 填写方式 |
| --- | --- |
| `DB_HOST`、`DB_PORT`、`DB_NAME` | MySQL 主机、端口、JDBC 库名。库名有空格时在 JDBC 路径中写成 `%20` |
| `DB_USERNAME`、`DB_PASSWORD` | MySQL 业务账号及密码，与网页登录账号分开管理 |
| `DB_PARAMS` | JDBC 查询参数，省略开头的问号。部署时按服务器配置 TLS 和证书校验 |
| `JWT_SECRET` | 独立随机签名密钥，至少 32 个 UTF-8 字节。轮换后所有人需要重新登录 |
| `DEEPSEEK_API_KEY` | DeepSeek 服务端凭据 |
| `WX_APPID`、`WX_SECRET` | 后端换取微信身份所需。AppID 与本机微信项目相同，AppSecret 仅供后端使用 |
| `SERVER_PORT` | 后端端口。变化后同步检查 Vite 代理和小程序开发地址 |
| `FILE_UPLOAD_PATH` | 例如 `./file`，部署时建议指向独立持久目录。不要指向源码、备份或凭据目录 |

Spring Security 默认内存用户已停用。旧环境中的 `LEGACY_SECURITY_*` 只作本地留存，应用不会读取。后台管理身份来自数据库角色。

### 前端与微信联调

Vue 默认请求 `/base`，开发代理移除该前缀后转发到后端。可参照 `vue/.env.example` 在 `vue/.env.development` 或 `vue/.env.production` 中覆盖 `VITE_APP_BASE_API`。开发代理的目标由 `VITE_PROXY_TARGET` 配置。修改后重启 Vite 或重新构建。所有 `VITE_*` 均按公开值处理。

微信的 `project.config.json` 中用自己的 AppID 替换游客标识。在 `config.local.js` 中填写 `development` 和 `production`。开发版走前者，体验版和正式版要求后者为 HTTPS。真机上的 localhost 指向手机自身，需要更换为可达地址，并配置小程序的 request 和 uploadFile 合法域名。没有真实服务地址时保持生产地址为空，程序会明确提示。不要将根目录 `.env` 放入客户端。

## 验证、构建与部署

以下步骤从根目录执行。隔离测试另需 Python 3.10+，以及 PATH 中的 `mysqld` 和 `mysql`。使用允许启动临时 MySQL 的普通本机开发账户。

```sh
mvn -f springboot/pom.xml compile org.apache.maven.plugins:maven-dependency-plugin:3.7.0:build-classpath "-Dmdep.outputFile=target/classpath.txt"
node scripts/check-wx.cjs
python scripts/verify.py
npm --prefix vue run build
```

测试会在项目内创建独立临时数据目录，使用回环地址和随机端口，校验空库、迁移回滚与重跑、原密码登录、改密、JWT、管理权限、物品归属、留言、上传和 SSE 的本地分支。不会连接开发库或请求外部 AI。小程序静态检查不能代替真机授权测试。

部署后端可在 `springboot` 目录运行 `mvn package`，再执行 `java -jar target/springboot-0.0.1-SNAPSHOT.jar`。部署到 Linux 或 Docker 时使用 Java 21 运行环境，仅复制构建好的 JAR，注入上表变量，挂载持久上传目录。容器内的数据库主机填可达的数据库服务名。不要把整个项目作为公开静态目录。此仓库不包含预构建镜像。

静态站点使用 `vue/dist`。为 Vue History 路由配置回退到 `index.html`，将 `/base/` 反代至后端并去掉前缀。为 SSE 禁用代理缓冲，读取超时应长于 60 秒。按上传限制设置代理请求大小，并在入口启用 HTTPS。

## 常见问题与安全注意事项

- **原密码为什么无法登录？** 旧 JWT 已失效，需要重新登录。旧库必须先完成一次密码迁移。迁移工具不随应用启动执行，操作前阅读[迁移说明](docs/DATABASE.md)。管理员编辑用户时密码框留空会保留密码。
- **后端提示缺配置或连不上库？** 检查工作目录、文件名、同名系统变量、MySQL 服务和业务账号授权。不要把密码或完整连接串写进日志。
- **微信授权或 AI 不工作？** 核对 AppID 配对、合法域名、服务权限和网络。外部服务未配置时仅能完成本地分支测试。
- **哪些内容可以公开？** 仅提交模板和初始化脚本。真实配置、测试登录文件、上传内容、数据库导出、部署包、`.private/` 和构建产物均留在本机。发布前检查 `git status --short` 及候选文件内容。若凭据曾公开，请在对应服务轮换。
- **运行中的数据如何保护？** 物品详情、列表及上传链接按现有业务公开，发布者应避免填写非必要个人信息。AI 请求可能携带用户输入，不能输入登录凭据。公网部署前对认证、上传、AI 和浏览量接口设置限流，审核富文本与文件内容。
- **令牌怎样失效？** 签名令牌有效期为 7 天，服务端每次重新读取用户角色。退出和改密撤销记录仅在单进程内存中保存。重启或多实例环境需要共享持久化撤销机制，或轮换签名密钥使历史令牌统一失效。
