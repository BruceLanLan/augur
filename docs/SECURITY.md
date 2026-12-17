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
`AUGUR_CORS_ORIGINS="*"`。旧变量 `AUGUR_CORS_ALLOW_ORIGINS` 仍作为后备被读取。

### 3. 自定义投资人和通知配置改存到数据目录

以前 Dashboard 把自定义投资人 YAML 写到包目录旁边（`<安装位置>/personas/custom/`），
把通知配置（含 bot token）写到 `<安装位置>/config/notifications.yaml`。前者 CLI / MCP 读不到，
后者在 git 检出里可能被误提交。现在：

- 自定义投资人写到 `<数据目录>/personas/custom/`（数据目录默认 `~/.augur`，可用 `AUGUR_DATA_DIR` 改）。
  注册表按"数据目录 → 仓库 `personas/custom/` → 旧的包旁目录 → 当前目录 `personas/custom/`"
  的顺序读取，同一个 id 以前面的为准。
- 通知配置写到 `<数据目录>/notifications.yaml`，权限 0600；`config.yaml` 保存时也设为 0600。
  旧位置的 `notifications.yaml` 仍会被读取（只读，不再写）。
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

**迁移：** 本机使用无需操作。放在反向代理后面时，代理要传原始的 `Host`（如 nginx 的 `proxy_set_header Host $host;`，见 [self-hosted-guide.md](self-hosted-guide.md)）或 `X-Forwarded-Host`，否则把对外地址加进 `AUGUR_CORS_ORIGINS`。若你的前端部署在别的域名上并需要写操作，也把它加进 `AUGUR_CORS_ORIGINS`。

## 谁需要采取行动

- 把 Dashboard 或 REST API 暴露到本机以外（局域网、端口转发、公网）的用户：升级到 v15.0.1，
  检查论点日志、决策、问题和自定义投资人里有没有不认识的内容，并更换通知配置里的 bot token。
- 用过 Dashboard 通知设置的用户：删除旧的 `src/config/notifications.yaml`（或 `<安装位置>/config/notifications.yaml`），
  新文件在 `<数据目录>/notifications.yaml`。

## 后续（未在 v15.0.1 处理）

- wheel 里顶层包名 `dashboard`、`skills` 过于通用，可能和别的包冲突；改名涉及导入路径和入口点，留到后续版本。
- 没有 CSRF token：第 5 节的 `Origin` / `Sec-Fetch-Site` 检查挡住了浏览器发出的跨站写操作，
  但 WebSocket（`/ws`）不检查 `Origin`，GET 接口（包括返回通知 token 的设置接口）对本机来源可读。
  在没有登录的前提下，这仍依赖"只在本机使用"。
- 旧位置的 `notifications.yaml` 仍被读取，不会被自动删除或改权限。
