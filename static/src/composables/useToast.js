import { reactive } from "vue";

const state = reactive({
  message: "",
  ok: true,
  visible: false,
});

let timer = null;

export function useToast() {
  function toast(message, ok = true) {
    state.message = message;
    state.ok = ok;
    state.visible = true;
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.visible = false;
    }, 3000);
  }

  return { state, toast };
}
