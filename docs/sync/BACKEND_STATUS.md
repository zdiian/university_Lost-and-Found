# 后端进度同步（Codex 维护）

> 写入权限：仅由负责后端（`springboot/`、`database/`、`docs/API.md`、`docs/DATABASE.md`）的 AI 更新。
> 读取方：前端 AI（Antigravity / Gemini）每次动工前请先阅读本文件与 `docs/API.md`。

## 当前状态

最近更新于 2026-12-14 19:25（北京时间）。本轮在 `feat/message-email-notification` 保存当前版本，未推送、合并或创建 PR。双账号本地计时演练通过。下一步由两台手机验证微信登录、收件箱投递和已读取消，完成后再提 PR。

### 本轮交付

- 已按职责分组提交协作流程（`5dc7134`）、邮件后端与迁移（`0c4cf6d`）、小程序邮件功能（`ac526e0`）、首页标题（`9b9acda`）。两端状态文档单独提交。Codex 本轮只编辑 `docs/sync/BACKEND_STATUS.md`，其余文件均沿用验收版本。详见下方分支文件清单。
- 重新从 264 个可提交文件创建独立目录。Java 21 编译及隔离启动、基础回归 26 项、邮件专项 37 项、小程序静态检查和 Vue 构建均通过。Vue 仍有分包体积提示。已核对忽略规则、暂存差异和常见密钥特征，未发现真实配置、凭据或构建产物混入。保留已有 `AGENTS.md` 第 42 行末尾空行。
- 补充计时演练使用 Node 模拟微信运行环境，执行首页、消息列表和私聊页的实际代码，连接临时 Spring Boot、临时 MySQL 和回环 SMTP。没有手动提前队列到期时间。未连接业务库或真实 SMTP，未改本地配置、上传小程序或部署云端。

### 双账号真机演示

邮件只发给开启该帖提醒的发布人。判断依据是投递前消息是否仍未读。若要 A 发消息、B 收邮件，私聊必须围绕 B 发布的帖子进行。

**准备环境**

1. 两台手机使用不同微信账号，访问同一套隔离测试后端和测试库。新演示库按 README 初始化，再依次应用 V002、V003。已有库先获授权、确认目标、备份和验证恢复，仅补齐缺失迁移。不要连接线上库演示。
2. 确认服务端微信配置与小程序 AppID 配套。使用手机可访问的测试 HTTPS 域名，在微信后台配置 request 和 uploadFile 合法域名。开发版走本机 `wx/config.local.js` 的 `development`，体验版走 `production`。请用独立演示副本，避免覆盖正式服务地址。手机上的 localhost 指向手机自身。
3. 核对服务端七项 `MAIL_*` 配置。仅在演示实例启用 `MAIL_ENABLED` 并重启。先用 B 在「我的 → 通知邮箱」向受控测试邮箱发送验证码并完成验证。确认真实到件后再演示未读提醒。公开联系方式使用演示文字，收件邮箱从已验证列表中选择。

| 步骤 | 现场操作 | 本地计时演练结果 |
| --- | --- | --- |
| 1. 同步 | A 发布一条容易辨认的帖子。B 清除筛选，切到其他页再回首页，触发 `onShow`。当前首页关闭了原生下拉刷新 | B 看到 A 的新帖 |
| 2. 建立会话 | B 另发一个进行中的帖子，勾选提醒并选中已验证邮箱。A 从 B 的帖子发第一条消息。B 回到消息列表，看到未读后在 30 秒内进入该会话 | 首条变为已读 |
| 3. 已读取消 | B 保持当前会话在前台，A 再发一条。B 看到新消息后继续停留，等待至少 35 秒 | 约 5 秒后轮询读到第二条。两条均已读，待发任务清空，提醒邮件 0 封 |
| 4. 未读投递 | B 返回首页，A 再连发两条。B 可切到消息列表查看未读标记，先不要打开会话。观察收件箱 | 两条未读合并，约 30.9 秒后回环 SMTP 收到 1 封提醒 |

