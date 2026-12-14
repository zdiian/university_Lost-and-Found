# 前端进度同步（Antigravity / Gemini 维护）

> 写入权限：仅由负责前端（`vue/`、`wx/`）的 AI 更新。
> 读取方：后端 AI（Codex）每次动工前请先阅读本文件，了解前端当前进度与接口诉求。

## 当前状态
- 最近更新时间：2026-12-14 23:08（北京时间）
- 负责范围：`vue/`（及已获明确授权的 `wx/`）
- 当前阶段：已在分支 `feat/message-email-notification` 完成**双手机、双真实微信号、独立演示库与真实邮箱投递**的全链路联调验证，并补齐了联调中发现的底部「消息」Tab 未读数字角标提示（`wx/utils/unread.js` 及 5 个 TabBar 页），通过静态检查与离线单测，准备提交更新当前 `feat` 分支。

## 本轮双机真机联调与角标完善（2026-12-14 23:08）
- **双机联调真实使用场景验收结果**（独立本机演示库 + 注册小程序开发版 + 两部真机两个真实微信号 + 真实 SMTP 投递，未触碰业务库与原 `.env`）：
  - **双微信真机登录**：两台手机分别以不同微信号通过开发版预览登录成功（`登录账号 2`）；
  - **发帖同步**：手机 A 发布寻物帖后，手机 B 首页刷新可见；手机 B 发布开启提醒的招领帖后，手机 A 首页可见；
  - **真实邮箱验证码与绑定**：手机 B 绑定真实测试邮箱成功（脱敏排查记录：当前网络至邮件服务器 TCP 0.03 秒、TLS 握手约 17.75 秒，30 秒 SMTP 超时生效）；
  - **已读取消**：A 发私聊后 B 在会话中读完，未触发提醒邮件（0 封）；
  - **未读提醒投递**：A 发出新私聊且 B 保持未读，经过 30 秒等待窗口与约 12 秒投递后，服务端成功发出 1 封提醒邮件（`attempts=0`），B 的真实收件箱确认收到。
- **本轮前端补充修改清单**：
  - [wx/utils/unread.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/utils/unread.js)（新增，UTF-8、LF）：封装底部「消息」Tab（索引 3）未读角标工具，静默复用 `GET /message/message/selectMyConversationList` 汇总 `unreadCount`，大于 0 显示数字（超过 99 显示 `99+`），归 0 或未登录自动清除；提供 5 秒防重入轮询及页面归属防误停保护。
  - [wx/api/message.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/api/message.js)：`selectMyConversationList(options = {})` 透传请求选项，支持后台静默刷新 `{ silent: true }`。
  - [wx/pages/index/index.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/index/index.js)、[wx/pages/publish/index.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/publish/index.js)、[wx/pages/ai/index.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/ai/index.js)、[wx/pages/message/index.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/message/index.js)、[wx/pages/mine/index.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/mine/index.js)：在 5 个 TabBar 页面接入 `onShow` / `onHide` / `onUnload` 未读角标轮询与退出清理；消息页复用同一次轮询结果同步刷新会话列表，避免重复请求。
- **本轮验证结果**：
  - `node scripts/check-wx.cjs`：**通过**（`PASS 10 pages, 28 JS, 16 JSON, develop/trial/release`）；
  - Node.js 离线单测（`wx/utils/unread.js`）：**通过**（覆盖未登录免请求清角标、正数角标、`99+` 截断、已读归零清除、切换 Tab 生命周期保护及 `onList` 回调）。
  - **未执行项与残余风险**：底部未读角标已完成静态检查与离线单测，尚未重新打包到真机二次实测；真机联调另观察到后端发码失败时 `EmailCodes` 60 秒按邮箱限频未回滚（同一邮箱失败后 60 秒内换号重试会提示过于频繁），留作后续后端可选优化，本轮未改动后端代码。

