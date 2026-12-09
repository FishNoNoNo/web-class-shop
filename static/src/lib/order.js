export const STATUS_TEXT = {
  unpaid: "待支付",
  paid: "已支付，正在提交上游…",
  submitted: "已提交，处理中",
  failed: "下单失败",
};

export const UPSTREAM_STATUS = {
  "0": "待处理",
  "1": "进行中",
  "2": "已完成",
  "3": "已取消",
};

export function isFinished(item) {
  const status = String(item?.status ?? "").trim();
  return status === "2" || status === "3" || status.includes("完成") || status.includes("取消");
}

export function allFinished(upstreamOrders) {
  const list = upstreamOrders || [];
  return list.length > 0 && list.every(isFinished);
}

/** 订单整体状态文案：上游全部结束就优先显示「上游已结束」。 */
export function orderStatusText(order) {
  if (!order) return "";
  if (allFinished(order.upstream_orders)) return "上游已结束";
  return STATUS_TEXT[order.status] || order.status || "";
}

/** 订单整体状态色。 */
export function orderStatusClass(order) {
  if (!order) return "text-ink";
  if (allFinished(order.upstream_orders)) return "text-green-600";
  return (
    {
      unpaid: "text-amber-600",
      paid: "text-brand",
      submitted: "text-brand",
      failed: "text-danger",
    }[order.status] || "text-ink"
  );
}

export const upstreamStatusText = (status) =>
  UPSTREAM_STATUS[String(status).trim()] ?? status;

export async function fetchJson(url, options) {
  const resp = await fetch(url, options);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(data.detail || "请求失败");
  return data;
}
