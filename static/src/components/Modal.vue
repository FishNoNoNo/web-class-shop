<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from "vue";

const open = defineModel("open", { type: Boolean, default: false });

const props = defineProps({
  labelledBy: { type: String, default: undefined },
});

const emit = defineEmits(["close"]);

const panel = ref(null);
let lastFocused = null;

function close() {
  open.value = false;
  emit("close");
}

function onKeydown(event) {
  if (event.key === "Escape") {
    event.preventDefault();
    close();
  }
}

function lockScroll() {
  lastFocused = document.activeElement;
  document.body.style.overflow = "hidden";
  document.addEventListener("keydown", onKeydown);
  nextTick(() => panel.value?.focus());
}

function unlockScroll() {
  document.body.style.overflow = "";
  document.removeEventListener("keydown", onKeydown);
  if (lastFocused instanceof HTMLElement) lastFocused.focus();
  lastFocused = null;
}

watch(open, (value) => {
  if (value) lockScroll();
  else unlockScroll();
});

onBeforeUnmount(unlockScroll);
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-end justify-center overflow-y-auto bg-black/45 p-3 sm:items-center sm:p-6"
        @click.self="close"
      >
        <div
          ref="panel"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="props.labelledBy"
          tabindex="-1"
          class="flex max-h-[min(80vh,720px)] w-full max-w-[560px] flex-col overflow-hidden rounded-xl bg-white text-ink shadow-2xl outline-none"
        >
          <slot />
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.16s ease;
}

.modal-enter-active > div,
.modal-leave-active > div {
  transition:
    transform 0.16s ease,
    opacity 0.16s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-from > div,
.modal-leave-to > div {
  transform: translateY(12px) scale(0.98);
  opacity: 0;
}
</style>
