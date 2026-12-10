# 网课代下单商城

FastAPI + Vue 3（Vite + Tailwind CSS）的小项目：前端只跟本项目通信，上游 API 的 uid/key 由后端注入。

设计说明见 [docs/design.md](docs/design.md)，上游接口见 [docs/api.md](docs/api.md)，支付接口见 [docs/pay.md](docs/pay.md)。

## 目录

```
app.py           入口：python app.py 启动（托管 static/dist）
server/
  config.py      dotenv 配置
  db.py          异步 engine / AsyncSession
  models.py      products / orders / payments
  schemas.py     请求体模型
  upstream.py    上游 get / add / chadan
  payment.py     支付签名、跳转链接、回调验签、查单
  api.py         业务接口 + admin 接口
  notify.py      /pay/notify、/pay/return
alembic/         迁移（启动时自动 upgrade head）
static/          前端工程（Vue 3 + Vite + Tailwind CSS 4）
  index.html     首页入口
  result.html    支付结果页入口（单订单、不轮询）
  order.html     订单查询入口
  admin.html     商品管理入口
  src/           main.js / result.js / admin.js、views/、components/、lib/
  dist/          pnpm build 产物，后端托管的就是这里
scripts/         冒烟测试（smoke.py）
```

## 启动

```bash
# 后端
python -m venv .venv
.venv/Scripts/activate          # Windows
pip install -r requirements.txt   # 含 aiosqlite，数据库访问是异步的

copy .env.example .env          # 填上游 uid/key、支付 pid/key、ADMIN_PASSWORD

# 前端（首次或改动后）
cd static
pnpm install
pnpm build                      # 产物写入 static/dist，由 FastAPI 直接托管

# 启动
cd ..
.venv/Scripts/python.exe app.py
```

打开 http://localhost:8000 。

管理页：http://localhost:8000/admin.html?pwd=你的密码（商品管理 / 订单查看 / 设置）

### 前端开发

```bash
cd static
pnpm dev        # http://localhost:5173 ，/api 与 /pay 已代理到 8000
```

改动后要记得 `pnpm build`，后端只认 `static/dist`。

## 流程

1. 首页选商品 → 填学校/账号/密码 → 查询课程（后端转发上游 `act=get`，**原始 JSON 透传**）
2. 勾选课程 → 提交：先建本地 `unpaid` 订单，再向后端要支付链接，**直接跳转**支付网关收银台
3. 支付方式不在本项目选：请求不带 `type`，由网关收银台自己选（要固定某方式时才传 `type`）
4. 支付成功：支付平台回调 `/pay/notify` → 验签 → 标记已付 → 调上游 `act=add`
5. 支付完成后网关自动跳回 `/pay/return` → `/result.html?order=xxx`，结果页只展示这一单（不轮询，可手动刷新）

查询、下单、查单的响应都直接透传上游 JSON，不在后端重新组装字段：

- `POST /api/query` → 上游 `act=get` 的完整响应（实际格式：`{code: 200, msg, userName, userinfo, data: [{id, name, kcjs}]}`，已兼容文档里旧的数字键格式）
- `GET /api/orders/{id}` 里的 `upstream_add` → `act=add` 的原始响应
- `GET /api/orders/{id}` 里的 `upstream_orders` → `act=chadan` 返回的原始订单对象数组

查单规则：

- 上游订单全部结束（`status` 为 2/3 或含「完成」「取消」）→ 直接返回本地快照，不再请求上游
- 已提交但未终态 → 调上游 `act=chadan` 同步进度并回写
- 未支付 → 兜底查支付平台订单，已付则补做「标记已付 + 上游下单」（回调不通时也能完成）
- 失败 → 直接返回错误信息

## 查询订单

首页右上角「查询订单」→ `/order.html`：

- 页面默认显示**本机保存的订单**（localStorage，本机下单成功时自动写入，去重 append），进度需点「刷新进度」手动更新
- 输入框支持**订单号或网课账号**，走后端 `GET /api/lookup?q=`：一条 SQL 同时匹配订单 `id` 列和 `account` 列，只查本地库
- 查询结果以列表展示，点任意一条在弹窗里看详情（同课程选择弹窗样式）
- 查不到就说明没在本服务下过单；查询不会自动打开弹窗

`result.html` 只用于支付完成回跳：展示单个订单、可手动刷新，不轮询；打开时会把该单补进本机订单。

## 公告

后台「设置」页签配置，存 `kv_settings` 表：

- 公告显示在首页标题下方，琥珀色提示条，用户可单次关闭
- 开关关掉或内容留空时前台不显示
- 前台通过公开接口 `GET /api/settings` 读取

## 数据库

SQLite，四张表：

- `products`：商品（含上游平台 ID `platform_cid`、单价）
- `orders`：订单快照（课程 JSON、上游 add/chadan 原始返回、状态 `unpaid/paid/submitted/failed`）
- `payments`：支付记录（每次发起支付一条，`out_trade_no` 唯一）
- `kv_settings`：通用键值配置（`key` 主键 + `value` 文本），公告等后台设置存这里，加新配置项不用改表

目前 `kv_settings` 里的键：

| key | 含义 |
|---|---|
| `announcement` | 首页公告正文 |
| `announcement_enabled` | 是否显示公告（`"1"` / `"0"`） |

改表后：

```bash
.venv/Scripts/python.exe -m alembic revision --autogenerate -m "描述"
.venv/Scripts/python.exe -m alembic upgrade head
```

迁移文件自动按 `0001_xxx.py`、`0002_xxx.py` 顺序编号（在 `alembic/env.py` 里实现），无需手填 revision。新目录为空时从 `0001` 开始。

服务启动时也会自动 `upgrade head`。

## 冒烟测试

```bash
.venv/Scripts/python.exe scripts/smoke.py
```

不依赖真实上游，覆盖：商品增删、密码校验、查询、下单、签名、回调验签、幂等回调、查单同步、回跳、回调丢失兜底。

## 上游商品辅助脚本

```bash
# 查看上游分类和商品（cid 即商品表里的 platform_cid）
.venv/Scripts/python.exe scripts/upstream_items.py
.venv/Scripts/python.exe scripts/upstream_items.py --fenlei 5 --json

# 把上游商品批量导入/更新到 products 表（默认只预览）
.venv/Scripts/python.exe scripts/import_products.py
.venv/Scripts/python.exe scripts/import_products.py --write
```

导入按 `platform_cid` 匹配：已存在则更新名称、单价、描述，不存在则新增，不会删除已有商品；上游下架的商品会跳过。

## 注意

- 上游要求请求 IP 白名单，本地调不通上游时先查这个。
- 支付回调需要公网可达的 `PUBLIC_BASE_URL`；本地开发可用内网穿透，或依赖结果页的查单兜底。
- 按项目约定不考虑安全性：网课密码明文存储、admin 密码走 query 参数。