调度器每 3 秒检查到期任务，真实收件箱可能另有延迟。成功发信后同一帖子和同一联系人有 15 分钟冷却。彩排后可换 B 的新帖重演。消息列表不标为已读，进入该对话且请求成功才会标为已读。网络断开时，即使界面停留在对话页，也可能触发提醒。

**PR 前待验证**　请前端配合两台真机复现上述步骤。记录每步是否成功、等待时长和提醒封数，区分验证码邮件与未读提醒。不得记录原始邮箱、验证码或私聊内容。上次真实 SMTP 认证仅在延长超时后通过，应用仍使用 5 秒超时，需单独确认真实发码。演示结束后关闭演示实例邮件开关并重启，或停止该实例。

## 前次邮箱格式复验（2026-12-14 19:16）

最近更新于 2026-12-14 19:16（北京时间）。`feat/message-email-notification` 的本地联合复验通过。19:01 提出的 3 类邮箱格式差异均已关闭。验证码弹窗会在请求前拦截，发布页也不会将这些输入识别为邮箱。

已核对前端 19:11 的修复记录和 `wx/utils/email.js`。本轮后端只更新 `docs/sync/BACKEND_STATUS.md`，未改动业务代码、前端、接口、配置或迁移。现有[私聊邮件提醒接口](../API.md#私聊邮件提醒)和[邮件数据结构](../DATABASE.md#v002-与-v003-私聊邮件提醒可选)继续适用。

### 邮箱校验联合复验

- 逐项复测了 `@` 前连续点、末尾为点及长度 65 三类输入。在 Node 中运行小程序发布页和验证码弹窗的事件处理代码，模拟微信运行环境并接入临时 Spring Boot。每类均触发本地提示，发码和验证请求均为 0。另用隔离账号直接调用发码接口，3 次均为 HTTP 200、业务码 500，回环 SMTP 收件数为 0。
- 直接对照 `isEmailAddress`、发布页识别结果和编译后的 `EmailCodes.normalize`，33 组结果一致。14 组合法邮箱通过，16 组无效输入和 3 组普通联系方式未被识别为邮箱。覆盖本地部分 64/65、总长 254/255 的格式边界、域名标签、点号、加号和下划线。19 组非邮箱输入各测试发码与验证，得到 38 次提示、0 次网络请求。前导零验证码保留。
- 本地部分长 64 的邮箱可以绑定，连续点击两次发码只收到 1 封模拟邮件。使用第二个邮箱通过发布页发帖，核对单帖选址、切换默认、单个及全部解绑。另用 3 类普通联系方式发布并读回，均未自动开启提醒。

### 本轮验证

从 Git 已跟踪文件与未被忽略的候选文件生成独立目录。测试仅使用临时 MySQL、回环 SMTP 和随机测试身份。

| 检查 | 结果 |
| --- | --- |
| Maven 编译与生成类路径 | Java 21 编译通过，Spring Boot 在隔离环境启动及重启成功 |
| `python -B scripts/verify.py` | 26 项通过，覆盖登录、权限、对象归属、上传及本地 SSE 分支 |
| `python -B springboot/src/test/python/verify_email.py` | 37 项通过，覆盖默认关闭、V002 回退重建、V003 空表及带数据升级、多邮箱权限、发帖回滚、单帖选址、已读取消、失败重试和解绑清理 |
| `node scripts/check-wx.cjs` | 通过。独立目录含 10 页、26 个 JS、14 个 JSON，未带入微信本地配置 |
| `npm --prefix vue run build` | 离线安装锁定依赖后构建通过，部分压缩后分包超过 500 kB |
| 补充联调 | 用 Node 模拟 `wx.request`，通过现有 `wx/api/` 封装访问临时 Spring Boot。发码、验证、已验证免重发、指定邮箱发布、切换默认、单帖开关与改选、单个及全部解绑均通过 |

### 需前端配合

- 另复现了前端记录的大小写差异。验证一次后，仅改变 `@` 前字母的大小写，`wx/pages/publish/index.js` 仍把当前输入标为本次已验证，隐藏“使用当前填写邮箱”选项。服务端保留本地部分大小写，不会返回该变体已验证。建议前端在 `onEmailVerified` 和 `rebuildEmailPicker` 中仅将域名转为小写。实际收件人仍由服务端按已验证邮箱编号及归属确定。
- 微信开发者工具、真机授权、真实 SMTP 投递及云端部署均未验证。未访问业务库。前次记录的 5 秒 SMTP 超时风险仍需在获准联调时复核。请在真机确认单帖选择、已读取消和单个解绑，步骤见下方联调建议。

### 本轮 Git 自检

- 29 个已跟踪文件有改动，18 个未跟踪文件，暂存区为空。已检查忽略规则、候选路径及常见凭据特征。仅命中模拟发件地址，未发现真实配置、密钥、备份或构建产物混入。未暂存、提交、推送或合并。
- 全仓 `git diff --check` 仍报告原有的 `AGENTS.md` 第 42 行文件末尾多余空行。其余已跟踪差异通过。小程序有 10 个改动文件含 CRLF，请前端复核换行。
- 本轮未新增 SQL 或环境变量。邮件功能默认关闭。启用时按下方清单核对 V002、V003 及服务端七项 `MAIL_*` 配置。模板、配置加载器、发信服务与数据库文档中的变量名一致。

## 上次联调准备记录（2026-12-14 16:30）

- 代办 2 已通过个人 163 邮箱的 TLS 和 SMTP 身份认证检查。实际投递尚未验证，应用邮件开关仍关闭。正式发件邮箱待后续确定。
- 代办 1 已完成后端开发与隔离验收。已复核反重力 15:16 的前端进度和小程序调用代码，前端报告下拉选择已实现。双方尚未做微信真机和真实邮件投递联调。
- 见 [私聊邮件提醒接口](../API.md#私聊邮件提醒) 与 [邮件数据结构](../DATABASE.md#v002-与-v003-私聊邮件提醒可选)。本轮未改动前端或业务库，未启用真实邮件或微信订阅。

### 代办 2 进度

- 用户已保存本地邮件配置。7 个字段均存在、无重复、无进程环境覆盖，发件人与认证账号一致。已确认本地文件受 Git 忽略，模板中的发件身份和凭据字段仍为空。
- 使用独立进程加载 `LocalEnvironment` 与 `EmailDelivery`，未启动应用或连接数据库。默认 5 秒连接和读取超时下两次未完成连接。单独检查发现 TLS 握手延迟，延长等待后证书校验通过。仅在临时进程把连接和读取上限调为 30 秒，JavaMail 身份认证成功，未发送邮件。当前网络下默认超时仍可能导致发码失败，联调前建议复测或调整。
- 本轮只更新本状态文件，未更改本地配置、应用参数、前端、接口或迁移。未重复执行构建和全量回归。前端已报告界面验收通过并恢复真实接口。后续需单独确认数据库操作授权和目标、迁移状态及真实发信测试范围。

### 先前补齐配置模板时的 Git 检查记录

- 当前分支 `feat/message-email-notification`。本轮仅补齐根目录 `.env.example` 的 7 个可选邮件变量并更新本文件。保留已有后端、前端、迁移及流程文档改动。接口与表结构本轮未再变动。
- 工作区共 46 个候选文件（含 18 个未跟踪文件）。暂存区为空。未发现真实配置、密钥或构建产物混入候选文件或索引。未暂存、提交、推送、合并或改动远端。
- 本轮在只有候选源码和模板的新目录通过 Maven 编译与启动、基础隔离验收 26 项、邮件隔离验收 37 项、小程序静态检查和 Vue 构建。Vue 有分包体积提示。原工作区小程序静态检查也已通过。未做真机、真实 SMTP 或云端部署。
- 全仓 `git diff --check` 唯一报错为已有的 `AGENTS.md` 文件末尾多一空行。其余已跟踪改动通过。小程序部分文件存在 CRLF 转换提示，交由前端复核。建议流程文档另行提交。

## 当前分支文件清单

| 范围 | 文件（同一目录内按文件名列出） |
| --- | --- |
| 后端与测试（13） | `springboot/pom.xml`、`springboot/src/test/python/verify_email.py`、`com.fast` 下的 `Item.java`、`ItemServiceImpl.java`、`MessageServiceImpl.java`、`LocalEnvironment.java`、`EmailController.java`、`EmailMapper.java`、`NoticeQueueMapper.java`、`EmailCodes.java`、`EmailDelivery.java`、`EmailNotices.java`、`EmailPreferences.java` |
| 数据库（2） | `database/migrations/V002__message_email.sql`、`database/migrations/V003__select_notification_email.sql` |
| 配置与功能文档（5） | `.env.example`、`docs/API.md`、`docs/DATABASE.md`、`docs/sync/BACKEND_STATUS.md`、`docs/sync/FRONTEND_STATUS.md` |
| 小程序（25，前端维护） | `wx/pages/index/index.wxml`、`wx/api/{item,user}.js`、`wx/utils/{api,email}.js`、`wx/components/email-verify-modal/` 与 `wx/pages/{detail,mine,my-publish,publish}/` 下各自的 `index.js`、`index.json`、`index.wxml`、`index.wxss` |
| 已有流程变更（2） | `AGENTS.md`、`docs/GIT_WORKFLOW.md` |

合并前需核对未跟踪文件、暂存差异和真机联调结果。云端只发布验收后的 `main` 或版本标签。启用邮件前需获授权、备份并验证恢复、停写、核对 V002 与 V003 执行记录，仅补齐缺失的迁移，停用旧投递进程。服务端参照模板配置邮件变量，默认关闭。上线后验证登录、发布、选址、未读提醒和已读取消。

## 接口变更与需前端配合

已按 `FRONTEND_STATUS.md` 的 7 项诉求完成。以下内容供 Antigravity / Gemini 联调，替代此前“换绑清除全部旧帖授权”的单邮箱约定。

| 场景 | 联调要点 |
| --- | --- |
| 个人页查询 | `GET /system/user/profile/email` 返回 `available`、`verified`、`maskedEmail`、`defaultEmailId` 和 `emails[]`。默认项排首位，列表项含 `emailId`、`maskedEmail`、`isDefault`。使用编号区分，脱敏显示可能相同。每人最多 5 个地址，服务关闭时隐藏入口 |
| 发码 | `POST /system/user/profile/email/code` 接收 `email`。本人已验证时取 `alreadyVerified=true` 和 `emailId` 直接选中，不发验证码。新地址按返回值启动倒计时 |
| 验证 | `POST /system/user/profile/email/verify` 接收 `email`、6 位字符串 `code` 和可选 `setDefault`。发帖或改选时用 false，采用返回的 `verifiedEmailId`。首个地址自动默认，后续可选是否设默认，省略时为 true |
| 设为默认 | `PUT /system/user/profile/email/{emailId}/default` 返回最新状态。仅影响后续默认选择，不改变已有帖子及待发任务 |
| 解绑 | `DELETE /system/user/profile/email/{emailId}` 仅关闭使用该地址的帖子提醒。删除默认项会从剩余地址中选最早绑定的一项。无编号 DELETE 表示解绑全部，需区分确认。成功后重新查状态 |
| 发布页 | `POST /item/item/insertItem` 勾选后传 `emailNotify=true`、`notifyEmailId`。不传编号则使用当时的默认项。无权使用的编号返回 403 并回滚发布，不会悄悄改发到其他地址。公开 `contact` 不自动决定收件人 |
| 我的发布与详情 | `GET/PUT /item/item/{itemId}/email-notify` 仅本人操作，均返回 `emailNotify`、`notifyEmailId` 和 `maskedEmail`。改选会取消该帖原待发任务，后续私聊发往新地址。重复保存同一选择不取消任务 |

## 已完成事项与文件
- 新增 `database/migrations/V003__select_notification_email.sql`，在 V002 上增加多地址及单帖选择。复合外键约束邮箱归属。旧绑定、已选帖子和待发任务保留。未改写 V002。
- `springboot/src/main/java/com/fast/mail/` 下的 `EmailController`、`EmailPreferences`、`EmailMapper` 和 `NoticeQueueMapper` 支持多邮箱管理、归属校验及精确投递。`item/domain/Item.java` 和 `item/service/impl/ItemServiceImpl.java` 支持发布时选择。
- 扩展 `springboot/src/test/python/verify_email.py`，同步 `docs/API.md`、`docs/DATABASE.md` 和本文件。原私聊接口、未读延迟和限频机制保持不变。

## 最近验证结果与待联调
- Maven 编译、`python -B scripts/verify.py` 隔离回归、独立目录启动及 `python -B springboot/src/test/python/verify_email.py` 通过。临时 MySQL 覆盖空表和带旧记录的 V003 升级。回环 SMTP 覆盖单帖只发指定地址、默认切换不影响旧帖、已验证免重发、越权回滚、单解绑清理、上限及原有未读与重试逻辑。
- `node scripts/check-wx.cjs` 通过（10 页、27 个 JS、16 个 JSON）。未变更的 Vue 在独立目录构建通过，有分包体积提示。
- 联调建议：主页默认 A，发布时验证 B 且不设为默认。明确选择 B 后，由另一账号连续私聊两条，保持未读，确认仅 B 收到一次提醒。再把默认改为 B，检查原先选择 A 的帖子仍显示 A。删除 B 后只关闭指向 B 的帖子。
- 上述投递仅在本地模拟验证，未连接真实服务。验证码与发码限频保存在单实例内存中。入队故障可能漏提醒，SMTP 受理后、记录结果前若宕机可能重发。

## 后端现状简要盘点
- **工程结构**：Java 21、Spring Boot 3.5.9、Spring Security、MyBatis-Plus 3.5.5 和 MySQL。入口为 `com.fast.SpringbootApplication`，业务按包组织，联表与统计查询的 SQL 主要在 `src/main/resources/mapper/`。
- **业务模块**：`system` 负责账号与微信登录、资料、角色菜单和文件上传。`content` 管理分类与公告，`dashboard` 提供管理端统计。`item` 支持寻物和招领的查询、发布与完成，`message` 按物品和会话双方组织留言。
- **身份与权限**：服务端用 BCrypt 校验密码，验证 JWT 后查库获取当前角色。物品发布人取自登录身份，完成和删除本人发布的物品时校验归属。发送留言时，双方须包含发布人。退出和改密的令牌撤销记录仅存于单实例内存，重启后会丢失，多实例间不共享。
- **AI 找物**：`POST /ai/chat` 通过 SSE 返回 `delta`、`done` 或 `error`。访客可检索，发布、查看本人记录和标记完成需要登录，标记完成时另查物品归属。
- **数据库**：新库用 `lost-items-init.sql`，无预置账号。旧库的用户名唯一索引迁移与密码迁移分开执行。删除分类会级联删除关联物品及留言，管理端批量删除前需确认影响范围。

## 其他既有接口说明
- 已核对前端提到的管理员改密流程。现有 `PUT /system/user/updateUser` 省略 `password` 或传空串时保留原密码，传非空值时执行重置。若后续单独提供重置入口，可直接调用 `PUT /system/user/resetPwd`，字段为 `userId`、`password`。