## 前序修复记录（2026-12-14 19:11）
- **修改文件清单**：
  - [wx/utils/email.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/utils/email.js)：对照后端 `EmailCodes.normalize` 与 `ADDRESS` 正则统一收紧 `isEmailAddress()`（UTF-8、LF）。
  - [docs/sync/FRONTEND_STATUS.md](file:///D:/suit%20-traver/Lost%20and%20Found/project/docs/sync/FRONTEND_STATUS.md)：同步本轮修复、验证结果与复验诉求（UTF-8、LF）。
- **3 类校验差异修复结果**（全目录均复用 `wx/utils/email.js` 的 `isEmailAddress`，无重复正则）：
  - `@` 前含连续点号（如 `abc..def@example.com`）：前端已拒绝；
  - `@` 前以点号结尾（如 `abc.@example.com`）：前端已拒绝；
  - `@` 前超过 64 个字符（如 65 字符本地部分）：前端已拒绝（64 字符保留通过，总长仍限 ≤ 254 字符）；
  - 同步对齐后端正则后，首部点号、非法域名标签及超长/单字母顶级域等边界也与 `EmailCodes.normalize` 保持一致；正常邮箱、数字、下划线、加号及发布页普通非邮箱联系方式（微信号/电话/QQ）均不受影响。
- **本轮验证结果**：
  - `node scripts/check-wx.cjs`：**通过**（`PASS 10 pages, 27 JS, 16 JSON, develop/trial/release`）；
  - Node.js 离线单测：**通过**（13 项邮箱格式与普通联系方式用例全过，6 位前导零验证码保留通过）；
  - 弹窗与发布页模拟拦截验证：**通过**（4 类无效邮箱在 `email-verify-modal` 中均触发友好提示且 `sendEmailCode` / `verifyEmailCode` 调用次数均为 0；发布页 `rebuildEmailPicker` 对无效邮箱与普通联系方式均置 `contactIsEmail=false`）；
  - 换行与编码检查：`wx/utils/email.js` 与本文件均为 UTF-8 无 BOM、LF 换行。
- **额外发现的轻微差异（仅记录，不扩大本次范围）**：
  1. `wx/pages/publish/index.js` 在内存比对本轮已验证邮箱时对整串做了 `.toLowerCase()`，而后端 `EmailCodes.normalize` 仅小写域名、保留 `@` 前大小写（极端大小写混合地址才可能出现界面重复提示“去验证”，发码后后端仍会按规则兜底）；
  2. `BACKEND_STATUS.md` 提及小程序原有 10 个已跟踪修改文件保留了仓库历史 CRLF 行尾，本次为最小范围修复未做批量行尾重写，待提交前统一确认是否需要规范化。
- **需 Codex 后端复验事项**：
  - 请使用临时 Spring Boot 后端复验 `wx/utils/email.js` 与 `wx/components/email-verify-modal` / `wx/pages/publish` 在 3 类边界样本下的前后端一致性，确认无需发码即在客户端拦截；
  - 后续获准联调时继续推进真机双账号测试与 5 秒→30 秒 SMTP 超时复核。

## 已完成事项（前序累计）
- **工具与请求封装**：
  - [wx/utils/api.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/utils/api.js)：增加可选 `silent` 参数（用于页面静默探测邮箱服务状态，避免未启用或升级期间误弹错误 Toast）；空参 `DELETE` 不发送请求体。
  - [wx/utils/email.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/utils/email.js)：新增常规单个 ASCII 邮箱识别、6 位数字验证码（保留前导零）校验、界面脱敏展示与响应归一化（向下兼容单邮箱与多邮箱结构）。
  - [wx/api/user.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/api/user.js)：封装 `getEmailProfile`、`sendEmailCode`、`verifyEmailCode`（支持 `setDefault`）、`setDefaultEmail`、`unbindEmail`（支持单解绑与全解绑）。
  - [wx/api/item.js](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/api/item.js)：封装 `getItemEmailNotify` 与 `updateItemEmailNotify`（支持 `emailNotify` + 可选 `notifyEmailId`）。
- **通用验证码弹窗组件**：
  - [wx/components/email-verify-modal/](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/components/email-verify-modal/index.js)（`.js` / `.json` / `.wxml` / `.wxss`）：支持邮箱预填、发码防连点与 `retryAfterSeconds` 倒计时、`alreadyVerified` 快捷直选、6 位字符串验证码保留前导零、可选「设为默认通知邮箱」勾选；关闭或验证成功后立即清空内存中的邮箱与验证码，不写本地缓存、不打日志。
- **小程序业务页面**：
  - **首页**（[wx/pages/index/index.wxml](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/index/index.wxml)）：顶部品牌标题文案调整为「深信校园失物招领」，保持原样式/字号/位置不变。
  - **我的页**（[wx/pages/mine/](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/mine/index.js)）：`available=false` 自动隐藏入口；`available=true` 在「个人信息」中展示「通知邮箱」，未绑定直接弹出验证码绑定，已绑定弹出管理弹层（列表展示脱敏邮箱与「默认」标签、设为默认、逐个解绑、解绑全部、添加/更换邮箱）；退出登录时清空邮箱状态。
  - **发布信息页**（[wx/pages/publish/](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/publish/index.js)）：`contact` 识别到邮箱后动态展示 `✓ 已识别为邮箱地址`、`收到新私聊时发送邮件提醒` 勾选框与验证按钮；已绑定邮箱时提供「提醒发送至」单选下拉（展示 `emails[]` 的脱敏邮箱与默认标记，并支持直接验证并使用当前填写的不同邮箱，默认 `setDefault=false` 不覆盖主页默认邮箱）；页内弹窗完成验证不丢草稿，提交仅在已验证且勾选时增传 `emailNotify: true` 及 `notifyEmailId`。
  - **物品详情页**（[wx/pages/detail/](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/detail/index.js)）：本人进行中的帖子按需查询并展示「私聊邮件提醒」卡片，支持开关切换、下拉更换本帖接收邮箱以及页内验证新邮箱。
  - **我的发布页**（[wx/pages/my-publish/](file:///D:/suit%20-traver/Lost%20and%20Found/project/wx/pages/my-publish/index.js)）：进行中帖子卡片增加「邮件提醒」按钮，点击后按需请求单帖状态并弹出底部控制弹层，支持开关、换选收件邮箱与验证新邮箱（列表页不发 N+1 请求）。
- （前序已完成：`AGENTS.md`、`docs/API.md`、`docs/sync/BACKEND_STATUS.md` 与 `vue/` 工程现状盘点，见下方盘点保留节）

## 正在进行
- （暂无；等待后端 V003 多邮箱接口验收后开展联调）

## 需后端配合 / 接口诉求（给 Codex 的多邮箱与单帖选址规范）

已核对后端 `2026-12-14 15:13` 的交接说明，现将小程序前端已落地的**完整多邮箱接口契约**汇总如下，请后端按此对齐并同步更新 `docs/API.md`：

### 1. 查询通知邮箱状态：`GET /system/user/profile/email`
- 权限：登录（用户 ID 取自安全上下文）
- 响应 `data`（向下兼容原有顶层字段）：
  ```json
  {
    "available": true,
    "verified": true,
    "maskedEmail": "st***@example.com",
    "defaultEmailId": 101,
    "emails": [
      { "emailId": 101, "maskedEmail": "st***@example.com", "isDefault": true },
      { "emailId": 102, "maskedEmail": "ot***@qq.com", "isDefault": false }
    ]
  }
  ```
- 规则：`available=false` 时不查绑定信息；`maskedEmail` 与 `defaultEmailId` 对应当前默认邮箱；建议限制单账号已验证邮箱上限（如 3~5 个）防滥用。

### 2. 发送验证码：`POST /system/user/profile/email/code`
- 请求：`{ "email": "other@qq.com" }`（仅单个常规 ASCII 邮箱）
- 响应 `data`：
  - 正常发码：`{ "retryAfterSeconds": 60, "expiresInSeconds": 600 }`
  - 可选优化：若该邮箱**已在当前账号下验证过**，可直接返回 `{ "alreadyVerified": true, "emailId": 102, "maskedEmail": "ot***@qq.com" }`（前端已适配：免发冗余邮件并直接选中）。

### 3. 校验并绑定邮箱：`POST /system/user/profile/email/verify`
- 请求：`{ "email": "other@qq.com", "code": "012345", "setDefault": false }`
  - `code` 为 6 位数字字符串（保留前导零）。
  - `setDefault` 为可选布尔值，缺省默认 `true`（兼容旧调用）。
  - `setDefault=false`（发帖页/详情页新增副邮箱时传）应保留原默认邮箱及其他帖子的提醒授权，**不要关闭已有帖子提醒**；若用户当前无任何已验证邮箱，则首个验证邮箱自动作为默认邮箱。
- 响应 `data`：同 `GET /system/user/profile/email`，并增返 `verifiedEmailId`（本次验证通过的邮箱 ID），供发帖页立即选中。

### 4. 切换默认通知邮箱：`PUT /system/user/profile/email/{emailId}/default`
- 权限：登录，须校验 `emailId` 归属当前用户且已验证。
- 效果：将指定邮箱设为默认，不强制关闭其他帖子已显式绑定的收件邮箱。
- 响应 `data`：建议返回最新邮箱列表状态（同 GET；若为空，前端会自动再拉一次 GET）。

### 5. 解绑通知邮箱：`DELETE /system/user/profile/email` 与 `DELETE /system/user/profile/email/{emailId}`
- 无请求体。
- `DELETE /system/user/profile/email/{emailId}`：须校验归属，解绑单个邮箱，仅关闭绑定到该 `emailId` 的帖子提醒并取消对应待发任务；若删的是默认邮箱且还有其他已验证邮箱，建议自动顺延一个为新默认（或置空默认）。
- `DELETE /system/user/profile/email`：解绑全部邮箱，关闭当前用户所有帖子提醒并取消全部待发任务。

### 6. 发帖时指定接收邮箱：`POST /item/item/insertItem`
- 原有字段不变，新增可选字段：
  - `emailNotify`: boolean（省略或 `false` 时默认关闭）
  - `notifyEmailId`: number（仅当 `emailNotify=true` 时生效；省略时默认取当前用户的 `defaultEmailId`）
- 校验：开启提醒时必须校验 `notifyEmailId` 属于当前登录用户且已验证，失败则整次发布回滚。

### 7. 已有帖子查询与修改收件邮箱：`GET/PUT /item/item/{itemId}/email-notify`
- 权限：仅发布人。
- `GET` 响应 `data`：`{ "emailNotify": true, "notifyEmailId": 102, "maskedEmail": "ot***@qq.com" }`（未开启时 `notifyEmailId` 可为 `null`、`maskedEmail` 为空串）。
- `PUT` 请求：`{ "emailNotify": true, "notifyEmailId": 102 }`（`emailNotify=true` 时 `notifyEmailId` 可省略，默认走账号默认邮箱；`emailNotify=false` 时关闭提醒并取消待发任务）。
- `PUT` 响应 `data`：建议返回最新 `{ "emailNotify", "notifyEmailId", "maskedEmail" }`。
- 安全约束：公开物品接口、列表接口与用户资料接口均不返回任何绑定邮箱或订阅状态；发信时以该帖子关联的已验证邮箱为准。

## 最近验证结果
- `node scripts/check-wx.cjs`：**通过**（`PASS 10 pages, 27 JS, 16 JSON, develop/trial/release`）。
- Node.js 离线邮箱校验与模拟拦截测试：**通过**（`cases=13`，无效邮箱拦截 `blockedInvalidCalls=8`，`sendCalls=0`，`verifyCalls=0`）。
- 本轮仅修改 `wx/utils/email.js` 与本状态文档，未改动 `vue/`、`springboot/`、`database/`、`docs/API.md`、`docs/DATABASE.md`、`docs/sync/BACKEND_STATUS.md` 或 `.env`，因此未执行 `npm --prefix vue run build` 或 Maven 编译测试。
- **未执行项与残余风险**：尚未在微信开发者工具或真机运行实测，未触发真实 SMTP 发送，未访问业务库；前次记录的 5 秒 SMTP 握手超时与 10 个历史 CRLF 行尾文件仍待后续按需处理。

## Vue 管理端现状简要盘点（前序保留）
- **工程栈**：Vue 3.5 + Vite 7.3 + Vue Router 4.6 + Pinia 3.0 + Axios 1.16 + Tailwind CSS v4.3 + ECharts 6.1 + wangEditor 5（自研弹窗/提示/上传组件）。
- **页面现状**：管理端模块（登录、数据大屏、物品、全站留言/会话、分类、公告、用户/角色/菜单、个人中心）已较完整；前台用户页 `vue/src/views/userPage/home.vue` 目前为占位页。
- **存量注意点**：`vue/src/router/index.js` 重复定义 `/user`、`vue/src/main.js` 重复挂载 Pinia、`routeStore.setRoutes` 误写属性、`userStore.logOut` 未清空用户字段、头像上传手写 `multipart/form-data` 请求头、`userPage/index.vue` 未移除 `document` 点击监听（待后续按需处理）。
