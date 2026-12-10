<script setup>
import { computed, reactive, ref } from "vue";
import Modal from "../components/Modal.vue";
import ToastHost from "../components/ToastHost.vue";
import { useToast } from "../composables/useToast";
import { api } from "../lib/api";
import { money } from "../lib/money";
import { saveOrder } from "../lib/storage";

const { toast } = useToast();

const products = ref([]);
const loadingProducts = ref(true);
const product = ref(null);

// 公告由后台「设置」页配置，GET /api/settings 公开读取
const notice = ref("");
const noticeDismissed = ref(false);

const info = reactive({ school: "", account: "", password: "" });
const querying = ref(false);

const courses = ref([]);
const userinfo = ref("");
const selected = ref(new Set());
const dialogOpen = ref(false);
const submitting = ref(false);

const totalCents = computed(() =>
  product.value ? product.value.price_cents * selected.value.size : 0,
);

function isSelected(index) {
  return selected.value.has(index);
}

async function loadProducts() {
  loadingProducts.value = true;
  try {
    products.value = await api("/api/products");
  } catch (err) {
    toast(err.message, false);
  } finally {
    loadingProducts.value = false;
  }
}

function chooseProduct(item) {  product.value = item;
  courses.value = [];
  userinfo.value = "";
  selected.value = new Set();
}

// 上游 act=get 的课程列表：实际是 data 数组，兼容旧文档的数字键格式。
function coursesFrom(raw) {
  if (Array.isArray(raw.data)) return raw.data;
  return Object.keys(raw)
    .filter((key) => /^\d+$/.test(key))
    .sort((a, b) => Number(a) - Number(b))
    .map((key) => raw[key])
    .filter((item) => item && typeof item === "object");
}

async function queryCourses() {
  if (!product.value) return toast("请先选择商品", false);
  if (!info.school || !info.account || !info.password) {
    return toast("请填写完整信息", false);
  }

  querying.value = true;
  try {
    const raw = await api("/api/query", {
      method: "POST",
      body: JSON.stringify({ product_id: product.value.id, ...info }),
    });
    if (Number(raw.code) < 0) {
      throw new Error(raw.msg || "查询失败");
    }
    courses.value = coursesFrom(raw);
    userinfo.value = raw.userinfo || raw.userName || "";
    selected.value = new Set();
    dialogOpen.value = true;
  } catch (err) {
    toast(err.message, false);
  } finally {
    querying.value = false;
  }
}

function toggleCourse(index) {
  const next = new Set(selected.value);
  if (next.has(index)) next.delete(index);
  else next.add(index);
  selected.value = next;
}

// 提交 = 建单 + 取支付链接，直接跳网关收银台（不指定支付方式，由网关选择）。
// 建单成功后若支付链接请求失败，重试时复用同一订单，避免产生重复单。
let pending = null;

async function createOrder() {
  if (!selected.value.size) return toast("请选择课程", false);

  const picked = [...selected.value]
    .sort((a, b) => a - b)
    .map((index) => courses.value[index]);

  const body = JSON.stringify({
    product_id: product.value.id,
    ...info,
    courses: picked,
  });

  submitting.value = true;
  try {
    let orderId = pending && pending.body === body ? pending.id : "";
    if (!orderId) {
      const data = await api("/api/orders", { method: "POST", body });
      orderId = data.order_id;
      pending = { body, id: orderId };
      // 下单成功先在本机记一笔，之后到订单页能直接看到
      saveOrder({
        order_id: orderId,
        product_name: product.value.name,
        school: info.school,
        account: info.account,
        courses: picked,
        amount_cents: data.amount_cents,
        amount: data.amount,
        status: data.status || "unpaid",
        message: "",
        upstream_add: {},
        upstream_orders: [],
        created_at: new Date().toISOString(),
      });
    }

    const { pay_url } = await api(
      `/api/orders/${encodeURIComponent(orderId)}/pay`,
      { method: "POST", body: JSON.stringify({}) },
    );
    location.href = pay_url;
  } catch (err) {
    toast(err.message, false);
    submitting.value = false;
  }
}

// 公告加载失败不影响下单，静默忽略
async function loadNotice() {
  try {
    const data = await api("/api/settings");
    if (data.announcement_enabled !== false) {
      notice.value = (data.announcement || "").trim();
    }
  } catch {
    notice.value = "";
  }
}

loadProducts();
loadNotice();
</script>

