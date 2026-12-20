# Global League（GL）统一登录

> 员工在 Global League 点击入口后，在新标签页直接进入 Octop，无需再次输入账号密码。协议：一次性 `ticket` + 服务端后台验票（依据《Global League 第三方系统接入技术确认稿 v0.1》）。

本文覆盖：工作原理、环境变量、账号映射、错误码、反向代理要求、本地 Mock 自测、测试方法。

---

## 一、功能概览

| 能力 | 说明 |
|---|---|
| 登录入口 | 登录页「GL 统一登录」按钮（仅在配置完整时显示），也可由 GL 菜单直接跳转 `/sso/start`。原有账号密码登录不变 |
| 配置来源 | 只读 `GL_SSO_*` 环境变量，不写入 `config.json` 或数据库。应用凭证不会落盘 |
| 账号映射 | 只按 GL `user_id` 识别。首次登录自动建号（用户名 `gl_<user_id>`，预置 member 角色，无管理权限），之后沿用同一账号并刷新显示名。**不按姓名、手机号或邮箱合并** |
| 会话 | 沿用 Octop 现有 JWT（TTL 与滑动续期不变）。GL 只负责进入，不做同步退出 |
| Schema | 零变更。复用 `sso_providers`（`kind='gl'` 占位行，不存密钥）、`sso_login_states`、`user_sso_identities` |

---

## 二、工作原理

```
浏览器                      Octop                                Global League
  │ GET /sso/start            │                                       │
  │──────────────────────────▶│ 生成 state（32 字节随机，5 分钟）       │
  │◀── 302 + octop_gl_state ──│ 写入 sso_login_states                  │
  │ GET {AUTHORIZE_URL}?app_id&state ────────────────────────────────▶│
  │◀────────────────────────────── 302 /sso/callback?ticket&state ────│
  │ GET /sso/callback         │                                       │
  │──────────────────────────▶│ Cookie state == query state？          │
  │                           │ 原子消费 state（一次性）                 │
  │                           │ POST {VERIFY_URL} ─────────────────────▶│
  │                           │   Authorization: Bearer <APP_SECRET>   │
  │                           │   {"ticket","state"}                   │
  │                           │◀──── {"code":0,"data":{user_id,name}} ─│
  │                           │ 按 user_id 建号/复用，签 60 秒 login_code │
  │◀── 302 /login/sso/complete + octop_gl_session（HttpOnly）          │
  │ POST /sso/session         │                                       │
  │──────────────────────────▶│ 消费 login_code，删除 Cookie            │
  │◀── {access_token, user} ──│                                       │
```

- 落地页地址里**不含** `ticket`、`state`、员工资料或应用凭证。
- `octop_gl_state` 和 `octop_gl_session` 都是 `HttpOnly`、`SameSite=Lax`、`Path=/sso`；HTTPS 下自动加 `Secure`（依据 `X-Forwarded-Proto`，或 `OCTOP_PUBLIC_BASE_URL` 的 scheme）。
- 所有 `/sso/*` 响应都带 `Cache-Control: no-store` 和 `Referrer-Policy: no-referrer`。
- **防重放**：GL 侧 ticket 与 state 绑定且只能成功核销一次；Octop 侧 state 存库并在回调时原子消费，再与浏览器 Cookie 比对。重复回调、过期链接、复制到另一个浏览器的回调链接都会被拒绝。
- **验票失败也会用掉 state**：用户必须回 GL 重新点击入口。网络超时不会自动重试同一张 ticket。

