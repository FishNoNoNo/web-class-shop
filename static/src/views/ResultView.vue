<script setup>
import { onMounted, ref } from "vue";
import OrderDetail from "../components/OrderDetail.vue";
import ToastHost from "../components/ToastHost.vue";
import { useToast } from "../composables/useToast";
import { fetchJson } from "../lib/order";
import { saveOrder } from "../lib/storage";

const { toast } = useToast();

const orderId = new URLSearchParams(location.search).get("order") || "";
const order = ref(null);
const status = ref(orderId ? "loading" : "missing"); // loading / missing / notfound / ready
const error = ref("");

async function load() {
  if (!orderId) return;
  try {
    order.value = await fetchJson(`/api/orders/${encodeURIComponent(orderId)}`);
    status.value = "ready";
    // 支付回跳时本机还没有这单，补进去（同单号去重）
    saveOrder(order.value);
  } catch (err) {
    error.value = err.message;
    status.value = "notfound";
  }
}

function pay() {
  if (!order.value) return;
  fetchJson(`/api/orders/${encodeURIComponent(order.value.order_id)}/pay`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  })
    .then((data) => {
      location.href = data.pay_url;
    })
    .catch((err) => toast(err.message, false));
}

async function refresh() {
  if (!order.value) return;
  try {
    order.value = await fetchJson(
      `/api/orders/${encodeURIComponent(order.value.order_id)}`,
    );
    saveOrder(order.value);
    toast("已刷新");
  } catch (err) {
    toast(err.message, false);
  }
}

onMounted(load);
</script>

<template>
  <div class="mx-auto max-w-[720px] px-4 pt-6 pb-16">
    <div class="mb-4 flex items-center justify-between gap-3">
      <h1 class="text-xl font-bold">支付结果</h1>
      <div class="flex items-center gap-3">
        <a href="/order.html" class="muted transition hover:text-brand">查询订单</a>
        <a href="/" class="muted transition hover:text-brand">返回首页</a>
      </div>
    </div>

    <div class="rounded-[10px] border border-line bg-white p-4.5">
      <p v-if="status === 'missing'" class="text-danger">缺少订单号</p>
      <p v-else-if="status === 'loading'" class="muted">加载中…</p>
      <p v-else-if="status === 'notfound'" class="text-danger">
        {{ error || "未查询到订单" }}
      </p>

      <OrderDetail
        v-else-if="order"
        :order="order"
        @pay="pay"
        @refresh="refresh"
      />
    </div>

    <p v-if="status === 'ready'" class="muted mt-4">
      支付完成后支付平台会自动跳回本页。进度更新可点「刷新进度」，或到
      <a href="/order.html" class="text-brand hover:underline">订单查询</a>
      随时查看。
    </p>

    <ToastHost />
  </div>
</template>
