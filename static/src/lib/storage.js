const KEY = "shop.orders";
const LIMIT = 100;

function read() {
  try {
    const list = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(list) ? list.filter((item) => item && item.order_id) : [];
  } catch {
    return [];
  }
}

function write(list) {
  try {
    localStorage.setItem(KEY, JSON.stringify(list.slice(0, LIMIT)));
  } catch {
    // 存储不可用（隐私模式等）时静默降级，页面照常工作
  }
}

/** 本机保存的订单，最新在前。 */
export function loadOrders() {
  return read();
}

/** 按订单号合并（去重 append），已存在则整条替换。 */
export function saveOrder(order) {
  if (!order?.order_id) return read();
  const list = read().filter((item) => item.order_id !== order.order_id);
  list.unshift(order);
  write(list);
  return list.slice(0, LIMIT);
}

export function saveOrders(orders) {
  let list = read();
  for (const order of orders || []) {
    if (!order?.order_id) continue;
    list = [order, ...list.filter((item) => item.order_id !== order.order_id)];
  }
  write(list);
  return list.slice(0, LIMIT);
}
