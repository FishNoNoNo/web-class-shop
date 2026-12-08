const state = {
  product: null,
  info: { school: "", account: "", password: "" },
  courses: [],
  selected: new Set(),
};

const $ = (id) => document.getElementById(id);
const dialog = $("course-dialog");

async function api(path, options = {}) {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || "请求失败");
  }
  return data;
}

function toast(msg, ok = true) {
  const el = $("toast");
  el.textContent = msg;
  el.className = `toast show ${ok ? "" : "error"}`;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => (el.className = "toast"), 3000);
}

function fmtPrice(cents) {
  return (cents / 100).toFixed(2);
}

async function loadProducts() {
  const list = await api("/api/products");
  const box = $("products");
  if (!list.length) {
    box.innerHTML = '<p class="muted">暂无上架商品</p>';
    return;
  }
  box.innerHTML = list
    .map(
      (p) => `
      <label class="card product">
        <input type="radio" name="product" value="${p.id}">
        <div class="card-body">
          <strong>${escapeHtml(p.name)}</strong>
          <span class="price">￥${p.price} <small>/门</small></span>
          <p class="muted">${escapeHtml(p.description || "")}</p>
        </div>
      </label>`
    )
    .join("");
  box.querySelectorAll('input[name="product"]').forEach((input) => {
    input.addEventListener("change", () => {
      state.product = list.find((p) => String(p.id) === input.value);
      $("step-query").hidden = false;
      state.courses = [];
      state.selected.clear();
    });
  });
}

// 上游 act=get 返回什么就原样用：课程直接取 raw.data，不做字段转换。
async function queryCourses(event) {
  event.preventDefault();
  if (!state.product) return toast("请先选择商品", false);

  state.info = {
    school: $("school").value.trim(),
    account: $("account").value.trim(),
    password: $("password").value,
  };
  if (!state.info.school || !state.info.account || !state.info.password) {
    return toast("请填写完整信息", false);
  }

  $("query-btn").disabled = true;
  $("query-btn").textContent = "查询中…";
  try {
    const raw = await api("/api/query", {
      method: "POST",
      body: JSON.stringify({ product_id: state.product.id, ...state.info }),
    });
    if (Number(raw.code) < 0) {
      throw new Error(raw.msg || "查询失败");
    }
    state.courses = Array.isArray(raw.data) ? raw.data : [];
    state.selected.clear();
    renderCourses(raw.userinfo || raw.userName);
    openDialog();
  } catch (err) {
    toast(err.message, false);
  } finally {
    $("query-btn").disabled = false;
    $("query-btn").textContent = "查询课程";
  }
}

function openDialog() {
  if (typeof dialog.showModal === "function") {
    if (!dialog.open) dialog.showModal();
  } else {
    dialog.setAttribute("open", "");
  }
}

function closeDialog() {
  if (typeof dialog.close === "function" && dialog.open) {
    dialog.close();
  } else {
    dialog.removeAttribute("open");
  }
}

function renderCourses(userinfo) {
  $("userinfo").textContent = userinfo ? `识别到：${userinfo}` : "";
  const box = $("courses");
  if (!state.courses.length) {
    box.innerHTML = '<div class="empty">没有查询到可下单课程</div>';
  } else {
    // 上下结构：课程名在上，id 在下
    box.innerHTML = state.courses
      .map(
        (c, i) => `
        <label class="course">
          <input type="checkbox" data-i="${i}">
          <span class="course-body">
            <span class="course-name">${escapeHtml(c.name)}</span>
            <span class="course-id">${escapeHtml(c.id)}</span>
          </span>
        </label>`
      )
      .join("");
    box.querySelectorAll("input[type=checkbox]").forEach((input) => {
      input.addEventListener("change", () => {
        const i = Number(input.dataset.i);
        if (input.checked) state.selected.add(i);
        else state.selected.delete(i);
        updateTotal();
      });
    });
  }
  const body = dialog.querySelector(".dialog-body");
  if (body) body.scrollTop = 0;
  updateTotal();
}

function updateTotal() {
  const unit = state.product.price_cents;
  $("total").textContent = fmtPrice(unit * state.selected.size);
}

async function createOrder() {
  if (!state.selected.size) return toast("请选择课程", false);

  const courses = [...state.selected].map((i) => state.courses[i]);
  $("order-btn").disabled = true;
  try {
    const data = await api("/api/orders", {
      method: "POST",
      body: JSON.stringify({
        product_id: state.product.id,
        ...state.info,
        courses,
      }),
    });
    closeDialog();
    location.href = `result.html?order=${data.order_id}`;
  } catch (err) {
    toast(err.message, false);
    $("order-btn").disabled = false;
  }
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

$("query-form").addEventListener("submit", queryCourses);
$("order-btn").addEventListener("click", createOrder);
// ESC 关闭时恢复按钮状态
dialog.addEventListener("close", () => {
  $("order-btn").disabled = false;
});
loadProducts().catch((err) => toast(err.message, false));
