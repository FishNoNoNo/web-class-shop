<script setup>
import { useToast } from "../composables/useToast";

const { state } = useToast();
</script>

<template>
  <div
    class="pointer-events-none fixed inset-x-0 bottom-6 z-[100] flex justify-center px-4"
    aria-live="polite"
    aria-atomic="true"
  >
    <div
      class="max-w-[90vw] rounded-lg px-4 py-2.5 text-white shadow-lg transition duration-200"
      :class="[
        state.ok ? 'bg-gray-900' : 'bg-danger',
        state.visible ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0',
      ]"
    >
      {{ state.message }}
    </div>
  </div>
</template>