### HTTP 路由

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/sso/status` | `{"enabled": bool, "mock": bool}`，登录页据此显示按钮 |
| GET | `/sso/start?redirect=/chat` | 302 到 GL 授权页；未配置时 302 到 `/login?sso_error=not_configured` |
| GET | `/sso/callback?ticket=…&state=…` | GL 回调地址（需在 GL 侧登记）；成功 302 到 `/login/sso/complete` |
| POST | `/sso/session` | 用交接 Cookie 换取标准登录响应（与 `/api/auth/login` 相同结构）；只能成功一次 |

`/sso/*` 不在 `/api/` 前缀下，不经过 JWT 中间件。

---

## 三、环境变量

| 变量 | 必填 | 说明 |
|---|---|---|
| `GL_SSO_APP_ID` | 是 | GL 分配的应用标识，拼在授权地址 `app_id` 参数上 |
| `GL_SSO_APP_SECRET` | 是 | GL 单独交付的应用凭证，只用于后台验票的 `Authorization: Bearer`。**不要写进仓库、`config.json` 或日志** |
| `GL_SSO_AUTHORIZE_URL` | 是 | 测试：`https://global3.leagueshipping.com/sso/authorize`；生产：`https://global.leagueshipping.com/sso/authorize` |
| `GL_SSO_VERIFY_URL` | 是 | 测试：`https://api.global3.leagueshipping.com/api/v1/sso/verify`；生产：`https://api.global.leagueshipping.com/api/v1/sso/verify` |
| `GL_SSO_BASE_URL` | 否 | 浏览器访问 Octop 的外部地址，如 `https://octop.example.com`（子路径部署时含路径）。用于登录成功/失败后的回跳。留空则按请求头推导 |
| `GL_SSO_CALLBACK_URL` | 否 | 完整回调地址，路径固定为 `/sso/callback`。只在 Mock 模式下用于自跳转；真实回调地址以 GL 侧登记为准。留空则为 `{BASE_URL}/sso/callback` |
| `GL_SSO_MOCK_ENABLED` | 否 | 默认 `false`。仅本地联调可设 `true`，**生产环境禁止开启** |

四个必填项缺任意一项时，登录按钮不显示，`/sso/start` 回跳 `sso_error=not_configured`。修改环境变量后需重启 Octop 进程生效。

`.env*` 文件已被 `.gitignore` 忽略；请勿提交任何包含真实凭证的文件。

---

## 四、账号与角色

- 识别键是 GL `user_id`（按字符串原值保存，不转数字），存于 `user_sso_identities(provider_id, subject)`。
- 首次登录：用户名 `gl_<user_id>`，显示名取 GL `name`，角色为预置 member 角色（与其他 SSO 新建用户一致），无管理权限。管理员可在「用户管理」中调整角色。
- 再次登录：沿用同一账号，显示名同步为 GL 最新 `name`；角色不会被覆盖。
- 同名不同 `user_id`：各自建号。已有的同名本地账号不会被合并。
- 本地账号被停用：拒绝登录（`sso_error=disabled`），不签发会话。
- GL 返回的 `mobile`、`department`、`roles` 本期不使用。

---

## 五、错误码（`/login?sso_error=…`）

| `sso_error` | 触发条件 | 处理建议 |
|---|---|---|
| `not_configured` | 必填环境变量缺失，或系统尚未初始化 | 检查环境变量后重启 |
| `state` | state 缺失、过期（5 分钟）、已使用、或与浏览器 Cookie 不匹配 | 回 GL 重新点击入口 |
| `bad_request` | 回调缺少 ticket；GL 返回 400 | 检查 GL 回调参数 |
| `credentials` | GL 返回 401（应用凭证无效） | 检查 `GL_SSO_APP_SECRET` 与环境是否对应 |
| `forbidden` | GL 返回 403（员工停用或无权限） | 联系管理员 |
| `ticket_invalid` | GL 返回 410（票据无效、过期、已用或绑定不符） | 回 GL 重新点击入口 |
| `unavailable` | GL 返回 5xx，或网络错误/超时（10 秒） | 稍后从入口重试 |
| `verify_failed` | 响应不满足「HTTP 200 + 数字 `code` 为 0 + `user_id`/`name` 非空字符串」 | 联系 GL 核对接口 |
| `disabled` | 本地账号已停用 | 联系管理员 |
| `generic` | 其他本地错误 | 查看服务端日志 |

---

## 六、反向代理（Nginx）要求

```nginx
# 不记录 /sso/callback 的 query string（ticket、state）
log_format octop_noquery '$remote_addr - $remote_user [$time_local] '
                         '"$request_method $uri $server_protocol" $status $body_bytes_sent';

server {
    listen 443 ssl;
    server_name octop.example.com;

    location /sso/callback {
        access_log /var/log/nginx/octop_access.log octop_noquery;
        proxy_pass http://127.0.0.1:8088;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location / {
        proxy_pass http://127.0.0.1:8088;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

- 必须透传 `Host`、`X-Forwarded-Proto`、`X-Forwarded-For`。缺少 `X-Forwarded-Proto` 时 Cookie 不会带 `Secure`，回跳地址也可能变成 `http`（可用 `OCTOP_PUBLIC_BASE_URL` 兜底）。
- `/sso/` 必须反代到 Octop，不能被静态站点或其他服务截走。
- 前端页面与 `/sso/*` 必须**同源**，否则交接 Cookie 无法送达 `/sso/session`。
- 网关和应用日志都不要记录 `Authorization` 请求头。
- Octop 自身的 uvicorn 访问日志已内置过滤：`/sso/callback?…` 会被记录为 `/sso/callback?[redacted]`（`infra/utils/log_redact.py`）。应用日志不输出 ticket、state 或应用凭证。

---

## 七、本地 Mock 自测

无公网回调地址时可用 Mock 跑通闭环（不访问 GL）：

```bash
GL_SSO_MOCK_ENABLED=true uv run octop run
# 浏览器打开 http://127.0.0.1:8088/login，点击「GL 统一登录」
```

Mock 模式下 `/sso/start` 直接 302 回本机 `/sso/callback?ticket=mock-…&state=…`，验票固定返回 `user_id=mock-100001`、`name=GL Mock`，其余流程（state Cookie、一次性消费、建号、交接 Cookie）与真实流程一致。开发模式（`npm run dev`）下 Vite 会把 `/sso` 代理到后端。

---

## 八、测试

```bash
uv run pytest tests/unit/auth/test_gl_sso.py tests/integration/test_sso_gl.py -q
```

覆盖：验票响应解析（成功与各类失败）、state 校验（未知、过期、跨 provider）、重放（同一 state 二次回调不会二次验票）、验票失败后 state 失效、超时不重试、交接码一次性、未配置回跳、按 `user_id` 映射（复用、改名、同名不同 ID、不合并本地账号、停用拒绝）、Mock 分支、访问日志脱敏、HTTP 路由的 Cookie 属性与 `no-store`/`no-referrer` 响应头。
