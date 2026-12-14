# 数据库结构和变更

初始化文件是根目录的 `lost-items-init.sql`，适用于空 MySQL 库。8 张表均使用 InnoDB 和 `utf8mb4_bin`。数据库名由连接参数决定。脚本没有清库语句，表已存在时应停止，不能在业务库上重复导入。

初始化写入 2 个角色、9 个分类和 11 个菜单。用户、物品、消息、公告和角色菜单关联均为空。角色 1 由后端识别为管理员，角色 2 是普通用户。管理员可读取所有菜单，其他角色通过 `role_menu` 关联。没有预置账号或默认登录密码。`lost-items.sql` 属于本地历史导出，可能含明文密码和个人信息，不能作为公开初始化文件。

## 关系图

```mermaid
erDiagram
    role ||--o{ user : "拥有用户"
    role ||--o{ role_menu : "分配"
    menu ||--o{ role_menu : "授权"
    menu o|..o{ menu : "逻辑父子层级"
    category ||--o{ item : "分类"
    user ||--o{ item : "发布"
    item ||--o{ message : "相关会话"
    user ||--o{ message : "发送"
    user ||--o{ message : "接收"
```

图中菜单层级由程序根据 `parent_id` 组织，没有自引用外键，根节点用 0 表示。其余 8 个实际外键都采用删除级联、更新受限的策略。删除角色可级联到用户、物品和留言，删除分类也会删除关联物品及其留言。批量操作前要先核对影响范围。`role_menu` 目前没有主键或复合唯一索引，写入时应避免重复组合。

## 字段和索引

以下字典按初始化脚本列出。字段默认值栏的“无”表示未显式给出默认值。`user_name` 的唯一索引已包含在新库脚本中。仅执行密码迁移不会为旧库补建索引。

### `role`　角色

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `role_id` | `int` | 否 | 自增 | 角色ID |
| `role_name` | `varchar(255)` | 否 | 无 | 角色名称 |
| `role_sort` | `int` | 否 | 无 | 显示排序 |
| `remark` | `varchar(500)` | 是 | `''` | 备注 |
| `create_time` | `datetime` | 是 | `CURRENT_TIMESTAMP` | 创建时间 |

索引包括 `PRIMARY KEY (role_id)`、`UNIQUE INDEX role_id(role_id)`。没有外键。

### `category`　物品分类

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `category_id` | `int` | 否 | 自增 | 分类ID |
| `category_name` | `varchar(50)` | 否 | 无 | 分类名称 |
| `icon` | `varchar(255)` | 是 | `NULL` | 分类图标 |
| `category_sort` | `int` | 否 | `0` | 显示排序 |
| `create_time` | `datetime` | 是 | `CURRENT_TIMESTAMP` | 创建时间 |

索引包括 `PRIMARY KEY (category_id)`、`UNIQUE INDEX category_id(category_id)`。没有外键。

### `menu`　菜单

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `menu_id` | `int` | 否 | 自增 | 菜单ID |
| `menu_name` | `varchar(100)` | 否 | 无 | 菜单名称 |
| `parent_id` | `int` | 是 | `0` | 父菜单ID |
| `menu_sort` | `int` | 否 | 无 | 菜单排序 |
| `path` | `varchar(255)` | 是 | `NULL` | 路由地址 |
| `component` | `varchar(255)` | 是 | `NULL` | 组件路径 |
| `menu_type` | `varchar(10)` | 否 | 无 | 菜单类型(M目录 C菜单) |
| `icon` | `varchar(100)` | 是 | `NULL` | 菜单图标 |
| `create_time` | `datetime` | 是 | `CURRENT_TIMESTAMP` | 创建时间 |

索引包括 `PRIMARY KEY (menu_id)`、`UNIQUE INDEX menu_id(menu_id)`。没有外键。

### `user`　用户

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `user_id` | `int` | 否 | 自增 | 用户ID |
| `user_name` | `varchar(50)` | 否 | 无 | 用户名 |
| `sex` | `int` | 是 | `NULL` | 用户性别(0男 1女) |
| `avatar` | `varchar(255)` | 是 | `NULL` | 头像 |
| `password` | `varchar(255)` | 否 | 无 | BCrypt 密码哈希 |
| `role_id` | `int` | 否 | `2` | 角色ID |
| `wx_openid` | `varchar(64)` | 是 | `NULL` | 微信小程序openId |
| `create_time` | `datetime` | 否 | `CURRENT_TIMESTAMP` | 创建时间 |

