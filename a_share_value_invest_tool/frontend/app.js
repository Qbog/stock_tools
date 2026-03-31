const API = "http://127.0.0.1:8000";
let currentCompareItems = [];
let currentSortKey = null;
let currentSortDir = "asc";

function fmtNum(v) {
  if (v === null || v === undefined || v === "") return "";
  const n = Number(v);
  if (Number.isNaN(n)) return String(v);
  if (Math.abs(n) >= 1e12) return (n / 1e12).toFixed(2) + "万亿";
  if (Math.abs(n) >= 1e8) return (n / 1e8).toFixed(2) + "亿";
  if (Math.abs(n) >= 1e4) return (n / 1e4).toFixed(2) + "万";
  return n.toFixed(2);
}

function fmtPct(v) {
  if (v === null || v === undefined || v === "") return "";
  const n = Number(v);
  if (Number.isNaN(n)) return String(v);
  return `${n.toFixed(2)}%`;
}

function sortCompareBy(key) {
  if (currentSortKey === key) {
    currentSortDir = currentSortDir === "asc" ? "desc" : "asc";
  } else {
    currentSortKey = key;
    currentSortDir = "asc";
  }
  renderCompareTable();
}

function renderCompareTable() {
  const tbody = document.querySelector("#compareTable tbody");
  tbody.innerHTML = "";
  let items = [...currentCompareItems];
  if (currentSortKey) {
    items.sort((a, b) => {
      const av = a[currentSortKey];
      const bv = b[currentSortKey];
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      const aa = typeof av === "string" ? av : Number(av);
      const bb = typeof bv === "string" ? bv : Number(bv);
      if (aa < bb) return currentSortDir === "asc" ? -1 : 1;
      if (aa > bb) return currentSortDir === "asc" ? 1 : -1;
      return 0;
    });
  }
  items.forEach((it) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${it.code || ""}</td>
      <td>${it.name || ""}</td>
      <td>${it.industry || ""}</td>
      <td>${fmtNum(it.price)}</td>
      <td>${fmtNum(it.pe)}</td>
      <td>${fmtNum(it.pb)}</td>
      <td>${fmtNum(it.ps)}</td>
      <td>${fmtNum(it.revenue)}</td>
      <td>${fmtNum(it.net_profit)}</td>
      <td>${fmtPct(it.roe)}</td>
      <td>${fmtPct(it.gross_margin)}</td>
      <td>${fmtPct(it.debt_ratio)}</td>
    `;
    tbody.appendChild(tr);
  });
}

async function searchStock() {
  const q = document.getElementById("searchInput").value.trim();
  const res = await fetch(`${API}/api/search?q=${encodeURIComponent(q)}`);
  const data = await res.json();
  const ul = document.getElementById("searchResult");
  ul.innerHTML = "";
  (data.items || []).forEach((it) => {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.textContent = `${it.ts_code} | ${it.name}${it.industry ? ` | ${it.industry}` : ""}`;
    btn.onclick = () => {
      document.getElementById("companyCode").value = it.ts_code;
      loadCompany();
    };
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

async function loadCompany() {
  const code = document.getElementById("companyCode").value.trim();
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}`);
  const data = await res.json();
  const info = data.info || {};
  const m = data.metrics || {};
  document.getElementById("companySummary").innerHTML = `
    <div><b>${info.name || ""}</b> ${info.ts_code || data.code || ""}</div>
    <div>行业：${info.industry || ""}</div>
    <div>最新价：${fmtNum(m.price)} | 总市值：${fmtNum(m.total_mv)} | 报告期：${m.report_date || ""}</div>
    <div>PE：${fmtNum(m.pe)} | PB：${fmtNum(m.pb)} | PS：${fmtNum(m.ps)}</div>
    <div>营收：${fmtNum(m.revenue)} | 净利润：${fmtNum(m.net_profit)}</div>
    <div>ROE：${fmtPct(m.roe)} | 毛利率：${fmtPct(m.gross_margin)} | 资产负债率：${fmtPct(m.debt_ratio)}</div>
    <div>经营现金流(每股)：${fmtNum(m.operating_cf_per_share)} | 营收同比：${fmtPct(m.revenue_yoy)} | 净利同比：${fmtPct(m.profit_yoy)}</div>
  `;
  document.getElementById("companyMetrics").textContent = JSON.stringify(data, null, 2);
}

async function compareCompanies(codesText = null) {
  const codes = (codesText ?? document.getElementById("compareCodes").value).trim();
  const arr = codes.split(",").map((x) => x.trim()).filter(Boolean);
  const res = await fetch(`${API}/api/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ codes: arr }),
  });
  const data = await res.json();
  currentCompareItems = data.items || [];
  renderCompareTable();
}

async function loadPeers() {
  const code = document.getElementById("companyCode").value.trim();
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}/peers?limit=12`);
  const data = await res.json();
  document.getElementById("peerMeta").textContent = data.industry ? `同类公司（行业：${data.industry}）` : "未识别到行业";
  currentCompareItems = data.items || [];
  renderCompareTable();
}

async function loadTrend() {
  const code = document.getElementById("companyCode").value.trim();
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}/trend?limit=8`);
  const data = await res.json();
  const tbody = document.querySelector("#trendTable tbody");
  tbody.innerHTML = "";
  (data.items || []).forEach((it) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${it.report_date || ""}</td>
      <td>${fmtNum(it.revenue)}</td>
      <td>${fmtNum(it.net_profit)}</td>
      <td>${fmtPct(it.roe)}</td>
      <td>${fmtPct(it.gross_margin)}</td>
      <td>${fmtPct(it.debt_ratio)}</td>
      <td>${fmtNum(it.operating_cf_per_share)}</td>
    `;
    tbody.appendChild(tr);
  });
}

window.sortCompareBy = sortCompareBy;
window.searchStock = searchStock;
window.loadCompany = loadCompany;
window.compareCompanies = compareCompanies;
window.loadPeers = loadPeers;
window.loadTrend = loadTrend;
