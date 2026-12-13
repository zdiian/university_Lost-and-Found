# HTTP 接口与联调

下表使用后端实际路径。Vue 开发时在路径前加 `/base`，Vite 会移除该前缀。小程序使用 `globalData.baseUrl`。GET 的参数放在查询串，带花括号的参数放在路径中。POST、PUT 默认接收 JSON，上传除外。多个 ID 用英文逗号分隔。表中“登录”指有效用户，“管理”要求当前用户角色 ID 为 1。

## 身份与响应约定

先调用登录接口，从响应顶层读取 `token`。后续发送 `Authorization: Bearer <JWT>`。令牌只包含用户编号 `sub`、令牌编号 `jti`、签发时间 `iat` 和 `issuedMs`、到期时间 `exp`。旧版嵌入用户数据的令牌不再接受。角色以当前库记录为准。退出或改密后清除客户端缓存并重新登录。不要记录实际请求头、登录请求或登录响应。

| HTTP 状态 | 客户端处理 |
| --- | --- |
| 200 | 检查 JSON 中的 `code`。退出响应体为空，流式请求读取 SSE |
| 401 | 缺少认证、签名无效、过期、已撤销或用户不存在。清除登录态 |
| 403 | 当前角色或对象归属不符合要求 |
| 其他 4xx、5xx | 还可能来自代理、容器或网关，不保证采用同一 JSON 格式 |

业务码 `200` 表示操作成功，`500` 表示校验失败、处理异常或操作未生效，可以向用户展示 `msg`。例如错误密码通常返回 HTTP 200、业务码 500。认证和授权失败通常分别返回 HTTP 401、403 及同名业务码。不要仅凭 HTTP 200 判断成功。

普通结果有 `code` 和 `msg`，主数据非空时一般置于 `data`。登录、统计、头像及菜单授权树有顶层扩展字段。分页使用 `pageNum` 和 `pageSize`，默认 1 和 10，每页 1 至 500 条。空列表的返回示例如下。

```json
{"code":200,"msg":"查询列表成功","rows":[],"total":0}
```

## 登录、用户与资料

| 方法 | 路径 | 权限 | 请求与结果 |
| --- | --- | --- | --- |
| GET | `/` | 登录 | 服务启动提示 |
| POST | `/register` | 公开 | `userName, password`，注册为普通用户，不返回令牌 |
| POST | `/login` | 公开 | `userName, password`，返回顶层 `token` |
| POST | `/wx-login` | 公开 | `code` 和可选 `userInfo`，其中有 `nickName, avatarUrl, gender`。返回 `token, isNewUser, user` |
| POST | `/logout` | 登录时使用 | 携带当前令牌，无请求体，返回 HTTP 200 |
| GET | `/getInfo` | 登录 | `data` 为当前用户资料 |
| PUT | `/system/user/profile` | 登录 | 可改 `userName, sex, avatar`，用户 ID 取自当前身份 |
| PUT | `/system/user/profile/updatePwd` | 登录 | `oldPassword, newPassword`。客户端可传 `confirmPassword`，服务端核验旧密码和新旧差异 |
| POST | `/system/user/profile/avatar` | 登录 | 表单字段 `file`，返回顶层 `imgUrl` |
| GET | `/system/user/selectUserList` | 管理 | 分页，可选 `userId, userName` |
| GET | `/system/user/selectUserByUserId/{userId}` | 本人或管理 | 用户资料 |
| POST | `/system/user/insertUser` | 管理 | `userName, password, roleId`，可选 `sex, avatar` |
| PUT | `/system/user/updateUser` | 管理 | `userId` 和要改的资料或角色。`password` 缺省或空串时保留密码，非空则重设 |
| PUT | `/system/user/resetPwd` | 管理 | `userId, password`，仅重置指定用户的密码 |
| DELETE | `/system/user/deleteUserByUserIds/{userIds}` | 管理 | 批量删除，注意数据库级联关系 |

资料字段包括 `userId, userName, sex, avatar, createTime, roleId`，联表查询还包含 `roleName`。响应不提供密码、哈希或微信 OpenID。密码必须非空且不超过 72 个 UTF-8 字节，禁止提交已有哈希。微信用户首次登录时服务端生成随机口令后哈希存储，授权码只能发送到后端。