索引包括 `PRIMARY KEY (user_id)`、`UNIQUE INDEX user_id(user_id)`、`UNIQUE INDEX uk_user_name (user_name)`、`UNIQUE INDEX idx_wx_openid(wx_openid)`、`INDEX fk_user_role(role_id)`。外键中，`fk_user_role` 将 `role_id` 关联到 `role.role_id`。

### `item`　失物/寻物信息

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `item_id` | `int` | 否 | 自增 | 物品ID |
| `type` | `varchar(10)` | 否 | 无 | 信息类型(lost寻物启事 found失物招领) |
| `title` | `varchar(100)` | 否 | 无 | 标题 |
| `description` | `varchar(1000)` | 否 | 无 | 详细描述 |
| `category_id` | `int` | 否 | 无 | 分类ID |
| `images` | `varchar(1000)` | 是 | `NULL` | 图片(多张用逗号分隔) |
| `location` | `varchar(100)` | 否 | 无 | 丢失/拾取地点 |
| `happen_time` | `date` | 是 | `NULL` | 丢失/拾取日期 |
| `contact` | `varchar(100)` | 否 | 无 | 联系方式 |
| `urgent` | `int` | 否 | `0` | 是否急寻(0否 1是) |
| `reward` | `varchar(50)` | 是 | `''` | 悬赏说明 |
| `status` | `varchar(10)` | 否 | `'open'` | 状态(open进行中 done已完成) |
| `views` | `int` | 否 | `0` | 浏览量 |
| `user_id` | `int` | 否 | 无 | 发布人用户ID |
| `create_time` | `datetime` | 是 | `CURRENT_TIMESTAMP` | 发布时间 |

索引包括 `PRIMARY KEY (item_id)`、`UNIQUE INDEX item_id(item_id)`、`INDEX fk_item_category(category_id)`、`INDEX fk_item_user(user_id)`。外键中，`fk_item_category` 将 `category_id` 关联到 `category.category_id`，`fk_item_user` 将 `user_id` 关联到 `user.user_id`。

### `message`　用户留言消息

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `message_id` | `int` | 否 | 自增 | 消息ID |
| `item_id` | `int` | 否 | 无 | 关联物品ID |
| `from_user_id` | `int` | 否 | 无 | 发送人用户ID |
| `to_user_id` | `int` | 否 | 无 | 接收人用户ID |
| `content` | `varchar(500)` | 否 | 无 | 消息内容 |
| `is_read` | `int` | 否 | `0` | 是否已读(0未读 1已读) |
| `create_time` | `datetime` | 是 | `CURRENT_TIMESTAMP` | 发送时间 |

索引包括 `PRIMARY KEY (message_id)`、`UNIQUE INDEX message_id(message_id)`、`INDEX fk_message_item(item_id)`、`INDEX fk_message_from_user(from_user_id)`、`INDEX fk_message_to_user(to_user_id)`。外键中，`fk_message_item` 将 `item_id` 关联到 `item.item_id`，`fk_message_from_user` 将 `from_user_id` 关联到 `user.user_id`，`fk_message_to_user` 将 `to_user_id` 关联到 `user.user_id`。

### `notice`　公告

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `notice_id` | `int` | 否 | 自增 | 公告ID |
| `title` | `varchar(200)` | 否 | 无 | 公告标题 |
| `content` | `text` | 否 | 无 | 公告内容 |
| `create_time` | `datetime` | 是 | `CURRENT_TIMESTAMP` | 创建时间 |

索引包括 `PRIMARY KEY (notice_id)`、`UNIQUE INDEX notice_id(notice_id)`。没有外键。

### `role_menu`　角色菜单关联

| 字段 | 类型 | 可空 | 默认值 | 含义 |
| --- | --- | --- | --- | --- |
| `role_id` | `int` | 否 | 无 | 角色ID |
| `menu_id` | `int` | 否 | 无 | 菜单ID |

索引包括 `INDEX fk_role_menu_role(role_id)`、`INDEX fk_role_menu_menu(menu_id)`。外键中，`fk_role_menu_menu` 将 `menu_id` 关联到 `menu.menu_id`，`fk_role_menu_role` 将 `role_id` 关联到 `role.role_id`。

## V002 与 V003 私聊邮件提醒（可选）

