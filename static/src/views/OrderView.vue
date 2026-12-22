<script setup>
import { computed, ref } from "vue";
import Modal from "../components/Modal.vue";
import OrderDetail from "../components/OrderDetail.vue";
import ToastHost from "../components/ToastHost.vue";
import { useToast } from "../composables/useToast";
import { fetchJson, orderStatusClass, orderStatusText } from "../lib/order";
import { loadOrders, saveOrders } from "../lib/storage";

const { toast } = useToast();

const input = ref("");
const loading = ref(false);
const searched = ref(false);
const error = ref("");
const remote = ref([]); // 本次查询得到的结果
const local = ref(loadOrders()); // 本机保存的订单
const dialogOpen = ref(false);
const current = ref(null);
const detailLoading = ref(false);
const refreshing = ref(false);

// 查过就展示查询结果，否则展示本机订单
const showRemote = computed(() => searched.value && !error.value);
const list = computed(() => (showRemote.value ? remote.value : local.value));

const title = computed(() => (searched.value ? "查询结果" : "我的订单"));

async function search() {
  const q = input.value.trim();
  if (!q) return toast("请输入订单号或网课账号", false);

  loading.value = true;
  searched.value = true;
  error.value = "";
  remote.value = [];

  try {
    const data = await fetchJson(`/api/lookup?q=${encodeURIComponent(q)}`);
    remote.value = data.orders || [];
    local.value = saveOrders(remote.value);
  } catch (err) {
    error.value = err.message;
  } finally {
    loading.value = false;
  }
}

/** 刷新本机全部订单的进度，并回写 localStorage。 */
async function refreshAll() {
  if (!local.value.length) return toast("还没有订单", false);
  refreshing.value = true;
  const results = await Promise.all(
    local.value.map((item) =>
      fetchJson(`/api/orders/${encodeURIComponent(item.order_id)}`).catch(() => null),
    ),
  );
  const fresh = results.filter(Boolean);
  if (fresh.length) {
    local.value = saveOrders(fresh);
    // 查询结果里同步更新
    if (showRemote.value) {
      remote.value = remote.value.map(
        (item) => fresh.find((f) => f.order_id === item.order_id) || item,
      );
    }
    if (current.value) {
      current.value = fresh.find((f) => f.order_id === current.value.order_id) || current.value;
    }
    toast("已刷新");
  } else {
    toast("刷新失败", false);
  }
  refreshing.value = false;
}

function openDetail(order) {
  current.value = order;
  dialogOpen.value = true;
}

async function refreshOne(order) {
  detailLoading.value = true;
  try {
    const fresh = await fetchJson(`/api/orders/${encodeURIComponent(order.order_id)}`);
    current.value = fresh;
    local.value = saveOrders([fresh]);
    const index = remote.value.findIndex((item) => item.order_id === fresh.order_id);
    if (index >= 0) remote.value[index] = fresh;
    toast("已刷新");
  } catch (err) {
    toast(err.message, false);
  } finally {
    detailLoading.value = false;
  }
}

async function pay(order) {
  try {
    const data = await fetchJson(`/api/orders/${encodeURIComponent(order.order_id)}/pay`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    location.href = data.pay_url;
  } catch (err) {
    toast(err.message, false);
  }
}

function clearQuery() {
  searched.value = false;
  error.value = "";
  remote.value = [];
  input.value = "";
}
</script>

<template>
  <div class="mx-auto max-w-[720px] px-4 pt-6 pb-16">
    <div class="mb-4 flex items-center justify-between gap-3">
      <h1 class="text-xl font-bold">订单查询</h1>
      <a href="/" class="muted transition hover:text-brand">返回首页</a>
    </div>

    <form class="panel mb-4 flex flex-col gap-2.5 sm:flex-row" @submit.prevent="search">
      <input
        v-model="input"
        type="text"
        class="text-input sm:flex-1"
        placeholder="订单号或网课账号"
        autocomplete="off"
        aria-label="订单号或网课账号"
      />
      <button type="submit" class="btn shrink-0" :disabled="loading">
        {{ loading ? "查询中…" : "查询" }}
      </button>
    </form>

    <section class="panel">
      <div class="mb-1 flex items-center justify-between gap-2">
        <h2 class="panel-title mb-0">
          {{ title }}
          <span v-if="list.length" class="muted ml-1">共 {{ list.length }} 单</span>
        </h2>
        <div class="flex items-center gap-2">
          <button
            v-if="searched"
            type="button"
            class="btn btn-sm btn-ghost"
            @click="clearQuery"
          >
            回到我的订单
          </button>
          <button
            type="button"
            class="btn btn-sm"
            :disabled="refreshing || !local.length"
            @click="refreshAll"
          >
            {{ refreshing ? "刷新中…" : "刷新进度" }}
          </button>
        </div>
      </div>
      <p v-if="!error" class="muted mb-3">
        {{
          showRemote
            ? "本次查询结果"
            : "本机保存的订单，进度需手动刷新"
        }}
      </p>

      <template v-if="error">
        <p class="py-2 text-danger">{{ error }}</p>
      </template>

      <template v-else-if="!list.length">
        <p class="py-2 text-muted">还没有订单</p>
      </template>

      <button
        v-for="item in list"
        :key="item.order_id"
        type="button"
        class="block w-full cursor-pointer border-b border-line px-1 py-3 text-left transition last:border-b-0 hover:bg-gray-50"
        @click="openDetail(item)"
      >
        <span class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <span class="text-sm break-all">{{ item.order_id }}</span>
          <span class="text-xs" :class="orderStatusClass(item)">
            {{ orderStatusText(item) }}
          </span>
        </span>
        <span class="mt-0.5 block text-xs text-muted">
          {{ item.product_name }}<template v-if="item.school"> · {{ item.school }}</template> · ￥{{ item.amount }} ·
          {{ (item.courses || []).length }} 门课
        </span>
      </button>
    </section>

    <Modal v-model:open="dialogOpen" labelled-by="order-detail-title">
      <div class="flex items-start justify-between gap-3 border-b border-line px-4.5 pt-4 pb-3">
        <h2 id="order-detail-title" class="text-base font-semibold">订单详情</h2>
        <button
          type="button"
          class="shrink-0 rounded p-1 text-muted transition hover:bg-gray-100 hover:text-ink"
          aria-label="关闭"
          @click="dialogOpen = false"
        >
          <svg viewBox="0 0 20 20" class="size-5" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="m5 5 10 10M15 5 5 15" stroke-linecap="round" />
          </svg>
        </button>
      </div>

      <div class="min-h-20 flex-1 overflow-y-auto overscroll-contain px-4.5 py-3.5">
        <p v-if="detailLoading" class="muted mb-2">正在刷新进度…</p>
        <OrderDetail
          v-if="current"
          :order="current"
          @pay="pay"
          @refresh="refreshOne"
        />
      </div>
    </Modal>

    <ToastHost />
  </div>
</template>
