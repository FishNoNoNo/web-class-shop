<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import ToastHost from "../components/ToastHost.vue";
import { useToast } from "../composables/useToast";
import { money } from "../lib/money";
import AdminOrders from "./AdminOrders.vue";
import AdminSettings from "./AdminSettings.vue";

const { toast } = useToast();

const pwd = ref(new URLSearchParams(location.search).get("pwd") || "");
const loginPwd = ref(pwd.value);
const loggedIn = ref(false);
const loggingIn = ref(false);
const products = ref([]);
const saving = ref(false);
const tab = ref("products");

const editingId = ref(null);
const form = reactive({ name: "", cid: "", price: "", description: "" });

const formTitle = computed(() =>
  editingId.value ? `编辑商品 #${editingId.value}` : "新增商品",
);

async function api(path, options = {}) {
  const sep = path.includes("?") ? "&" : "?";
  const resp = await fetch(`${path}${sep}pwd=${encodeURIComponent(pwd.value)}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(data.detail || "请求失败");
  return data;
}

async function loadList() {
  products.value = await api("/api/admin/products");
}

async function boot() {
  if (!pwd.value) return;
  loggingIn.value = true;
  try {
    await loadList();
    loggedIn.value = true;
  } catch (err) {
    toast(err.message, false);
  } finally {
    loggingIn.value = false;
  }
}

function login() {
  pwd.value = loginPwd.value;
  const url = new URL(location.href);
  url.searchParams.set("pwd", pwd.value);
  history.replaceState(null, "", url);
  boot();
}

function resetForm() {
  editingId.value = null;
  Object.assign(form, { name: "", cid: "", price: "", description: "" });
}

function startEdit(item) {
  editingId.value = item.id;
  Object.assign(form, {
    name: item.name,
    cid: item.platform_cid,
    price: money(item.price_cents),
    description: item.description || "",
  });
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function save() {
  const body = {
    name: form.name.trim(),
    platform_cid: form.cid.trim(),
    price_cents: Math.round(Number(form.price) * 100),
    description: form.description.trim(),
    enabled: true,
  };
  if (!body.name || !body.platform_cid || !Number.isFinite(body.price_cents)) {
    return toast("请填写商品名、平台 ID 和单价", false);
  }
  if (editingId.value) {
    const old = products.value.find((item) => item.id === editingId.value);
    body.enabled = old ? old.enabled : true;
  }

  saving.value = true;
  try {
    if (editingId.value) {
      await api(`/api/admin/products/${editingId.value}`, {
        method: "PUT",
        body: JSON.stringify(body),
      });
      toast("已保存");
    } else {
      await api("/api/admin/products", { method: "POST", body: JSON.stringify(body) });
      toast("已新增");
    }
    resetForm();
    await loadList();
  } catch (err) {
    toast(err.message, false);
  } finally {
    saving.value = false;
  }
}

async function toggle(item) {
  try {
    await api(`/api/admin/products/${item.id}`, {
      method: "PUT",
      body: JSON.stringify({
        name: item.name,
        platform_cid: item.platform_cid,
        price_cents: item.price_cents,
        description: item.description,
        enabled: !item.enabled,
      }),
    });
    await loadList();
  } catch (err) {
    toast(err.message, false);
  }
}

async function remove(item) {
  if (!confirm(`确认删除商品 #${item.id}？`)) return;
  try {
    await api(`/api/admin/products/${item.id}`, { method: "DELETE" });
    toast("已删除");
    await loadList();
  } catch (err) {
    toast(err.message, false);
  }
}

onMounted(boot);
</script>

<template>
  <div class="mx-auto max-w-[860px] px-4 pt-6 pb-16">
    <h1 class="mb-4 text-xl font-bold">后台管理</h1>

    <div v-if="!loggedIn" class="panel">
      <h2 class="panel-title">输入管理密码</h2>
      <form class="grid gap-2.5" @submit.prevent="login">
        <label class="block">
          <span class="field-label">密码</span>
          <input v-model="loginPwd" type="text" class="text-input" autocomplete="off" />
        </label>
        <div>
          <button type="submit" class="btn" :disabled="loggingIn">
            {{ loggingIn ? "验证中…" : "进入" }}
          </button>
        </div>
      </form>
    </div>

    <template v-else>
      <div class="mb-4 flex gap-2">
        <button
          type="button"
          class="btn btn-sm"
          :class="{ 'btn-ghost': tab !== 'products' }"
          @click="tab = 'products'"
        >
          商品管理
        </button>
        <button
          type="button"
          class="btn btn-sm"
          :class="{ 'btn-ghost': tab !== 'orders' }"
          @click="tab = 'orders'"
        >
          订单查看
        </button>
        <button
          type="button"
          class="btn btn-sm"
          :class="{ 'btn-ghost': tab !== 'settings' }"
          @click="tab = 'settings'"
        >
          设置
        </button>
      </div>

      <template v-if="tab === 'orders'">
        <AdminOrders :api="api" @error="(msg) => toast(msg, false)" />
      </template>

      <template v-else-if="tab === 'settings'">
        <AdminSettings
          :api="api"
          @error="(msg) => toast(msg, false)"
          @saved="(msg) => toast(msg)"
        />
      </template>

      <template v-else>
      <div class="panel mb-4">
        <h2 class="panel-title">{{ formTitle }}</h2>
        <form class="grid gap-2.5" @submit.prevent="save">
          <div class="grid gap-2.5 sm:grid-cols-[2fr_1fr_1fr]">
            <label class="block">
              <span class="field-label">商品名</span>
              <input v-model="form.name" type="text" class="text-input" required />
            </label>
            <label class="block">
              <span class="field-label">上游平台 ID</span>
              <input v-model="form.cid" type="text" class="text-input" required />
            </label>
            <label class="block">
              <span class="field-label">单价（元）</span>
              <input
                v-model="form.price"
                type="number"
                min="0"
                step="0.01"
                class="text-input"
                required
              />
            </label>
          </div>
          <label class="block">
            <span class="field-label">描述</span>
            <input v-model="form.description" type="text" class="text-input" />
          </label>
          <div class="flex gap-2.5">
            <button type="submit" class="btn" :disabled="saving">
              {{ editingId ? "保存修改" : "保存" }}
            </button>
            <button
              v-if="editingId"
              type="button"
              class="btn btn-ghost"
              @click="resetForm"
            >
              取消编辑
            </button>
          </div>
        </form>
      </div>

      <div class="panel">
        <h2 class="panel-title">商品列表</h2>
        <div class="overflow-x-auto">
          <table class="w-full border-collapse text-sm">
            <thead>
              <tr class="text-[13px] text-muted">
                <th class="border-b border-line px-2 py-2.5 text-left font-medium">ID</th>
                <th class="border-b border-line px-2 py-2.5 text-left font-medium">商品名</th>
                <th class="border-b border-line px-2 py-2.5 text-left font-medium">平台</th>
                <th class="border-b border-line px-2 py-2.5 text-left font-medium">单价</th>
                <th class="border-b border-line px-2 py-2.5 text-left font-medium">状态</th>
                <th class="border-b border-line px-2 py-2.5"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!products.length">
                <td colspan="6" class="px-2 py-6 text-center text-muted">暂无商品</td>
              </tr>
              <tr v-for="item in products" :key="item.id" class="align-top">
                <td class="border-b border-line px-2 py-2.5 whitespace-nowrap">{{ item.id }}</td>
                <td class="border-b border-line px-2 py-2.5 break-all">{{ item.name }}</td>
                <td class="border-b border-line px-2 py-2.5 break-all">
                  {{ item.platform_cid }}
                </td>
                <td class="border-b border-line px-2 py-2.5 whitespace-nowrap">
                  ￥{{ money(item.price_cents) }}
                </td>
                <td class="border-b border-line px-2 py-2.5 whitespace-nowrap">
                  <span
                    class="rounded-full px-2 py-px text-xs"
                    :class="
                      item.enabled
                        ? 'bg-green-50 text-green-700'
                        : 'bg-gray-100 text-muted'
                    "
                  >
                    {{ item.enabled ? "上架" : "下架" }}
                  </span>
                </td>
                <td class="border-b border-line px-2 py-2.5">
                  <div class="flex gap-1.5 whitespace-nowrap">
                    <button
                      type="button"
                      class="btn btn-sm btn-ghost"
                      @click="startEdit(item)"
                    >
                      编辑
                    </button>
                    <button
                      type="button"
                      class="btn btn-sm btn-ghost"
                      @click="toggle(item)"
                    >
                      {{ item.enabled ? "下架" : "上架" }}
                    </button>
                    <button
                      type="button"
                      class="btn btn-sm btn-danger"
                      @click="remove(item)"
                    >
                      删除
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      </template>
    </template>

    <ToastHost />
  </div>
</template>
