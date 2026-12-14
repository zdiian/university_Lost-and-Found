# Git 分支、迭代与云服务器发布规范

本文档定义 `project` 仓库的日常开发分支、提交、合并与云服务器迭代流程，适用于人工开发以及 Codex / Gemini（Antigravity）双 AI 协作。

---

## 1. 分支模型（轻量稳定版）

本项目采用 **`main` + 短期特性分支** 模型，不额外维护常驻 `develop` 分支，降低个人与双 AI 协作的合并成本：

| 分支 / 标签 | 定位 | 规则 |
| --- | --- | --- |
| `main` | 稳定主干（与云服务器线上版本对齐） | **禁止直接在 `main` 上开发和 commit**；仅接受经过本地测试验证的分支合并 |
| `feat/<主题>` | 新功能开发（如 `feat/email-notify`） | 从最新 `main` 切出，验收通过后合并回 `main` |
| `fix/<主题>` | 线上或测试缺陷修复（如 `fix/login-token`） | 从最新 `main` 切出，验收通过后合并回 `main` |
| `docs/<主题>` | 纯文档整理（如 `docs/git-workflow`） | 从最新 `main` 切出，确认无误后合并回 `main` |
| `chore/<主题>` | 构建脚本、依赖、配置模板调整 | 从最新 `main` 切出，验证通过后合并回 `main` |
| `vX.Y.Z`（Tag） | 云服务器正式发布快照（如 `v1.0.0`、`v1.1.0`） | 每次合并 `main` 并准备部署云服务器时打标签，便于随时回滚 |

### 双 AI（Codex + Gemini）协作分支规则
- **同一需求共用一个功能分支**：前后端联调同一功能（例如邮箱认证 + 回复提醒）时，共用同一条 `feat/<主题>` 分支，依靠 `AGENTS.md` 中的**目录写隔离**和 `docs/sync/` 进度同步，避免拆分多分支带来无意义的合并冲突。
- **独立需求分分支**：彼此无关的新需求各自从 `main` 切新分支，互不阻塞。

---

## 2. 标准迭代闭环（开发 → 测试 → 合并 → 上云）

### 第一步：开工前准备（切分支）
每次开启新需求前，先确保回到干净的 `main` 并拉取最新代码，再切出新分支：

```powershell
git switch main
git pull --ff-only origin main
git switch -c feat/<主题>
```

> **补救场景：如果已经在 `main` 上改了代码但还没提交**
> 直接执行 `git switch -c feat/<主题>`，所有未提交的改动会无损带到新分支，不会丢失任何文件，也不会污染 `main`。

### 第二步：开发与本地验证
在功能分支上完成代码、数据库增量脚本（`database/migrations/Vxxx__*.sql`）与文档更新，并按 `README.md` 执行对应范围的验证：

```powershell
# 1. 后端编译（改动 springboot/ 时必跑）
mvn -f springboot/pom.xml compile org.apache.maven.plugins:maven-dependency-plugin:3.7.0:build-classpath "-Dmdep.outputFile=target/classpath.txt"

# 2. 小程序静态检查（改动 wx/ 时必跑）
node scripts/check-wx.cjs

# 3. 隔离数据库与接口验收（改动后端或迁移脚本时必跑）
python scripts/verify.py

# 4. Vue 管理端构建（改动 vue/ 时必跑）
npm --prefix vue run build
```

### 第三步：提交前安全自检与规范提交
提交前**必须**检查工作区状态与暂存差异，确认没有任何敏感或本地文件混入：

```powershell
git status --short
git diff --cached --stat
```

**严禁提交到仓库的文件**：
- `.env` 及任何包含真实密码、JWT 密钥、SMTP 授权码、DeepSeek Key、`WX_SECRET` 的文件（只允许提交 `.env.example` 模板）；
- `wx/project.config.json`、`wx/project.private.config.json`、`wx/config.local.js`；
- 真实数据库导出（`lost-items.sql`、`*.dump`、`*.bak`）、上传目录 `file/`、`.private/`、构建产物（`target/`、`dist/`）。

**提交信息遵循 Conventional Commits**：
格式：`<type>(<scope>): <简明中文描述>`

