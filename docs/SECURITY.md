# 安全说明

Augur 的 Dashboard（`augur dashboard`）和 REST API（`augur serve`）默认**没有登录**，
设计上只给本机使用。不要把它们直接暴露到公网；需要远程访问时放在带认证的反向代理后面，
并按 [self-hosted-guide.md](self-hosted-guide.md) 开启 API token。

## v15.0.1 的安全修复与迁移说明

### 1. 页面里的存储型 XSS（/thesis、/compare 等）

论点日志、决策、问题、自定义投资人的名字等由用户写入、再由页面显示的内容，
以前有多处直接拼进 HTML。现在：

- 所有模板里拼 HTML 的地方都经过 `escapeHtml`（转义 `& < > " '`），内联事件参数用 `jsArg`，
  URL 片段用 `encodeURIComponent`；`tests/test_dashboard_xss_sweep.py` 静态扫描模板，
  新加的未转义拼接会让测试失败。
- 写入接口同时做校验：`/api/thesis/create`、`/api/questions/add`、`/api/decisions/record`
  的代码按自选股的规则校验，决策动作只能是 buy / sell / hold / wait，文本有长度上限；
  自定义投资人的名字不能含 `` < > " ` ``，权重键同样不能含这些字符或控制字符（最长 64 个字符）。

**迁移：** 无需操作。以前存下的数据照常显示，只是会被转义。

### 2. CORS 默认只允许本机来源

以前 Dashboard 和 REST API 的 CORS 默认是 `*`，任何网页都能读本机服务的响应
（持仓、通知配置里的 bot token 等）。现在默认只允许 `http(s)://localhost`、`127.0.0.1`、
`[::1]`（任意端口）。Dashboard 自己调用自己的接口是同源请求，不受影响。

**迁移：** 如果你有部署在别的域名上的前端要跨域调用 Augur，设置
`AUGUR_CORS_ORIGINS="https://your.app"`（逗号分隔）。确实需要任意来源时，显式设置
`AUGUR_CORS_ORIGINS="*"`。旧变量 `AUGUR_CORS_ALLOW_ORIGINS` 仍作为后备被读取
（v15.1 起只在 `AUGUR_CORS_ORIGINS` 未设置时读取，并在日志里提示已弃用；空值的含义见下文 v15.1 第 4 节）。

### 3. 自定义投资人和通知配置改存到数据目录

以前 Dashboard 把自定义投资人 YAML 写到包目录旁边（`<安装位置>/personas/custom/`），
把通知配置（含 bot token）写到 `<安装位置>/config/notifications.yaml`。前者 CLI / MCP 读不到，
后者在 git 检出里可能被误提交。现在：

- 自定义投资人写到 `<数据目录>/personas/custom/`（数据目录默认 `~/.augur`，可用 `AUGUR_DATA_DIR` 改）。
  注册表按"数据目录 → 仓库 `personas/custom/` → 旧的包旁目录 → 当前目录 `personas/custom/`"
  的顺序读取，同一个 id 以前面的为准。
- 通知配置写到 `<数据目录>/notifications.yaml`，权限 0600；`config.yaml` 保存时也设为 0600。
  旧位置的 `notifications.yaml` 从不写入；v15.1 起第一次读取时复制到数据目录（见下文 v15.1 第 3 节）。
- 接口响应不再返回绝对路径；保存后加载失败时 `hot_loaded` 为 `false`。
- 自定义投资人不能使用内置大师的 id（如 `buffett`），Dashboard 和 MCP `augur_create_persona` 都会拒绝。

**迁移：** 旧位置的文件会继续被读取，无需立即操作。建议把旧的
`personas/custom/*.yaml` 和 `config/notifications.yaml` 移到数据目录，并删除旧文件
（尤其是含 token 的通知配置）。`.gitignore` 已忽略这两个旧位置。

### 4. 手动指标的校验在 CLI / MCP 上与 REST 一致

`augur analyze/consensus/debate --pe nan` 之类以前会给出结论；现在和 REST API 一样拒绝
NaN、无穷大，以及负的价格、市盈率、市净率、市值、负债率、持股比例（CLI 退出码 1，MCP 返回错误文本）。
负的增长率仍然允许。MCP 另外校验 `rsi`（0–100）、`volatility_20d`、`short_interest`、`volume`
（有限、非负）。

### 5. 拒绝来自其他网站的写操作

CORS 只限制"读响应"：`Content-Type: text/plain` 的 POST 属于"简单请求"，浏览器不先预检就会发出，
所以以前任何网页都能让访问者的浏览器改写本机服务的设置（例如把通知 webhook 指到别处、
`/api/config/import` 改任意配置项）。现在 Dashboard 和 REST API 对 POST / PUT / PATCH / DELETE：

- 带 `Origin` 时，只接受与服务本身同源、或在允许的 CORS 来源里（默认本机，见第 2 节）的请求；
  `Origin: null` 一律拒绝；
