# 网课代下单商城 · 设计方案

FastAPI + Vue 3 的小型中转项目：前端只跟本项目通信，上游 API 的 uid/key 由后端注入。

## 一、范围

**做**：商品展示 → 输入网课账号查询课程 → 选课下单 → 直接跳转支付网关 → 支付回调触发上游下单 → 支付完成回跳结果页（单订单展示，手动刷新）；另有独立订单查询页按单号/账号查。

**不做**：用户/登录体系、库存与超卖、退款 UI、定时任务、重试队列、Docker。订单进度不在本地推进，以查上游为准。支付方式不在本项目选，由网关收银台决定。安全性不作为约束（密码明文存储、admin 密码走 query 参数）。

## 二、技术选型

| 用途 | 选择 | 理由 |
|---|---|---|
| Web | FastAPI + uvicorn | 标注即校验，无需模板 |
| 上游 HTTP | httpx（AsyncClient） | 超时、编码处理简单 |
| ORM / 迁移 | SQLAlchemy 2.0 + Alembic | 迁移用成熟方案，不手搓 |
| 配置 | python-dotenv + `.env` | key 不进代码 |
| 前端 | Vue 3 + Vite + Tailwind CSS 4 | 工程化构建，产物 `static/dist` 由 `StaticFiles` 托管 |

异步 SQLAlchemy（aiosqlite）+ 异步 httpx，路由用 `async def`，全项目一条执行模型。

## 三、目录结构

```
shop/
  app.py           # 入口：python app.py 启动；建 app、挂路由、挂静态、upgrade head
  server/
    config.py      # 读 .env
    db.py          # engine / Session / Base
    models.py      # 3 张表
    schemas.py     # 请求/响应模型
    upstream.py    # 上游 get / add / chadan 封装
    payment.py     # MD5 签名、拼支付链接、验回调
    api.py         # 面向前端的路由（含 admin）
    notify.py      # /pay/notify、/pay/return
  alembic/  alembic.ini
  static/           # Vue 3 + Vite + Tailwind 前端工程
    index.html  result.html  order.html  admin.html
    src/  main.js  result.js  admin.js  views/  components/  lib/  composables/
    dist/           # pnpm build 产物，后端托管
  .env.example  requirements.txt  README.md
  docs/
```

只有 `api.py` / `notify.py` 两组路由，不拆 service 层。

## 四、数据表（3 张 + alembic 版本表）

金额统一存**分**（整数）；网课密码明文存储。

### products 商品表

| 字段 | 说明 |
|---|---|
| id | PK |
| name | 商品名 |
| platform_cid | 上游平台 ID（`get`/`add` 的 platform） |
| price_cents | 单课程价格 |
| description | 描述 |
| enabled | 上架开关 |
| created_at / updated_at | |

### orders 订单表

| 字段 | 说明 |
|---|---|
| id | PK，本地单号 `S+时间戳+随机`，即对外单号 |
| product_id / product_name / platform_cid | 商品信息快照 |
| school / account / password | 用户提交的网课信息 |
| courses | JSON，`[{name, id}]` 选中的课程 |
| amount_cents | 金额 = 单价 × 课程数 |
| status | `unpaid` / `paid` / `submitted` / `failed` |
| upstream_orders | JSON，上游 `add` 返回结果，`chadan` 同步后回写 |
| message | 失败原因 |
| paid_at / created_at / updated_at | |

### payments 支付记录表（订单 1:N，允许重新发起）

| 字段 | 说明 |
|---|---|
| id | PK |
| out_trade_no | 唯一，每次发起支付生成 |
| order_id | FK → orders.id |
| pay_type | alipay / wxpay / 空（收银台） |
| amount_cents | |
| trade_no | 支付平台单号 |
| status | `created` / `success` |
| notify_raw | 回调参数 JSON |
| created_at / paid_at | |

索引：`payments.out_trade_no` 唯一、`payments.order_id`、`orders.created_at`。

## 五、接口