- `type`：`feat`（新功能）、`fix`（修复）、`docs`（文档）、`refactor`（重构）、`test`（测试）、`chore`（构建/配置）
- `scope`：`springboot` / `vue` / `wx` / `db` / `mail` / `auth` / `docs` 等
- 示例：
  - `feat(mail): 新增邮箱验证码认证与回复异步邮件提醒`
  - `feat(wx): 个人中心与发帖页接入邮箱绑定和提醒开关`
  - `fix(auth): 修复未认证邮箱触发邮件提醒的问题`

推送功能分支到远端备份或联调：

```powershell
git push -u origin feat/<主题>
```

### 第四步：测试通过后合并回 `main` 并打版本标签
当功能分支完成联调和回归测试后，合入 `main`：

```powershell
git switch main
git pull --ff-only origin main
git merge --no-ff feat/<主题> -m "merge: 合并 feat/<主题> 到 main"
git tag -a v1.1.0 -m "release v1.1.0: 邮箱认证与回复提醒"
git push origin main --follow-tags
```

合并确认无误后，可删除已合入的短期分支保持仓库整洁：

```powershell
git branch -d feat/<主题>
git push origin --delete feat/<主题>
```

### 第五步：云服务器线上迭代清单
仅使用 **`main` 分支（或对应 `vX.Y.Z` 标签）** 的代码迭代云服务器，严禁直接把未测试的功能分支部署到线上：

1. **备份线上数据库**：先 `mysqldump` 备份当前生产库，保留回滚退路。
2. **核对环境变量**：对比 `.env.example` 新增项（如 SMTP 配置），在云服务器进程环境或服务器本地 `.env` 中补齐。
3. **执行增量迁移**：按顺序执行本次版本新增的 `database/migrations/Vxxx__*.sql`（禁止重跑已执行脚本，禁止改写旧迁移）。
4. **更新代码与构建**：在云端或构建机拉取目标 `main`/Tag，重新打包后端 JAR（`mvn package`）与前端静态文件（`vue/dist`），小程序则用微信开发者工具上传新版本提审。
5. **上线烟雾测试**：验证核心登录、列表、发布、本次新增功能是否正常；若出现严重异常，立即回滚到上一个 Tag 与数据库备份。

---

## 3. Git 协作红线（人机通用）

1. **禁止在 `main` 分支直接开发或提交**。
2. **禁止 `git push --force`、重写已推送历史**。
3. **AI 工具不得擅自执行 `git commit`、`git push`、`git merge` 或修改远端/全局 Git 配置**，除非用户当轮明确下达提交或合并指令。
4. **每次改动必须可追溯**：提交前确保 `docs/API.md`、`docs/DATABASE.md`、`.env.example` 与 `docs/sync/` 状态文件同步更新。

---

## 4. 给 Codex 与 Gemini 的开工前 / 完工后标准提示词

每次让 Codex 或 Gemini 执行开发任务时，可直接附带以下提示词（也可作为项目固定前缀）：

```markdown
请严格遵守 `AGENTS.md` 与 `docs/GIT_WORKFLOW.md` 执行本次迭代，按以下「做前 / 做中 / 做完」流程推进：

【做前必查】
1. 检查当前 Git 分支（只读执行 `git branch --show-current` 和 `git status --short`）：
   - 如果当前位于 `main` 分支，立即停止改代码并提醒我先切出 `feat/<主题>` 或 `fix/<主题>` 分支（给出可直接执行的命令）。
2. 阅读 `AGENTS.md` 和 `docs/sync/` 下的最新状态文档，严格遵守前后端目录写隔离，保留现有未提交改动。
3. 确认本次是否涉及新增环境变量（`.env.example`）或数据库增量迁移（`database/migrations/`）。

【做中严守】
1. 仅修改与当前需求直接相关的文件，不泄露任何真实密钥、`.env`、微信本地配置或业务数据。
2. 严禁擅自执行 `git commit`、`git push`、`git merge`、`git reset --hard` 或修改全局 Git 配置。

【做完必交】
1. 按 `README.md` 运行与本次改动对应的验证命令，如实汇报通过项、未执行项与残余风险。
2. 更新对应职责的 `docs/sync/` 状态文档（以及如有变更的 `docs/API.md`、`docs/DATABASE.md`、`.env.example`）。
3. 输出一份精简的「Git 交付检查单」：
   - 本次改动文件清单与敏感文件自检结果（确认无 `.env`/密钥/构建产物）；
   - 建议的 Conventional Commit 提交信息（可直接复制）；
   - 合并到 `main` 及云服务器部署前需要注意的事项（是否需执行 SQL 迁移、是否需补配环境变量）。
```