- 不带 `Origin` 但 `Sec-Fetch-Site: cross-site` 时拒绝；
- 拒绝时返回 403 `{"error": "cross_site_request", ...}`。curl、脚本、MCP 客户端不发这些头，不受影响。

另外，`/api/export` 生成 PDF 的 HTML 会转义标题、表头、单元格和参数（weasyprint 会去取 HTML 里引用的资源，
如 `<img src="file://...">`）；Dashboard 的兜底错误页也转义了内容。

**迁移：** 本机使用无需操作。放在反向代理后面时，代理要传原始的 `Host`（如 nginx 的 `proxy_set_header Host $http_host;`，`location /` 与 `location /ws/` 都要；`$host` 会丢掉非默认端口，见 [self-hosted-guide.md](self-hosted-guide.md)）或 `X-Forwarded-Host`，否则把对外地址加进 `AUGUR_CORS_ORIGINS`。若你的前端部署在别的域名上并需要写操作，也把它加进 `AUGUR_CORS_ORIGINS`。

## v15.1 的安全收尾

### 1. WebSocket（`/ws/*`）检查 `Origin`

WebSocket 握手不受 CORS 约束，以前任何网页都能连上本机的 `/ws/analyze`、`/ws/committee`、
`/ws/prices`、`/ws/workflow`、`/ws/workspace`，读取服务端推送的内容。现在握手的 `Origin`
按与第 5 节相同的规则判断（`augur.cors.foreign_origin`）：与服务本身同源（`Host` /
`X-Forwarded-Host`）或在允许的 CORS 来源里才接受；`Origin: null` 和其他网站一律以 1008 关闭
（HTTP 层面是 403）。不带 `Origin` 的客户端（脚本、命令行工具）不受影响。开启 API token 时，
来源检查先于 token 检查。

**迁移（反向代理用户必看）：** 以前 [self-hosted-guide.md](self-hosted-guide.md) 里的 nginx 配置，
`location /ws/` 没有传 `Host`，nginx 会把 `Host` 改成 `proxy_pass` 的地址（如 `127.0.0.1:8000`），
升级后 Dashboard 的实时分析、工作区同步等 WebSocket 会被拒绝。请在 `location /ws/` 里也加上
`proxy_set_header Host $http_host;`。站点不在默认端口（80/443）上时，`$host` 不带端口，
同源写操作也会被拒绝，所以两处都应使用 `$http_host`（会保留浏览器发来的端口）。
指南已更新，并在本机用真实 nginx 验证过（见下文"验证记录"）。

### 2. 设置接口不再回传密钥

`GET /api/notifications/config`、`GET /api/cron/config`（以及 `PUT` 的响应）不再返回 token、
webhook URL、API key 的值，而是返回 `{"set": true, "last4": "abcd"}`（值不少于 16 个字符时才带
`last4`；未设置为 `{"set": false}`）。`GET /api/config` 保留原来的 `***` + 后 4 位格式，
但现在也覆盖 webhook URL、短值（只显示 `***`）和嵌套的 `datasource_keys`。
`GET /api/config/export` 默认同样脱敏；需要含密钥的完整备份时用 `?include_secrets=1`。

写入接口（`POST /api/notifications/config`、`PUT /api/cron/config`、`POST /api/config/import`
中的 `notifications` / `datasource_keys`）改为**合并**：没传的字段保持原值；密钥字段为空、
`null`、`***…` 或从 GET 读回的 `{"set": true}` 时保留已存的值；传 `{"set": false}` 清除。
这也修复了一个旧问题：信号页只保存阈值和渠道、设置页单独保存某个渠道时，会把其他 token 一起清掉。

**迁移：** 直接读取这些 GET 接口拿 token 的脚本需要改为读 `<数据目录>/notifications.yaml`，
或使用 `/api/config/export?include_secrets=1`。

### 3. 旧位置的 `notifications.yaml` 自动迁移

如果数据目录里还没有 `notifications.yaml`，而旧位置（`<安装位置>/config/notifications.yaml`）有，
第一次读取通知配置时会把内容复制到 `<数据目录>/notifications.yaml`（权限 0600）。旧文件不会被修改、
删除或改权限，也永远不会被写入。只要旧文件还在，服务日志会提示（含完整路径，每个进程一次），
设置页和信号页会弹出提示（不含路径）。数据目录里已有文件时以它为准，不会被旧文件覆盖。

**迁移：** 看到提示后删除旧文件即可。

### 4. `AUGUR_CORS_ORIGINS` 的取值

| 设置 | 含义 |
|---|---|
| 未设置 | 默认：允许本机来源（`localhost` / `127.0.0.1` / `[::1]`，任意端口） |
| `AUGUR_CORS_ORIGINS=""`（设置但为空，或只有空格、逗号） | 不允许任何跨域来源，连本机其他端口也不行；只有服务自己的页面能读响应、发写操作 |
| `AUGUR_CORS_ORIGINS="https://a.example,https://b.example"` | 只允许列出的来源 |
| `AUGUR_CORS_ORIGINS="*"` | 允许任意来源读取（不带凭据）；跨站写操作也会放行，仅在确实需要时使用 |