<template>
  <div class="mx-auto max-w-[720px] px-4 pt-6 pb-16">
    <header class="flex items-start justify-between gap-3">
      <div>
        <h1 class="text-[22px] leading-tight font-bold">网课代下单</h1>
        <p class="muted mt-1">选择商品 → 查询课程 → 下单支付</p>
      </div>
      <a
        href="/order.html"
        class="btn btn-ghost btn-sm mt-1 shrink-0 whitespace-nowrap"
      >
        查询订单
      </a>    </header>

    <div
      v-if="notice && !noticeDismissed"
      class="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-3 text-[14px] text-amber-900"
      role="status"
    >
      <span class="min-w-0 flex-1 whitespace-pre-wrap break-words">{{ notice }}</span>
      <button
        type="button"
        class="shrink-0 rounded p-0.5 text-amber-700/70 transition hover:bg-amber-100 hover:text-amber-900"
        aria-label="关闭公告"
        @click="noticeDismissed = true"
      >
        <svg viewBox="0 0 20 20" class="size-4" fill="none" stroke="currentColor" stroke-width="2">
          <path d="m5 5 10 10M15 5 5 15" stroke-linecap="round" />
        </svg>
      </button>
    </div>

    <section class="panel mt-4">
      <h2 class="panel-title">1. 选择商品</h2>

      <p v-if="loadingProducts" class="muted py-2">商品加载中…</p>
      <p v-else-if="!products.length" class="muted py-2">暂无上架商品</p>

      <div v-else class="grid gap-2.5" role="radiogroup" aria-label="商品">
        <label
          v-for="item in products"
          :key="item.id"
          class="flex cursor-pointer items-start gap-2.5 rounded-lg border bg-white p-3 transition"
          :class="
            product?.id === item.id
              ? 'border-brand bg-brand-soft'
              : 'border-line hover:border-blue-300'
          "
        >
          <input
            type="radio"
            name="product"
            class="mt-1 size-4 shrink-0 accent-brand"
            :checked="product?.id === item.id"
            @change="chooseProduct(item)"
          />
          <span class="min-w-0 flex-1">
            <strong class="block leading-snug">{{ item.name }}</strong>
            <span class="font-semibold text-danger">
              ￥{{ money(item.price_cents) }}
              <small class="font-normal text-muted">/门</small>
            </span>
            <p v-if="item.description" class="muted mt-0.5 break-words">
              {{ item.description }}
            </p>
          </span>
        </label>
      </div>
    </section>

    <section v-if="product" class="panel mt-4">
      <h2 class="panel-title">2. 填写网课信息</h2>
      <form class="grid gap-2.5" @submit.prevent="queryCourses">
        <label class="block">
          <span class="field-label">学校</span>
          <input
            v-model.trim="info.school"
            type="text"
            class="text-input"
            placeholder="如：某某大学"
            autocomplete="off"
          />
        </label>

        <div class="grid gap-2.5 sm:grid-cols-2">
          <label class="block">
            <span class="field-label">网课账号</span>
            <input
              v-model.trim="info.account"
              type="text"
              class="text-input"
              autocomplete="off"
            />
          </label>
          <label class="block">
            <span class="field-label">网课密码</span>
            <input
              v-model="info.password"
              type="password"
              class="text-input"
              autocomplete="off"
            />
          </label>
        </div>

        <div>
          <button type="submit" class="btn" :disabled="querying">
            {{ querying ? "查询中…" : "查询课程" }}
          </button>
        </div>
      </form>
    </section>

    <Modal v-model:open="dialogOpen" labelled-by="course-dialog-title">
      <div class="flex items-start justify-between gap-3 border-b border-line px-4.5 pt-4 pb-3">
        <div class="min-w-0">
          <h2 id="course-dialog-title" class="text-base font-semibold">选择课程</h2>
          <p v-if="userinfo" class="muted mt-0.5 break-words">识别到：{{ userinfo }}</p>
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

      <div class="min-h-20 flex-1 overflow-y-auto overscroll-contain px-4.5">
        <p v-if="!courses.length" class="py-8 text-center text-muted">
          没有查询到可下单课程
        </p>

        <label
          v-for="(course, index) in courses"
          :key="course.id || index"
          class="flex cursor-pointer items-start gap-2.5 border-b border-line px-1 py-3 last:border-b-0"
        >
          <input
            type="checkbox"
            class="mt-1 size-4 shrink-0 accent-brand"
            :checked="isSelected(index)"
            @change="toggleCourse(index)"
          />
          <span class="min-w-0 flex-1">
            <span class="block leading-snug break-words">{{ course.name }}</span>
            <span v-if="course.id" class="mt-1 block text-xs break-all text-muted">
              {{ course.id }}
            </span>
          </span>
        </label>
      </div>

      <div
        class="flex shrink-0 items-center justify-between gap-3 border-t border-line px-4.5 py-3"
      >
        <div class="text-[15px] whitespace-nowrap">
          合计：￥<b class="text-xl text-danger">{{ money(totalCents) }}</b>
        </div>
        <button
          type="button"
          class="btn"
          :disabled="submitting"
          @click="createOrder"
        >
          {{ submitting ? "提交中…" : "提交并支付" }}
        </button>
      </div>
    </Modal>

    <ToastHost />
  </div>
</template>
