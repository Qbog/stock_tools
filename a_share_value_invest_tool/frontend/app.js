const API = "http://127.0.0.1:8000";
let currentCompareItems = [];
let currentSortKey = null;
let currentSortDir = "asc";
const WATCHLIST_KEY = "a_share_value_tool_watchlist";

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

function getWatchlist() {
  try { return JSON.parse(localStorage.getItem(WATCHLIST_KEY) || "[]"); } catch { return []; }
}

function setWatchlist(list) {
  localStorage.setItem(WATCHLIST_KEY, JSON.stringify(list));
  renderWatchlist();
}

function renderWatchlist() {
  const list = getWatchlist();
  const box = document.getElementById("watchlist");
  box.innerHTML = "";
  if (!list.length) {
    box.textContent = "观察池为空";
    return;
  }
  list.forEach((code) => {
    const btn = document.createElement("button");
    btn.textContent = code;
    btn.onclick = () => {
      document.getElementById("companyCode").value = code;
      loadCompany();
    };
    const del = document.createElement("button");
    del.textContent = `移除 ${code}`;
    del.onclick = () => setWatchlist(list.filter((x) => x !== code));
    box.appendChild(btn);
    box.appendChild(del);
  });
}

function addToWatchlist() {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
  const list = getWatchlist();
  if (!list.includes(code)) list.push(code);
  setWatchlist(list);
}

function sortCompareBy(key) {
  if (currentSortKey === key) currentSortDir = currentSortDir === "asc" ? "desc" : "asc";
  else { currentSortKey = key; currentSortDir = "asc"; }
  renderCompareTable();
}

function renderCompareTable() {
  const tbody = document.querySelector("#compareTable tbody");
  tbody.innerHTML = "";
  let items = [...currentCompareItems];
  if (currentSortKey) {
    items.sort((a, b) => {
      const av = a[currentSortKey], bv = b[currentSortKey];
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
      <td>${fmtPct(it.dividend_yield)}</td>
      <td>${fmtNum(it.revenue)}</td>
      <td>${fmtNum(it.net_profit)}</td>
      <td>${fmtPct(it.roe)}</td>
      <td>${fmtPct(it.gross_margin)}</td>
      <td>${fmtPct(it.debt_ratio)}</td>
    `;
    tbody.appendChild(tr);
  });
}

function renderTrendCharts(items) {
  const box = document.getElementById("trendCharts");
  box.innerHTML = "";
  const defs = [
    ["revenue", "营收趋势", "#4e79a7"],
    ["net_profit", "净利润趋势", "#e15759"],
    ["roe", "ROE趋势", "#59a14f"],
  ];
  defs.forEach(([key, title, color]) => {
    const vals = items.map((x) => x[key]).filter((x) => x != null);
    const card = document.createElement("div");
    card.className = "chartbox";
    if (!vals.length) {
      card.innerHTML = `<b>${title}</b><div class='muted'>暂无数据</div>`;
      box.appendChild(card);
      return;
    }
    const all = items.map((x) => x[key]);
    const min = Math.min(...vals), max = Math.max(...vals);
    const w = 260, h = 120, pad = 20;
    const points = all.map((v, i) => {
      const x = pad + (i * (w - pad * 2)) / Math.max(all.length - 1, 1);
      const y = v == null ? null : (h - pad - ((v - min) / Math.max(max - min, 1e-9)) * (h - pad * 2));
      return [x, y];
    }).filter((p) => p[1] != null).map((p) => p.join(",")).join(" ");
    card.innerHTML = `<b>${title}</b><svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><polyline fill="none" stroke="${color}" stroke-width="2" points="${points}" /></svg>`;
    box.appendChild(card);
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
    btn.onclick = () => { document.getElementById("companyCode").value = it.ts_code; loadCompany(); };
    li.appendChild(btn);
    ul.appendChild(li);
  });
}

async function loadCompany() {
  const code = document.getElementById("companyCode").value.trim();
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}`);
  const data = await res.json();
  const info = data.info || {}, m = data.metrics || {}, labels = data.labels || {};
  document.getElementById("companySummary").innerHTML = `
    <div><b>${info.name || ""}</b> ${info.ts_code || data.code || ""}</div>
    <div>行业：${info.industry || ""}</div>
    <div>最新价：${fmtNum(m.price)} | 总市值：${fmtNum(m.total_mv)} | 报告期：${m.report_date || ""}</div>
    <div>PE：${fmtNum(m.pe)} | PB：${fmtNum(m.pb)} | PS：${fmtNum(m.ps)} | 股息率：${fmtPct(m.dividend_yield)}</div>
    <div>营收：${fmtNum(m.revenue)} | 净利润：${fmtNum(m.net_profit)}</div>
    <div>ROE：${fmtPct(m.roe)} | 毛利率：${fmtPct(m.gross_margin)} | 资产负债率：${fmtPct(m.debt_ratio)}</div>
    <div>经营现金流(每股)：${fmtNum(m.operating_cf_per_share)} | 流动比率：${fmtNum(m.current_ratio)} | 速动比率：${fmtNum(m.quick_ratio)}</div>
  `;
  document.getElementById("labelPills").innerHTML = `
    <span class="pill">${labels.valuation || ""}</span>
    <span class="pill">${labels.quality || ""}</span>
    <span class="pill">${labels.growth || ""}</span>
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
  const items = data.items || [];
  renderTrendCharts(items);
  const tbody = document.querySelector("#trendTable tbody");
  tbody.innerHTML = "";
  items.forEach((it) => {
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

async function loadIndustryOverview() {
  const code = document.getElementById("companyCode").value.trim();
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}/industry-overview?limit=20`);
  const data = await res.json();
  const s = data.stats || {}, r = data.ranks || {};
  document.getElementById("industryOverview").innerHTML = `
    行业：${data.industry || ""} ｜ 样本数：${data.count || 0}<br>
    行业中位数：PE ${fmtNum(s.median_pe)} / PB ${fmtNum(s.median_pb)} / ROE ${fmtPct(s.median_roe)} / 毛利率 ${fmtPct(s.median_gross_margin)} / 资产负债率 ${fmtPct(s.median_debt_ratio)}<br>
    行业排名：低PE第 ${r.pe_low_rank || "-"} / 低PB第 ${r.pb_low_rank || "-"} / 高ROE第 ${r.roe_high_rank || "-"} / 高毛利第 ${r.gross_margin_high_rank || "-"} / 低负债第 ${r.debt_ratio_low_rank || "-"}
  `;
}

function exportCompareCsv() {
  const codes = (document.getElementById("compareCodes").value || "").trim();
  if (!codes) return;
  window.open(`${API}/api/compare/export?codes=${encodeURIComponent(codes)}`, "_blank");
}

window.sortCompareBy = sortCompareBy;
window.searchStock = searchStock;
window.loadCompany = loadCompany;
window.compareCompanies = compareCompanies;
window.loadPeers = loadPeers;
window.loadTrend = loadTrend;
window.loadIndustryOverview = loadIndustryOverview;
window.addToWatchlist = addToWatchlist;
window.exportCompareCsv = exportCompareCsv;
renderWatchlist();
