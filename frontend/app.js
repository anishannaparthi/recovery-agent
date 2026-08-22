const API = "";

const el = (id) => document.getElementById(id);

function money(n) {
  return "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 });
}

async function refreshAnalytics() {
  const res = await fetch(`${API}/analytics`);
  const a = await res.json();
  el("m-revenue").textContent = money(a.total_revenue_recovered);
  el("m-actioned").textContent = a.total_actioned;
  el("m-conversion").textContent = Math.round(a.conversion_rate * 100) + "%";
  el("m-atrisk").textContent = money(a.total_cart_value_at_risk);
}

function actionClass(action) {
  if (action.startsWith("discount") || action === "bundle") return "discount";
  if (action === "payment_plan") return "plan";
  return "";
}

async function refreshFeed() {
  const res = await fetch(`${API}/decisions?limit=50`);
  const decisions = await res.json();
  const feed = el("feed");
  feed.innerHTML = "";
  decisions.forEach((d) => {
    const item = document.createElement("div");
    item.className = "feed-item";
    item.innerHTML = `
      <span class="cart-id">cart#${d.cart_id}</span> →
      <span class="action-tag ${actionClass(d.action)}">${d.action}</span>
      confidence <b>${Math.round(d.confidence * 100)}%</b> ·
      net ${money(d.net_expected_value)}
      <span class="outcome-tag ${d.outcome}">[${d.outcome}]</span>
      <span class="reasoning">${d.reasoning}</span>
    `;
    feed.appendChild(item);
  });
}

async function refreshLeaderboard() {
  const res = await fetch(`${API}/leaderboard`);
  const rows = await res.json();
  const body = el("learn-body");
  body.innerHTML = "";
  rows.forEach((r) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${r.segment}</td>
      <td>${r.action}</td>
      <td>${r.pulls}</td>
      <td>${Math.round(r.conversion_rate * 100)}%</td>
      <td>${money(r.avg_net_revenue)}</td>
    `;
    body.appendChild(tr);
  });
}

async function refreshAll() {
  await Promise.all([refreshAnalytics(), refreshFeed(), refreshLeaderboard()]);
}

async function withLoading(btn, fn) {
  btn.disabled = true;
  const original = btn.textContent;
  btn.textContent = "Working…";
  try {
    await fn();
  } finally {
    btn.disabled = false;
    btn.textContent = original;
  }
}

el("btn-seed").addEventListener("click", () =>
  withLoading(el("btn-seed"), async () => {
    await fetch(`${API}/carts/seed?count=40`, { method: "POST" });
    await refreshAll();
  })
);

el("btn-run").addEventListener("click", () =>
  withLoading(el("btn-run"), async () => {
    await fetch(`${API}/agent/run?limit=25`, { method: "POST" });
    await refreshAll();
  })
);

el("btn-simulate").addEventListener("click", () =>
  withLoading(el("btn-simulate"), async () => {
    await fetch(`${API}/agent/simulate-outcomes`, { method: "POST" });
    await refreshAll();
  })
);

refreshAll();
setInterval(refreshAll, 8000);