已弃用的 `AUGUR_CORS_ALLOW_ORIGINS` 只在 `AUGUR_CORS_ORIGINS` 未设置时读取，规则相同（设置但为空也表示不允许跨域），
并在日志里提示一次已弃用。两个变量都设置时以 `AUGUR_CORS_ORIGINS` 为准，即使它是空的。

**迁移：** 以前把 `AUGUR_CORS_ORIGINS` 设成空字符串的部署，等同于默认（允许本机来源）；
现在会拒绝本机其他端口上的前端。需要旧行为时删掉这个变量。

### 5. XSS 静态扫描补齐盲点

`tests/test_dashboard_xss_sweep.py` 现在：扫描 `innerHTML` / `outerHTML` / `insertAdjacentHTML` /
`document.write` 赋值（即使那一行没有 HTML 字面量）；把跨行的 `+` 拼接合成一个表达式检查；
`t(...).replace(...)`、`escapeHtml(...).replace(...)` 要求替换值本身安全；数值类函数名只在整个表达式
就是这个调用时才算安全（以前出现在表达式任意位置都放行）。`signalText()` 是纯文本，不算安全；
`signalLabel()` 是转义后的。每个以前的盲点都有对应的测试样例
（`tests/test_xss_scanner_blind_spots_v151.py`）。新增的 36 处命中逐一核对过，都已转义或只含数字/常量，
未发现需要修复的模板。

### 验证记录（反向代理）

本机用 Homebrew 的 nginx 1.31 做反向代理（Dashboard 在 `127.0.0.1:18731`），用 curl 模拟浏览器
（`--resolve augur.test:<端口>:127.0.0.1`，带 `Origin` / `Sec-Fetch-Site`）：

| 场景 | 旧指南配置（`$host`，`/ws/` 不传 Host），端口 18732 | 新指南配置（两处 `$http_host`），端口 18733 |
|---|---|---|
| 同源写操作 `POST /api/thesis/create` | 403（`$host` 丢了端口） | 200 |
| 外站 `Origin: https://evil.example` 的 `text/plain` 写操作 | 403 | 403 |
| 同源 WebSocket 握手 `/ws/workspace` | 403 | 101 |
| 外站 WebSocket 握手 | 403 | 403 |

旧配置在默认端口（`Host: augur.test`、`Origin: http://augur.test`）下写操作是 200，但 WebSocket 仍是 403。
外站写操作返回 403 后，后端确实没有新增论点。

## 谁需要采取行动

- （v15.1）放在反向代理后面的用户：按 [self-hosted-guide.md](self-hosted-guide.md) 在 `location /` 和
  `location /ws/` 两处都传 `proxy_set_header Host $http_host;`，否则 WebSocket 会被拒绝。
- （v15.1）用脚本从 `GET /api/notifications/config` / `GET /api/cron/config` 读 token 的用户：改读数据目录里的文件，
  或用 `/api/config/export?include_secrets=1`。

- 把 Dashboard 或 REST API 暴露到本机以外（局域网、端口转发、公网）的用户：升级到 v15.0.1，
  检查论点日志、决策、问题和自定义投资人里有没有不认识的内容，并更换通知配置里的 bot token。
- 用过 Dashboard 通知设置的用户：删除旧的 `src/config/notifications.yaml`（或 `<安装位置>/config/notifications.yaml`），
  新文件在 `<数据目录>/notifications.yaml`。

## 后续

- wheel 里顶层包名 `dashboard`、`skills` 过于通用，可能和别的包冲突；改名涉及导入路径和入口点，留到后续版本。
- 没有 CSRF token 和登录：跨站写操作靠 `Origin` / `Sec-Fetch-Site` 检查挡住，WebSocket 已检查 `Origin`（v15.1），
  设置类 GET 不再回传密钥（v15.1）；但其他 GET 接口（持仓、论点等）仍对允许的来源（默认本机任意端口）可读，
  `?include_secrets=1` 的导出也是。在没有登录的前提下，这仍依赖"只在本机使用"。
- ~~WebSocket（`/ws`）不检查 `Origin`~~：v15.1 已处理（见上文 v15.1 第 1 节）。
- ~~GET 接口返回通知 token~~：v15.1 已处理（第 2 节）。
- ~~旧位置的 `notifications.yaml` 仍被读取，不会被自动删除或改权限~~：v15.1 起复制到数据目录并提示删除（第 3 节）；
  旧文件仍不会被自动删除，需要用户自己删。
- ~~`AUGUR_CORS_ORIGINS=""` 语义不明~~：v15.1 已写明（第 4 节）。