## 物品

物品写入字段包括 `type`（`lost` 或 `found`）、`title, description, categoryId, location, contact`，可选 `images`（逗号连接的路径）、`happenTime`（年月日）、`urgent`（0 或 1）、`reward`。新建时服务端写入当前用户、`open` 状态和零浏览量。查询可附加 `categoryName, userName, userAvatar`。联系方式在物品接口公开，请提醒发布者注意。

| 方法 | 路径 | 权限 | 请求与结果 |
| --- | --- | --- | --- |
| GET | `/item/item/selectItemList` | 公开 | 分页，筛选 `title, type, categoryId, status, urgent, userId, keyword`。关键词匹配标题、描述或地点 |
| GET | `/item/item/selectMyItemList` | 登录 | 同上，限定当前用户 |
| GET | `/item/item/selectItemStats` | 公开 | 顶层 `total, found, lost` |
| GET | `/item/item/selectItemByItemId/{itemId}` | 公开 | 物品详情 |
| POST | `/item/item/insertItem` | 登录 | 物品写入字段 |
| PUT | `/item/item/updateItem` | 发布人或管理 | `itemId` 与变更字段，不能借此转移归属或覆盖浏览量 |
| PUT | `/item/item/finishItem/{itemId}` | 发布人 | 将状态设为 `done` |
| PUT | `/item/item/increaseViews/{itemId}` | 公开 | 浏览量加一 |
| DELETE | `/item/item/deleteMyItem/{itemId}` | 发布人 | 删除本人发布的信息 |
| DELETE | `/item/item/deleteItemByItemIds/{itemIds}` | 管理 | 批量删除 |

## 留言和会话

| 方法 | 路径 | 权限 | 请求与结果 |
| --- | --- | --- | --- |
| GET | `/message/message/selectMyConversationList` | 登录 | 本人的会话列表 |
| GET | `/message/message/selectConversation` | 登录 | `itemId, peerUserId`，返回自己和对方在该物品下的消息，并把对方发来的未读消息标记为已读 |
| POST | `/message/message/sendMessage` | 登录 | `itemId, toUserId, content`。不能发给自己，双方中须有该物品发布人 |
| GET | `/message/message/selectMessageList` | 管理 | 分页，筛选 `fromUserName, toUserName, content, isRead, itemId` |
| GET | `/message/message/selectMessageByMessageId/{messageId}` | 管理 | 消息详情 |
| DELETE | `/message/message/deleteMessageByMessageIds/{messageIds}` | 管理 | 批量删除消息 |
| GET | `/message/message/selectConversationList` | 管理 | 分页，可选 `keyword` |
| GET | `/message/message/selectConversationDetail` | 管理 | `itemId, userAId, userBId`，查询指定双方的消息，不触发本人已读逻辑 |

## 分类、公告与统计

| 方法 | 路径 | 权限 | 请求与结果 |
| --- | --- | --- | --- |
| GET | `/content/category/selectCategoryAll` | 公开 | 分类数组，按排序号排列 |
| GET | `/content/category/selectCategoryList` | 管理 | 分页，可选 `categoryName` |
| GET | `/content/category/selectCategoryByCategoryId/{categoryId}` | 管理 | 分类详情 |
| POST | `/content/category/insertCategory` | 管理 | `categoryName, categorySort, icon`，图标可省略 |
| PUT | `/content/category/updateCategory` | 管理 | `categoryId` 及分类字段 |
| DELETE | `/content/category/deleteCategoryByCategoryIds/{categoryIds}` | 管理 | 批量删除分类，可能级联删除关联物品和消息 |
| GET | `/content/notice/selectNoticeList` | 公开 | 分页，按 `title` 模糊筛选 |
| GET | `/content/notice/selectNoticeByNoticeId/{noticeId}` | 公开 | 公告详情 |
| POST | `/content/notice/insertNotice` | 管理 | `title, content`，正文为富文本 |
| PUT | `/content/notice/updateNotice` | 管理 | `noticeId, title, content` |
| DELETE | `/content/notice/deleteNoticeByNoticeIds/{noticeIds}` | 管理 | 批量删除公告 |
| GET | `/dashboard/stats` | 管理 | 顶层 `itemTotal, lostCount, foundCount, openCount, doneCount, userCount, messageCount, todayNewCount, trend7d, categoryDist, viewsTop5, latestItems` |

