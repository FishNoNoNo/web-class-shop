const state = {
  product: null,
  info: { school: "", account: "", password: "" },
  courses: [],
  selected: new Set(),
};

const $ = (id) => document.getElementById(id);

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
      $("step-courses").hidden = true;
      $("step-pay").hidden = true;
      state.courses = [];
      state.selected.clear();
    });
  });
}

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
    const data = await api("/api/query", {
      method: "POST",
      body: JSON.stringify({ product_id: state.product.id, ...state.info }),
    });
    state.courses = data.courses;
    state.selected.clear();
    renderCourses(data.userinfo);
    $("step-courses").hidden = false;
    $("step-pay").hidden = true;
  } catch (err) {
    toast(err.message, false);
  } finally {
    $("query-btn").disabled = false;
    $("query-btn").textContent = "查询课程";
  }
}

function renderCourses(userinfo) {
  $("userinfo").textContent = userinfo ? `识别到：${userinfo}` : "";
  const box = $("courses");
  if (!state.courses.length) {
    box.innerHTML = '<p class="muted">没有查询到可下单课程</p>';
  } else {
    box.innerHTML = state.courses
      .map(
        (c, i) => `
        <label class="row course">
          <input type="checkbox" data-i="${i}">
          <span>${escapeHtml(c.name)}</span>
          <span class="muted">${escapeHtml(c.id)}</span>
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
loadProducts().catch((err) => toast(err.message, false));