基础初始化脚本仍为 8 张表。仅启用邮件功能的环境才需在基础库上另外执行 `database/migrations/V002__message_email.sql` 和 `database/migrations/V003__select_notification_email.sql`，按编号顺序执行。已有 V002 的库仅追加 V003。V002依赖基础库的 `user`、`item`、`message` 及其原有整数 ID，不依赖 V001 的用户名索引，不回填历史数据。应用启动不执行迁移。

| 新表 | 字段与约束 | 用途 |
| --- | --- | --- |
| `user_email` | `email_id` BIGINT 自增主键，`user_id` INT、`email` VARCHAR(254)、`verified_at` DATETIME、`is_default` TINYINT 可空 | 每个账号最多 5 个已验证邮箱，默认记录取 1，其他取 NULL。仅服务端投递时读取原地址，查询状态时脱敏。删除用户级联删除绑定 |
| `item_email` | `item_id` INT 主键，`user_id` INT 与 `email_id` BIGINT 组成复合外键关联绑定 | 有记录表示用户主动开启该帖提醒。删除帖子或解除绑定时级联清理 |
| `email_notice` | `notice_id` BIGINT 主键，`item_id, peer_id` 两个 INT 组成唯一键，`message_id` INT，`due_at, sent_at` 可空 DATETIME(3)，`attempts` INT | 每个帖子和来信人一行，按 `due_at` 索引取任务。删除订阅或来信用户会级联清理 |

收件人只从当前绑定和所属帖子关联得到。队列表不复制邮箱、联系方式或聊天正文。`message_id` 记录该会话最新来信编号，发送前回查消息、收件人、归属、未读和帖子状态。消息已删除则跳过。`due_at` 为空表示当前无待发任务，保留上次成功时间用于 15 分钟限频。任务领取时将到期时间顺延 5 分钟，进程中断后可再次领取。首次 SMTP 失败后分别等待 1 分钟、5 分钟重试，连续失败 3 次结束本轮。验证码摘要和发码限频仅在单实例内存中保存，重启后需要重新发码，多实例部署前需共享该状态。

### V003 选址规则与兼容性

V003 保留原绑定、帖子和排队记录，给每个 V002 地址分配编号并设为默认，以原账号关联回填各帖的 `email_id`。唯一索引 `(user_id,email)` 防止重复地址，`(user_id,is_default)` 限制每个用户最多一个默认地址，`(user_id,email_id)` 供订阅复合外键引用。非默认记录使用 NULL。账号级写操作先锁定本人用户行。切换默认值不改变旧订阅。删除单个邮箱时仅移除指向它的订阅和待发任务，改选单个帖子的邮箱也不会转寄原任务。

### 执行、核验与回退

1. 确认目标库、备份及恢复能力，先在隔离副本验证。正式数据库须另行授权。保持 `MAIL_ENABLED` 关闭，暂停写入并停止旧投递进程。确认三张表尚不存在才可执行 V002，V003 仅适用于完整 V002 结构。MySQL DDL 逐条提交，遇到同名表或部分失败时先核对现场，不直接重跑。
2. 核对新增 3 张空表、5 条级联外键及 2 个队列索引（不含主键和外键自动索引）。核对 V003 前后绑定、订阅和队列数量一致，每个原用户都有一个默认地址，帖子订阅均能按用户和邮箱编号匹配。基础业务表保持不变。旧单邮箱服务不能与 V003 混用。只检查结构和数量，不打印收件人或验证码。
3. 回退前停止写入和邮件投递。若要退回 V002，应在隔离副本验证恢复升级前邮件三表备份，并单独核对升级后新增邮箱、订阅和投递状态，按授权恢复。不可直接将多地址合并为单地址或重发旧任务。若回退整个邮件模块，应先关闭邮件功能并重启所有实例。可保留新表供恢复。确需移除时先独立备份并另行授权，仅按 `email_notice`、`item_email`、`user_email` 的顺序移除本次新增的表。删除将清空绑定、逐帖授权和投递记录。
4. 本轮在临时 MySQL 验证了基础库导入、V002 执行、逆序移除、重新执行、V003 空表升级、原绑定与队列保留以及单个解绑级联清理。未操作业务库。

### 服务端配置与本地验收

配置项放入服务端进程环境或项目根目录本地 `.env`，进程环境优先。不要将邮箱、授权码或密钥填入客户端、仓库或共享文档。未设置 `MAIL_ENABLED` 时默认关闭，原有用户、发帖和私聊功能无需新表。

