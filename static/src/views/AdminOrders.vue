<script setup>
import { computed, onMounted, ref } from "vue";
import Modal from "../components/Modal.vue";
import { orderStatusClass, orderStatusText, upstreamStatusText, isFinished } from "../lib/order";
import { money } from "../lib/money";

const props = defineProps({
  api: { type: Function, required: true },
});
const emit = defineEmits(["error"]);

const keyword = ref("");
const status = ref("");
const page = ref(1);
const size = ref(20);
const total = ref(0);
const pages = ref(1);
const items = ref([]);
const loading = ref(false);

const dialogOpen = ref(false);
const current = ref(null);
const detailLoading = ref(false);

const STATUS_OPTIONS = [
  { value: "", label: "全部状态" },
  { value: "unpaid", label: "待支付" },
  { value: "paid", label: "已支付待提交" },
  { value: "submitted", label: "已提交" },
  { value: "failed", label: "失败" },
];

const rangeText = computed(() => {
  if (!total.value) return "暂无订单";
  const from = (page.value - 1) * size.value + 1;
  const to = Math.min(page.value * size.value, total.value);
  return `第 ${from}–${to} 条，共 ${total.value} 条`;
});

const fmtTime = (value) => (value ? String(value).replace("T", " ").slice(0, 19) : "—");

async function load() {
  loading.value = true;
  try {
    const params = new URLSearchParams({
      page: String(page.value),
      size: String(size.value),
    });
    if (keyword.value.trim()) params.set("q", keyword.value.trim());
    if (status.value) params.set("status", status.value);

    const data = await props.api(`/api/admin/orders?${params}`);
    items.value = data.items;
    total.value = data.total;
    pages.value = data.pages;
  } catch (err) {
    emit("error", err.message);
  } finally {
    loading.value = false;
  }
}

function search() {
  page.value = 1;
  load();
}

function go(target) {
  const next = Math.min(Math.max(1, target), pages.value);
  if (next === page.value) return;
  page.value = next;
  load();
}

function changeSize(event) {
  size.value = Number(event.target.value);
  page.value = 1;
  load();
}

