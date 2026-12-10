<script setup>
import { computed, onMounted, ref } from "vue";

const props = defineProps({
  api: { type: Function, required: true },
});
const emit = defineEmits(["error", "saved"]);

const announcement = ref("");
const enabled = ref(true);
const loading = ref(true);
const saving = ref(false);
const loadedSnapshot = ref("");

const dirty = computed(
  () =>
    JSON.stringify({
      announcement: announcement.value.trim(),
      enabled: enabled.value,
    }) !== loadedSnapshot.value,
);

const MAX = 300;

function snapshot(data) {
  return JSON.stringify({
    announcement: (data.announcement || "").trim(),
    enabled: data.announcement_enabled !== false,
  });
}

async function load() {
  loading.value = true;
  try {
    const data = await props.api("/api/admin/settings");
    announcement.value = data.announcement || "";
    enabled.value = data.announcement_enabled !== false;
    loadedSnapshot.value = snapshot(data);
  } catch (err) {
    emit("error", err.message);
  } finally {
    loading.value = false;
  }
}

async function save() {
  saving.value = true;
  try {
    const data = await props.api("/api/admin/settings", {
      method: "PUT",
      body: JSON.stringify({
        announcement: announcement.value.trim(),
        announcement_enabled: enabled.value,
      }),
    });
    announcement.value = data.announcement || "";
    enabled.value = data.announcement_enabled !== false;
    loadedSnapshot.value = snapshot(data);
    emit("saved", "设置已保存");
  } catch (err) {
    emit("error", err.message);
  } finally {
    saving.value = false;
  }
}

function reset() {
  announcement.value = "";
  enabled.value = true;
}

onMounted(load);
</script>

<template>
  <div class="panel">
    <div class="mb-3 flex items-center justify-between gap-2.5">
      <h2 class="panel-title mb-0">公告设置</h2>
      <span v-if="loading" class="muted">加载中…</span>
    </div>

    <form class="grid gap-3" @submit.prevent="save">
      <label class="flex cursor-pointer items-center gap-2">
        <input v-model="enabled" type="checkbox" class="size-4 accent-brand" />
        <span class="text-[15px]">在首页显示公告</span>
      </label>

      <label class="block">
        <span class="field-label">
          公告内容
          <span class="ml-1">{{ announcement.length }} / {{ MAX }}</span>
        </span>
        <textarea
          v-model="announcement"
          :maxlength="MAX"
          rows="4"
          class="text-input resize-y"
          placeholder="例如：寒假期间上游暂停接单，下单请避开 1 月 20 日至 2 月 5 日。"
        ></textarea>
      </label>

      <p class="muted">
        公告显示在首页标题下方，留空或关闭开关时前台不显示。
      </p>

      <div class="flex flex-wrap gap-2.5">
        <button type="submit" class="btn" :disabled="saving || loading || !dirty">
          {{ saving ? "保存中…" : "保存" }}
        </button>
        <button
          type="button"
          class="btn btn-ghost"
          :disabled="saving || loading || !announcement"
          @click="reset"
        >
          清空内容
        </button>
      </div>
    </form>

    <div v-if="!loading && announcement.trim() && enabled" class="mt-4 border-t border-line pt-3">
      <div class="muted mb-1.5">前台预览</div>
      <div
        class="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-[14px] whitespace-pre-wrap text-amber-900"
      >
        {{ announcement.trim() }}
      </div>
    </div>
  </div>
</template>
