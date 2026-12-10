# Vue 3 + Vite + Tailwind CSS 4

网课代下单的前端工程，构建产物输出到 `dist/`，由项目根目录的 FastAPI 直接托管。

## 页面入口

多页应用，三个 HTML 入口各挂一个 Vue 应用：

| 入口 | 源码 | 说明 |
|---|---|---|
| `index.html` | `src/main.js` | 首页：选商品 → 查课程 → 下单 |
| `result.html` | `src/result.js` | 支付结果：单订单展示（不轮询），可手动刷新 |
| `order.html` | `src/order.js` | 订单查询：按订单号/账号查，详情用弹窗 |
| `admin.html` | `src/admin.js` | 后台：商品管理 / 订单查看 / 设置（`?pwd=` 传密码） |

## 目录

```
src/
  views/          HomeView / ResultView / OrderView / AdminView / AdminOrders / AdminSettings
  components/     Modal（自绘弹窗）、OrderDetail（订单详情，结果页与查询弹窗共用）、ToastHost
  composables/    useToast（全局单例提示条）
  lib/            api（fetch 封装）、money（分 → 元）、order（状态映射与文案）、storage（本机订单 localStorage）
  style.css       Tailwind 入口 + @theme 设计变量 + .panel/.btn 等组件类
```

## 命令

```bash
pnpm install
pnpm dev      # http://localhost:5173，/api、/pay 代理到 localhost:8000
pnpm build    # 输出 dist/，后端需要它
pnpm preview
```

样式用 Tailwind 4 的 CSS-first 配置：设计变量写在 `src/style.css` 的 `@theme` 里
（`bg-canvas`、`text-muted`、`border-line`、`bg-brand` 等），常用组合收成 `.panel`、`.btn`、`.text-input` 等组件类。