async function openDetail(item) {
  current.value = item;
  dialogOpen.value = true;
  detailLoading.value = true;
  try {
    // 后台详情带平台 ID、密码、支付时间
    current.value = await props.api(
      `/api/admin/orders/${encodeURIComponent(item.order_id)}`,
    );
  } catch (err) {
    emit("error", err.message);
  } finally {
    detailLoading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="panel">
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2.5">
      <h2 class="panel-title mb-0">订单列表</h2>
      <div class="flex flex-wrap items-center gap-2">
        <input
          v-model="keyword"
          type="text"
          class="text-input w-40 py-1.5 text-sm sm:w-44"
          placeholder="订单号 / 账号 / 学校"
          autocomplete="off"
          @keyup.enter="search"
        />
        <select
          v-model="status"
          class="text-input w-30 py-1.5 text-sm"
          @change="search"
        >
          <option v-for="opt in STATUS_OPTIONS" :key="opt.value" :value="opt.value">
            {{ opt.label }}
          </option>
        </select>
        <button type="button" class="btn btn-sm" :disabled="loading" @click="search">
          {{ loading ? "加载中…" : "查询" }}
        </button>
      </div>
    </div>

    <div class="overflow-x-auto">
      <table class="w-full border-collapse text-sm">
        <thead>
          <tr class="text-[13px] text-muted">
            <th class="border-b border-line px-2 py-2.5 text-left font-medium">账号</th>
            <th class="hidden border-b border-line px-2 py-2.5 text-left font-medium md:table-cell">
              商品
            </th>
            <th class="hidden border-b border-line px-2 py-2.5 text-left font-medium sm:table-cell">
              学校
            </th>
            <th class="hidden border-b border-line px-2 py-2.5 text-left font-medium md:table-cell">
              课程
            </th>
            <th class="border-b border-line px-2 py-2.5 text-left font-medium">金额</th>
            <th class="border-b border-line px-2 py-2.5 text-left font-medium">状态</th>
            <th class="hidden border-b border-line px-2 py-2.5 text-left font-medium lg:table-cell">
              下单时间
            </th>
            <th class="hidden border-b border-line px-2 py-2.5 text-left font-medium lg:table-cell">
              订单号
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!items.length">
            <td colspan="8" class="px-2 py-6 text-center text-muted">
              {{ loading ? "加载中…" : "暂无订单" }}
            </td>
          </tr>
          <tr
            v-for="item in items"
            :key="item.order_id"
            class="cursor-pointer align-top transition hover:bg-gray-50"
            @click="openDetail(item)"
          >
            <td class="border-b border-line px-2 py-2.5 break-all">{{ item.account }}</td>
            <td class="hidden border-b border-line px-2 py-2.5 break-all md:table-cell">
              {{ item.product_name }}
            </td>
            <td class="hidden border-b border-line px-2 py-2.5 break-all sm:table-cell">
              {{ item.school || "—" }}
            </td>
            <td class="hidden border-b border-line px-2 py-2.5 whitespace-nowrap md:table-cell">
              {{ (item.courses || []).length }}
            </td>
            <td class="border-b border-line px-2 py-2.5 whitespace-nowrap">
              ￥{{ item.amount }}
            </td>
            <td class="border-b border-line px-2 py-2.5 whitespace-nowrap">
              <span class="text-xs" :class="orderStatusClass(item)">
                {{ orderStatusText(item) }}
              </span>
            </td>
            <td
              class="hidden border-b border-line px-2 py-2.5 text-xs whitespace-nowrap text-muted lg:table-cell"
            >
              {{ fmtTime(item.created_at) }}
            </td>
            <td
              class="hidden border-b border-line px-2 py-2.5 text-xs break-all text-muted lg:table-cell"
            >
              {{ item.order_id }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="mt-3 flex flex-wrap items-center justify-between gap-2.5">
      <span class="muted">{{ rangeText }}</span>
      <div class="flex flex-wrap items-center gap-2">
        <select
          :value="size"
          class="text-input w-20 py-1 text-sm"
          aria-label="每页条数"
          @change="changeSize"
        >
          <option :value="10">10 条</option>
          <option :value="20">20 条</option>
          <option :value="50">50 条</option>
        </select>
        <button
          type="button"
          class="btn btn-sm btn-ghost"
          :disabled="page <= 1 || loading"
          @click="go(1)"
        >
          首页
        </button>
        <button
          type="button"
          class="btn btn-sm btn-ghost"
          :disabled="page <= 1 || loading"
          @click="go(page - 1)"
        >
          上一页
        </button>
        <span class="text-sm whitespace-nowrap">{{ page }} / {{ pages }}</span>
        <button
          type="button"
          class="btn btn-sm btn-ghost"
          :disabled="page >= pages || loading"
          @click="go(page + 1)"
        >
          下一页
        </button>
        <button
          type="button"
          class="btn btn-sm btn-ghost"
          :disabled="page >= pages || loading"
          @click="go(pages)"
        >
          末页
        </button>
      </div>
    </div>

    <Modal v-model:open="dialogOpen" labelled-by="admin-order-title">
      <div class="flex items-start justify-between gap-3 border-b border-line px-4.5 pt-4 pb-3">
        <div class="min-w-0">
          <h2 id="admin-order-title" class="text-base font-semibold">订单详情</h2>
          <p v-if="current" class="muted mt-0.5 break-all">{{ current.order_id }}</p>
        </div>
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

      <div class="min-h-20 flex-1 overflow-y-auto overscroll-contain px-4.5 py-3.5 text-sm">
        <p v-if="detailLoading" class="muted mb-2">正在加载…</p>

        <template v-if="current">
          <div class="mb-3 text-lg font-semibold" :class="orderStatusClass(current)">
            {{ orderStatusText(current) }}
          </div>
          <p v-if="current.message" class="muted mb-2">{{ current.message }}</p>

          <dl class="mb-3.5 grid grid-cols-[88px_1fr] gap-x-3 gap-y-2.5">
            <dt class="text-muted">订单号</dt>
            <dd class="break-all">{{ current.order_id }}</dd>
            <dt class="text-muted">商品</dt>
            <dd class="break-all">{{ current.product_name }}</dd>
            <dt class="text-muted">平台 ID</dt>
            <dd class="break-all">{{ current.platform_cid || "—" }}</dd>
            <dt class="text-muted">学校</dt>
            <dd class="break-all">{{ current.school || "—" }}</dd>
            <dt class="text-muted">账号</dt>
            <dd class="break-all">{{ current.account }}</dd>
            <dt class="text-muted">密码</dt>
            <dd class="break-all">{{ current.password || "—" }}</dd>
            <dt class="text-muted">金额</dt>
            <dd>￥{{ current.amount }}</dd>
            <dt class="text-muted">下单时间</dt>
            <dd>{{ fmtTime(current.created_at) }}</dd>
            <dt class="text-muted">支付时间</dt>
            <dd>{{ fmtTime(current.paid_at) }}</dd>
            <dt class="text-muted">更新时间</dt>
            <dd>{{ fmtTime(current.updated_at) }}</dd>
            <dt class="text-muted">上游单号</dt>
            <dd class="break-all">
              {{ (current.upstream_add?.id || "").split(",").filter(Boolean).join("，") || "—" }}
            </dd>
          </dl>

          <div>
            <div class="muted">已选课程</div>
            <ul class="list-disc pl-4.5">
              <li v-for="(course, index) in current.courses || []" :key="index">
                {{ course.name }}
                <span v-if="course.id" class="text-xs text-muted">（{{ course.id }}）</span>
              </li>
            </ul>
          </div>

          <div v-if="(current.upstream_orders || []).length" class="mt-3.5 text-[13px]">
            <div class="muted mb-1.5">上游订单进度</div>
            <div
              v-for="(item, index) in current.upstream_orders"
              :key="item.id || index"
              class="mb-2 rounded-lg border border-line px-3 py-2.5"
            >
              <div class="flex flex-wrap items-center gap-x-1.5">
                <b class="font-semibold">#{{ item.id }}</b>
                <span
                  v-if="item.status"
                  class="rounded-full px-2 py-px text-xs"
                  :class="
                    isFinished(item)
                      ? 'bg-green-50 text-green-700'
                      : 'bg-brand-soft text-brand'
                  "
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

          <details v-if="(current.upstream_add && Object.keys(current.upstream_add).length)" class="mt-3.5 text-[13px]">
            <summary class="cursor-pointer text-muted select-none">上游返回原文</summary>
            <pre
              class="mt-1.5 max-h-40 overflow-auto rounded-lg bg-gray-50 p-2.5 text-xs whitespace-pre-wrap break-all"
            >{{ JSON.stringify(current.upstream_add, null, 2) }}</pre>
          </details>
        </template>
      </div>
    </Modal>
  </div>
</template>