## 角色和菜单

角色写入字段为 `roleName, roleSort, remark, menuIds`，无菜单时发送空数组。菜单写入字段为 `menuName, parentId, menuSort, path, component, menuType, icon`。根节点父 ID 为 0，目录类型为 `M`，页面类型为 `C`。给角色分配路由只控制菜单展示，管理接口另有角色检查。

| 方法 | 路径 | 权限 | 请求与结果 |
| --- | --- | --- | --- |
| GET | `/system/role/selectAllRole` | 管理 | 全部角色 |
| GET | `/system/role/selectRoleList` | 管理 | 分页，可选 `roleId, roleName` |
| GET | `/system/role/selectRoleByRoleId/{roleId}` | 管理 | 角色详情 |
| POST | `/system/role/insertRole` | 管理 | 角色字段 |
| PUT | `/system/role/updateRole` | 管理 | `roleId` 及角色字段，替换菜单关联 |
| DELETE | `/system/role/deleteRoleByRoleIds/{roleIds}` | 管理 | 批量删除，禁止删除角色 1 和 2 |
| GET | `/system/menu/getRouters` | 登录 | 当前用户可见路由树 |
| GET | `/system/menu/selectMenuList` | 管理 | 可选 `menuName`，返回菜单列表 |
| GET | `/system/menu/selectMenuByMenuId/{menuId}` | 管理 | 菜单详情 |
| GET | `/system/menu/selectRoleMenuTree/{roleId}` | 管理 | 顶层 `checkedKeys, menus` |
| GET | `/system/menu/selectRoleMenusTree` | 管理 | 可选择的菜单树 |
| POST | `/system/menu/insertMenu` | 管理 | 菜单字段 |
| PUT | `/system/menu/updateMenu` | 管理 | `menuId` 及菜单字段，父节点不能是自身 |
| DELETE | `/system/menu/deleteMenuByMenuId/{menuId}` | 管理 | 删除单个菜单 |

## 文件上传

`POST /file/upload` 需要登录。提交 `multipart/form-data`，字段名为 `file`，客户端应让表单库生成 boundary。单文件和请求上限均为 100 MB，请预留表单开销。成功返回的 `data` 有 `url, fileName, newFileName, originalFilename`。前两项都是相对访问路径，第三项是生成的文件名。头像接口返回顶层 `imgUrl`。访问资源使用 `GET /profile/upload/{文件名}` 或 `GET /profile/avatar/{文件名}`，响应是文件内容，知道链接即可访问。

图片后缀支持 jpg、jpeg、png、gif、webp、bmp，通用接口另支持 pdf、doc、docx、xls、xlsx、ppt、pptx、txt、zip 和 rar。服务端以随机名保存。后缀限制无法替代文件内容检查，不能将私密资料上传到公开路径。

## AI 找物助手与 SSE

`POST /ai/chat` 支持访客查询，携带有效 JWT 后可使用本人发布、查看及完成工具。请求为 JSON，`question` 取前 200 个字符，`history` 可省略，仅取最近 10 项。历史项使用 `role`（user 或 assistant）和 `content`。调用示例只包含虚构信息。

```json
{"question":"图书馆附近有没有丢失的蓝色水杯？","history":[]}
```

响应为 `text/event-stream`，连接超时为 60 秒。按 UTF-8 增量解码，以空行分帧，取 `data:` 后的 JSON。不要假定一个网络分块对应一条消息。按顺序拼接 `delta.content`，接收 `done` 或 `error` 后停止读取。`done.items` 是命中物品数组，`action` 可为 null，或带 `publishType` 和 `label` 的跳转建议。错误事件含 `msg`。示例帧如下。

```text
data:{"type":"delta","content":"可以描述一下水杯的特征吗？"}

data:{"type":"done","items":[],"action":null}

```

空问题走本地提示分支，适合不消耗模型调用额度的连通性测试。前端使用支持 POST 和自定义认证头的流式请求。断线后涉及写操作时先查本人的物品记录，避免重复发布。
