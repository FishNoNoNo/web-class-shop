<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import ToastHost from "../components/ToastHost.vue";
import { useToast } from "../composables/useToast";

const { toast } = useToast();

const orderId = new URLSearchParams(location.search).get("order") || "";
const order = ref(null);
const missing = ref(!orderId);
const loading = ref(!!orderId);
let pollTimer = null;

const STATUS_TEXT = {
  unpaid: "待支付",
  paid: "已支付，正在提交上游…",
  submitted: "已提交，处理中",
  failed: "下单失败",
};

const UPSTREAM_STATUS = {
  "0": "待处理",
  "1": "进行中",
  "2": "已完成",
  "3": "已取消",
};

function isFinished(item) {
  const status = String(item.status ?? "").trim();
  return status === "2" || status === "3" || status.includes("完成") || status.includes("取消");
}

const upstream = computed(() => order.value?.upstream_orders ?? []);
const allDone = computed(
  () => upstream.value.length > 0 && upstream.value.every(isFinished),
);

const statusKey = computed(() => {
  if (allDone.value) return "done";
  return order.value?.status ?? "";
});

const statusText = computed(() => {
  if (allDone.value) return "上游已结束";
  const status = order.value?.status ?? "";
  return STATUS_TEXT[status] || status;
});

const statusClass = computed(
  () =>
    ({
      unpaid: "text-amber-600",
      paid: "text-brand",
      submitted: "text-brand",
      done: "text-green-600",
      failed: "text-danger",
    })[statusKey.value] || "text-ink",
);

const upstreamStatusText = (status) => UPSTREAM_STATUS[String(status).trim()] ?? status;

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
}

function schedulePoll(next) {
  stopPolling();
  if (missing.value || next.status === "failed" || allDone.value) return;
  pollTimer = setInterval(() => refresh(false), 2000);
}

async function refresh(manual) {
  try {
    const resp = await fetch(`/api/orders/${encodeURIComponent(orderId)}`);
    if (!resp.ok) {
      const data = await resp.json().catch(() => ({}));
      throw new Error(data.detail || "订单不存在");
    }
    order.value = await resp.json();
    missing.value = false;
    schedulePoll(order.value);
    if (manual) toast("已刷新");
  } catch (err) {
    toast(err.message, false);
    stopPolling();
  } finally {
    loading.value = false;
  }
}

async function pay() {
  try {
    // 不指定支付方式，由支付网关收银台选择
    const resp = await fetch(`/api/orders/${encodeURIComponent(orderId)}/pay`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || "发起支付失败");
    location.href = data.pay_url;
  } catch (err) {
    toast(err.message, false);
  }
}

onMounted(() => {
  if (missing.value) loading.value = false;
  else refresh(false);
});

onBeforeUnmount(stopPolling);
</script>

<template>
  <div class="mx-auto max-w-[720px] px-4 pt-6 pb-16">
    <h1 class="mb-4 text-xl font-bold">订单结果</h1>

    <div class="rounded-[10px] border border-line bg-white p-4.5">
      <div class="mb-1.5 text-lg font-semibold" :class="statusClass">
        {{ missing ? "缺少订单号" : loading ? "加载中…" : statusText }}
      </div>
      <p v-if="order?.message" class="muted">{{ order.message }}</p>

      <template v-if="order">
        <dl class="my-3.5 grid grid-cols-[88px_1fr] gap-x-3 gap-y-1.5 text-sm">
          <dt class="text-muted">订单号</dt>
          <dd class="break-all">{{ order.order_id }}</dd>
          <dt class="text-muted">商品</dt>
          <dd class="break-all">{{ order.product_name }}</dd>
          <dt class="text-muted">学校</dt>
          <dd class="break-all">{{ order.school }}</dd>
          <dt class="text-muted">账号</dt>
          <dd class="break-all">{{ order.account }}</dd>
          <dt class="text-muted">金额</dt>
          <dd>￥{{ order.amount }}</dd>
        </dl>

        <div>
          <div class="muted">已选课程</div>
          <ul class="list-disc pl-4.5 text-sm">
            <li v-for="(course, index) in order.courses || []" :key="index">
              {{ course.name }}
            </li>
          </ul>
        </div>

        <div v-if="upstream.length" class="mt-3.5 text-[13px]">
          <div class="muted mb-1.5">上游订单进度</div>
          <div
            v-for="(item, index) in upstream"
            :key="item.id || index"
            class="mb-2 rounded-lg border border-line px-3 py-2.5"
          >
            <div class="flex flex-wrap items-center gap-x-1.5">
              <b class="font-semibold">#{{ item.id }}</b>
              <span
                v-if="item.status"
                class="rounded-full bg-brand-soft px-2 py-px text-xs text-brand"
              >
                {{ upstreamStatusText(item.status) }}
              </span>
            </div>
            <div v-if="item.kcname" class="muted">{{ item.kcname }}</div>
            <div v-if="item.process">{{ item.process }}</div>
            <div v-if="item.remarks" class="muted">备注：{{ item.remarks }}</div>
            <div v-if="item.addtime" class="muted">下单：{{ item.addtime }}</div>
          </div>
        </div>

        <div class="mt-4.5 flex flex-wrap gap-2.5">
          <template v-if="order.status === 'unpaid'">
            <button type="button" class="btn" @click="pay">重新支付</button>
            <button type="button" class="btn btn-ghost" @click="refresh(true)">
              我已完成支付
            </button>
          </template>
          <a v-if="allDone || order.status === 'failed'" href="/" class="btn btn-ghost">
            返回首页
          </a>
        </div>
      </template>
    </div>

    <ToastHost />
  </div>
</template>