| 变量 | 说明 |
| --- | --- |
| `MAIL_ENABLED` | 显式设为 `true` 后才访问新表和发送邮件 |
| `MAIL_HOST`、`MAIL_PORT` | SMTP 主机和端口。STARTTLS 默认 587，隐式 TLS 默认 465 |
| `MAIL_SECURITY` | 默认 `starttls`，强制升级加密。也支持 `ssl`。仅本地模拟器可使用 `local`，强制主机为 IPv4 回环地址 127.0.0.1，不使用认证 |
| `MAIL_USERNAME`、`MAIL_PASSWORD` | SMTP 登录名和服务商提供的凭据，仅本地模拟模式可省略 |
| `MAIL_FROM` | 服务商允许使用的发件邮箱 |

SMTP 连接、读取和写入的超时上限各为 30 秒。验证码请求同步等待邮件服务器受理，整次请求可能超过 30 秒。私聊提醒由后台队列投递。

按 README 编译并生成 `springboot/target/classpath.txt` 后，从仓库根目录运行 `python -B springboot/src/test/python/verify_email.py`。脚本在临时目录创建独立数据库、随机测试身份和仅监听回环地址的 SMTP 接收器，不读取业务库或真实邮件配置。测试通过调整隔离库任务时间加速调度，未验证真实服务商投递。

## 旧库变更顺序

1. 核对目标、备份、表引擎和外键。先用独立实例恢复备份并验证能正常登录。升级时暂停写入，保留原应用版本。备份包含敏感信息，必须加密、限制访问并按保留期清理。
2. 新库已包含用户名唯一索引，无需执行 V001。启用多邮箱提醒仍依赖 V002 和 V003。旧库可用 `SHOW INDEX FROM user` 检查 `uk_user_name`。用下方查询统计重复组数，不输出用户名。确认没有重名、没有同类唯一索引、已评估锁表影响后，单独审批执行 `database/migrations/V001__unique_user_name.sql`。该 DDL 不随密码迁移执行。回退该索引需要另行评估并只撤销本次新增的索引。

```sql
SELECT COUNT(*) AS duplicate_groups
FROM (SELECT user_name FROM user GROUP BY user_name HAVING COUNT(*) > 1) AS groups_found;
```

3. 密码工具与应用启动分离。`database/migrations/PasswordMigration.java` 仅连接本机回环地址，使用专用的 `MIGRATION_DB_PORT`、`MIGRATION_DB_NAME`、`MIGRATION_DB_USERNAME`、`MIGRATION_DB_PASSWORD` 进程变量。通过受保护的本机环境提供，库名填写实际名称，保留空格。工具不会从根目录 `.env` 推断迁移目标。不要把密码放在命令行、SQL 脚本或仓库中。
4. 在仓库根目录先按 README 生成编译输出和依赖类路径。在 PowerShell 中执行默认只读检查。

```powershell
$deps = (Get-Content -LiteralPath springboot/target/classpath.txt -Raw).Trim()
$cp = "springboot/target/classes;$deps"
java -cp $cp database/migrations/PasswordMigration.java
```

检查结果只含模式、已有 BCrypt 数和待迁移数量。若待迁移为 0，无需写入。若有异常格式或超过 72 个 UTF-8 字节的旧密码，工具将停止。先核对异常来源，不要强行转换未知哈希。

5. 只有在备份可恢复、已明确授权且核实目标后，才可在同一会话执行写入。需把目标库名显式传给工具，参数与变量不匹配就会退出。

```powershell
java -cp $cp database/migrations/PasswordMigration.java "--apply=$env:MIGRATION_DB_NAME"
```

写入时事务锁定用户行，跳过已有 BCrypt 值，逐行对原密码进行哈希和匹配验证，仅凭主键更新 `password`。异常时事务回滚。完成后再次执行只读检查，预期 `legacy=0`。验证旧密码可登录、用户 ID 和角色不变、接口无敏感字段，再恢复服务。登录不提供旧明文回退。原有 JWT 必须重新签发。

如提交后出现问题，先停止写入并保留现场，用隔离库核对加密备份与现状，按授权恢复受影响字段并同步回退应用版本。不要直接用整库旧备份覆盖新增业务数据。V002 和 V003 为上文可选邮件模块，后续变更按顺序追加 `V004__说明.sql` 等脚本，记录适用版本、验证和恢复办法。