### 前端

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/products` | 上架商品列表 |
| POST | `/api/query` | 转发上游 `get`，返回课程列表 |
| POST | `/api/orders` | 建本地订单（unpaid），返回单号与金额 |
| POST | `/api/orders/{id}/pay` | 生成 out_trade_no、签名、返回 `submit.php` 链接（不传 `type` 即收银台） |
| GET | `/api/orders/{id}` | 查单：终态直接返回，否则查上游并回写 |
| GET | `/api/lookup?q=` | 查询订单：按本服务订单号（`id` 列）或网课账号（`account` 列）查，返回 `{orders: [...]}` |

`/api/lookup` 细节：

- 一条 SQL 同时匹配 `id` 和 `account`，订单号命中的排最前，其余按创建时间倒序
- 只查本地库，**没有记录就返回 404**（说明没在本服务下过单），不会凭空请求上游
- 结果里只同步第一单的上游进度，其余用本地快照，点开某条时再单独同步
- 终态订单（上游 `upstream_orders` 全部已完成/已取消）不再请求上游

### 后台（简单密码，query 参数）

所有 `/api/admin/*` 通过 `?pwd=` 传密码，后端与 `.env` 中 `ADMIN_PASSWORD` 比对，不一致返回 401。

| 方法 | 路径 | 作用 |
|---|---|---|
| GET/POST | `/api/admin/products?pwd=xxx` | 列表 / 新增 |
| PUT/DELETE | `/api/admin/products/{id}?pwd=xxx` | 修改 / 删除 |
| GET | `/api/admin/orders?pwd=xxx` | 订单分页列表：`page` / `size` / `q`（订单号、账号、学校模糊）/ `status` |
| GET | `/api/admin/orders/{id}?pwd=xxx` | 订单详情（本地快照，含平台 ID、密码、支付时间） |
| GET | `/api/settings` | 前台公开设置（公告） |
| GET/PUT | `/api/admin/settings?pwd=xxx` | 读取 / 保存设置 |

`admin.html`：

- 打开 `/admin.html?pwd=xxx`，`pwd` 从 `location.search` 读取，存 JS 变量，所有 fetch 自动带上。
- 没带 `pwd` 时页面显示一个密码输入框，提交后 `location.search = '?pwd=' + encodeURIComponent(v)`，刷新仍有效。
- 密码会出现在浏览器历史和访问日志里，按约定接受。
- 两个页签：商品管理（增删改查）、订单查看（分页 + 关键字 + 状态筛选，只读本地库，不请求上游）。

## 设置与公告

配置统一存 `kv_settings` 表（`key` 主键 + `value` 文本 + `updated_at`），方便以后加新配置项：

| key | 含义 | 默认 |
|---|---|---|
| `announcement` | 公告正文 | 空 |
| `announcement_enabled` | 是否在首页显示（`"1"` / `"0"`） | `"1"` |

- `GET /api/settings`（公开）：返回 `{announcement, announcement_enabled}`，公告为空或开关关闭时前台不渲染
- `GET/PUT /api/admin/settings`：后台读取 / 保存，PUT 用 `SettingsIn` 接收扁平字段
- 新增配置项时：`SettingsIn` 加字段、`_read_settings` / `admin_update_settings` 各加一行写入，不用改表结构
- 后台「设置」页签：开关 + 文本域（300 字上限，带字数统计）+ 前台预览 + 未改动时保存按钮置灰
- 首页公告显示在标题下方，琥珀色提示条，可单次关闭（不持久化）

### 支付平台回调

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/pay/notify` | 验签 → 置支付成功 → 触发上游下单 → 返回纯文本 `success` |
| GET | `/pay/return` | 302 到 `/result.html?order=xxx` |

## 六、核心流程

```
查询：浏览器 → /api/query → 上游 act=get → 课程列表
下单：浏览器 → /api/orders → 本地建单(status=unpaid)
支付：浏览器 → /api/orders/{id}/pay → 后端 MD5 签名（不传 type）
      → 返回 https://pay.xxx/submit.php?...&sign=... → 浏览器直接跳转
      → 网关收银台自行选择支付方式，本项目不指定
回调：支付平台 → /pay/notify
      验签 & 金额校验 → payments 置 success → orders 置 paid
      → 调上游 act=add（platform/school/user/pass/kcname/kcid）
      → 成功：存 upstream_orders，status=submitted
      → 失败：status=failed，message=上游错误
      返回 "success"
回跳：支付完成后支付平台自动跳 → /pay/return → 302 /result.html?order=xxx
结果页：只展示这一单，不轮询，可手动刷新；查单走 /order.html
```

## 七、查单规则

`GET /api/orders/{id}`：

1. `upstream_orders` 全部条目 status ∈ {2 已完成, 3 已取消} → 直接返回本地，不碰上游。
2. `status = submitted` 且未终态 → 调 `chadan`（优先 `username=account`，再按上游单号匹配；无匹配再按 id 逐个查），回写快照，返回。
3. `status = unpaid` → 兜底查支付平台订单（`api.php?act=order&out_trade_no=...`），已支付则执行与 notify 相同的“标记已付 + 调 add”，保证回调不通时也能完成下单。
4. `status = failed` → 直接返回错误信息。

## 八、上游与支付对接细节

**upstream.py**

- `get`：实测返回 `{code: 200, msg, userName, userinfo, data: [{id, name, kcjs}]}`；文档里的数字键 `"0"`、`"1"` 格式已兼容。响应原样透传，前端解析。
- `add`：POST 表单；成功 `code=0`，`id` 为逗号分隔的多个上游单号。
- `chadan`：成功 `code=1`（注意与其他两个不同），`data` 为数组。
- 超时 10s，上游错误原样透出 `msg`。

**payment.py**

- 签名：参数按 key 字典序，去掉 `sign`、`sign_type` 和空值，拼成 `a=b&c=d`（值不 URL 编码），接商户 KEY 后 MD5 小写。
- 跳转：`submit.php` 参数链接，URL 编码用于跳转，签名用原值。
- 回调：验签 + `trade_status == TRADE_SUCCESS` + 金额与订单一致。
- 幂等：同一 `out_trade_no` 已 success 不重复处理；订单已 submitted 只记支付不重复 add。

## 九、配置项（.env）

```
UPSTREAM_BASE=http://xmwk.top:443
UPSTREAM_UID=
UPSTREAM_KEY=
PAY_BASE=https://pay.stargrptech.com
PAY_PID=
PAY_KEY=
PUBLIC_BASE_URL=http://localhost:8000
DATABASE_URL=sqlite:///./shop.db
ADMIN_PASSWORD=
```

## 十、边界情况

- notify 与 return 顺序不定、notify 可能重复 → 幂等字段兜住。
- 重复发起支付 → 新 `out_trade_no`，旧记录保留；旧单付款成功只记支付，不重复下单。
- 课程名含英文逗号会破坏上游协议 → 下单前拒绝。
- 上游 `add` 部分成功 → 原样存，按实际有 id 的条目跟踪。
- 本地无公网回调时 → 查单接口主动核对支付平台订单（结果页/订单查询页手动刷新触发）。

## 十一、实现顺序

1. 骨架：config / db / models / alembic 初始迁移 / 启动自动 `upgrade head`
2. 商品后台（含 pwd 校验）+ `upstream.get` + 查询页
3. 建单 + 支付链接
4. notify / return / 结果页 + 订单查询页 + 支付兜底
5. 结果页和样式收尾，README
