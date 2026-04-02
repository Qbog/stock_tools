const API = "http://127.0.0.1:8000";
let currentCompareItems = [];
let currentSortKey = null;
let currentSortDir = "asc";
let currentPricePeriod = "1y";
let currentCompanyCode = "";
let analysisTemplates = [];
const WATCHLIST_KEY = "a_share_value_tool_watchlist";

function fmtNum(v) {
  if (v === null || v === undefined || v === "") return "--";
  const n = Number(v);
  if (Number.isNaN(n)) return String(v);
  if (Math.abs(n) >= 1e12) return (n / 1e12).toFixed(2) + "万亿";
  if (Math.abs(n) >= 1e8) return (n / 1e8).toFixed(2) + "亿";
  if (Math.abs(n) >= 1e4) return (n / 1e4).toFixed(2) + "万";
  return n.toFixed(2);
}

function fmtPct(v) {
  if (v === null || v === undefined || v === "") return "--";
  const n = Number(v);
  if (Number.isNaN(n)) return String(v);
  return `${n.toFixed(2)}%`;
}

function fmtDate(v) {
  return v || "--";
}

function getWatchlist() {
  try {
    return JSON.parse(localStorage.getItem(WATCHLIST_KEY) || "[]");
  } catch {
    return [];
  }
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

function metricCard(title, value, sub = "") {
  return `<div class="metric-card"><div class="metric-title">${title}</div><div class="metric-value">${value}</div><div class="metric-sub">${sub}</div></div>`;
}

function formatSourceInfo(meta) {
  const s = meta?.sources || {};
  const d = meta?.dates || {};
  return `报价源：${s.price || "--"} ｜ 财报源：${s.finance || "--"} ｜ 基础信息源：${s.profile || "--"}<br>报价日期：${fmtDate(d.price_date)} ｜ 财报日期：${fmtDate(d.report_date)}`;
}

function formatMissingHint(metaOrItem) {
  const fields = metaOrItem?.missing_fields || [];
  if (!fields.length) return "关键字段完整";
  return `关键字段缺失：${fields.join("、")}`;
}

function sourceLineOfItem(it) {
  return `报价:${it.price_source || "--"} / 财报:${it.finance_source || "--"}`;
}

function renderStructureTable(tableId, items) {
  const tbody = document.querySelector(`${tableId} tbody`);
  tbody.innerHTML = "";
  (items || []).forEach((it) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${it.name || ""}</td>
      <td>${fmtNum(it.value)}</td>
      <td>${fmtPct(it.share_pct)}</td>
    `;
    tbody.appendChild(tr);
  });
}

async function loadStructureAnalysis() {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
  currentCompanyCode = code;
  const reportDate = document.getElementById("structureReportDate").value.trim();
  const qs = reportDate ? `?report_date=${encodeURIComponent(reportDate)}` : "";
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}/structure${qs}`);
  const data = await res.json();
  renderStructureTable("#structureAssetTable", data.asset_items || []);
  renderStructureTable("#structureLiabTable", data.liability_equity_items || []);
  const missingCls = (data.missing_fields || []).length ? "warn-text" : "ok-text";
  document.getElementById("structureMeta").innerHTML = `
    报告期：${fmtDate(data.report_date)} ｜ 数据源：${data.source || "--"}<br>
    <span class="${missingCls}">${data.missing_hint || ""}</span>
  `;
}

function exportStructureCsv() {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
  const reportDate = document.getElementById("structureReportDate").value.trim();
  const qs = reportDate ? `?report_date=${encodeURIComponent(reportDate)}` : "";
  window.open(`${API}/api/company/${encodeURIComponent(code)}/structure/export${qs}`, "_blank");
}

function renderTemplateOptions(items) {
  const sel = document.getElementById("analysisTemplateSelect");
  sel.innerHTML = "";
  (items || []).forEach((it) => {
    const opt = document.createElement("option");
    opt.value = it.id;
    opt.textContent = `${it.name} (${it.id})`;
    sel.appendChild(opt);
  });
}

async function loadTemplateOptions() {
  const res = await fetch(`${API}/api/analysis/templates`);
  const data = await res.json();
  analysisTemplates = data.items || [];
  renderTemplateOptions(analysisTemplates);
}

function renderTemplateTable(payload) {
  const thead = document.querySelector("#analysisTemplateTable thead");
  const tbody = document.querySelector("#analysisTemplateTable tbody");
  thead.innerHTML = "";
  tbody.innerHTML = "";

  const cols = payload?.template?.columns || [];
  const headerRow = document.createElement("tr");
  headerRow.innerHTML = `<th>报告期</th>${cols.map((x) => `<th>${x}</th>`).join("")}`;
  thead.appendChild(headerRow);

  (payload.items || []).forEach((row) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${row.report_date || ""}</td>${cols
      .map((c) => {
        const val = row[c];
        const showPct = ["roe", "gross_margin", "debt_ratio", "revenue_yoy", "profit_yoy"].includes(c);
        return `<td>${showPct ? fmtPct(val) : fmtNum(val)}</td>`;
      })
      .join("")}`;
    tbody.appendChild(tr);
  });
}

async function loadTemplateAnalysis() {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
  currentCompanyCode = code;
  const templateId = document.getElementById("analysisTemplateSelect").value;
  const limit = Number(document.getElementById("analysisTemplateLimit").value || 8);
  const res = await fetch(
    `${API}/api/company/${encodeURIComponent(code)}/analysis/template/${encodeURIComponent(templateId)}?limit=${encodeURIComponent(limit)}`
  );
  const data = await res.json();
  renderTemplateTable(data);
  document.getElementById("analysisTemplateMeta").textContent = `模板：${data?.template?.name || templateId} ｜ 数据源：${data.source || "--"} ｜ 条数：${data.count || 0} ｜ ${data.missing_hint || ""}`;
}

function exportTemplateAnalysisCsv() {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
  const templateId = document.getElementById("analysisTemplateSelect").value;
  const limit = Number(document.getElementById("analysisTemplateLimit").value || 8);
  window.open(
    `${API}/api/company/${encodeURIComponent(code)}/analysis/template/${encodeURIComponent(templateId)}/export?limit=${encodeURIComponent(limit)}`,
    "_blank"
  );
}

function sortCompareBy(key) {
  if (currentSortKey === key) currentSortDir = currentSortDir === "asc" ? "desc" : "asc";
  else {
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
      const av = a[currentSortKey],
        bv = b[currentSortKey];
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
      <td>${fmtPct(it.revenue_yoy)}</td>
      <td>${fmtPct(it.profit_yoy)}</td>
      <td>${fmtDate(it.price_date)}</td>
      <td>${fmtDate(it.report_date)}</td>
      <td>${sourceLineOfItem(it)}</td>
      <td class="${(it.missing_fields || []).length ? "warn-text" : "ok-text"}">${it.missing_hint || "关键字段完整"}</td>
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
    const min = Math.min(...vals),
      max = Math.max(...vals);
    const w = 260,
      h = 120,
      pad = 20;
    const points = all
      .map((v, i) => {
        const x = pad + (i * (w - pad * 2)) / Math.max(all.length - 1, 1);
        const y =
          v == null
            ? null
            : h - pad - ((v - min) / Math.max(max - min, 1e-9)) * (h - pad * 2);
        return [x, y];
      })
      .filter((p) => p[1] != null)
      .map((p) => p.join(","))
      .join(" ");
    card.innerHTML = `<b>${title}</b><svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><polyline fill="none" stroke="${color}" stroke-width="2" points="${points}" /></svg>`;
    box.appendChild(card);
  });
}

function renderPriceChart(items) {
  const box = document.getElementById("priceTrendChart");
  if (!items.length) {
    box.innerHTML = `<div class='muted'>暂无价格数据</div>`;
    return;
  }
  const vals = items.map((x) => x.close).filter((x) => x != null);
  if (!vals.length) {
    box.innerHTML = `<div class='muted'>暂无有效收盘价</div>`;
    return;
  }
  const min = Math.min(...vals),
    max = Math.max(...vals);
  const w = 820,
    h = 220,
    pad = 24;
  const points = items
    .map((v, i) => {
      const x = pad + (i * (w - pad * 2)) / Math.max(items.length - 1, 1);
      const y =
        v.close == null
          ? null
          : h - pad - ((v.close - min) / Math.max(max - min, 1e-9)) * (h - pad * 2);
      return [x, y];
    })
    .filter((p) => p[1] != null)
    .map((p) => p.join(","))
    .join(" ");

  box.innerHTML = `<svg width="100%" height="240" viewBox="0 0 ${w} ${h}"><polyline fill="none" stroke="#2f80ed" stroke-width="2" points="${points}" /></svg>`;
}

function setPricePeriodButtons(period) {
  ["1y", "3y", "5y"].forEach((p) => {
    const btn = document.getElementById(`priceBtn${p}`);
    if (!btn) return;
    btn.className = p === period ? "active-btn" : "";
  });
}

function renderCompanyOverview(data) {
  const info = data.info || {};
  const m = data.metrics || {};
  const labels = data.labels || {};
  const meta = data.meta || {};

  document.getElementById("companySummary").innerHTML = `
    <div><b>${info.name || "--"}</b> ${info.ts_code || data.code || ""}</div>
    <div>行业：${info.industry || "--"} ｜ 市场：${info.market || "--"} ｜ 上市时间：${info.list_date || "--"}</div>
  `;

  document.getElementById("companyDataQuality").innerHTML = formatSourceInfo(meta);
  document.getElementById("labelPills").innerHTML = `
    <span class="pill">${labels.valuation || "估值中性"}</span>
    <span class="pill">${labels.quality || "质量中性"}</span>
    <span class="pill">${labels.growth || "增长中性"}</span>
  `;

  document.getElementById("keyMetricCards").innerHTML = [
    metricCard("最新价", fmtNum(m.price), `报价日期 ${fmtDate(meta?.dates?.price_date || m.trade_date)}`),
    metricCard("PE", fmtNum(m.pe), "估值"),
    metricCard("PB", fmtNum(m.pb), "估值"),
    metricCard("ROE", fmtPct(m.roe), "质量"),
    metricCard("毛利率", fmtPct(m.gross_margin), "质量"),
    metricCard("资产负债率", fmtPct(m.debt_ratio), "质量"),
    metricCard("营收增速", fmtPct(m.revenue_yoy), "成长"),
    metricCard("净利增速", fmtPct(m.profit_yoy), `财报日期 ${fmtDate(meta?.dates?.report_date || m.report_date)}`),
  ].join("");

  const missingText = formatMissingHint(meta);
  const missingEl = document.getElementById("missingAlert");
  missingEl.className = (meta?.missing_fields || []).length ? "warn-box" : "ok-box";
  missingEl.textContent = missingText;

  document.getElementById("companyMetrics").textContent = JSON.stringify(data, null, 2);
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
  if (!code) return;
  currentCompanyCode = code;
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}`);
  const data = await res.json();
  renderCompanyOverview(data);
  await Promise.all([loadPriceHistory(currentPricePeriod), loadIndustryOverview(), loadStructureAnalysis()]);
}

async function compareCompanies(codesText = null) {
  const codes = (codesText ?? document.getElementById("compareCodes").value).trim();
  const arr = codes
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);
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
  if (!code) return;
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}/peers?limit=12`);
  const data = await res.json();
  document.getElementById("peerMeta").textContent = data.industry
    ? `同类公司（行业：${data.industry}）`
    : "未识别到行业";
  currentCompareItems = data.items || [];
  renderCompareTable();
}

async function loadTrend() {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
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

async function loadPriceHistory(period = "1y") {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
  currentPricePeriod = period;
  setPricePeriodButtons(period);
  document.getElementById("pricePerformanceMeta").textContent = "价格数据加载中...";

  const res = await fetch(
    `${API}/api/company/${encodeURIComponent(code)}/price-history?period=${encodeURIComponent(period)}&adjust=qfq`
  );
  const data = await res.json();
  renderPriceChart(data.items || []);

  const source = data.source || "--";
  const dateText = `${fmtDate(data.start_date)} ~ ${fmtDate(data.end_date)}`;
  const perf = data.return_pct == null ? "--" : fmtPct(data.return_pct);
  const cls = data.return_pct == null ? "muted" : data.return_pct >= 0 ? "ok-text" : "warn-text";

  document.getElementById("pricePerformanceMeta").innerHTML = `
    周期：${data.period || period}（前复权） ｜ 数据源：${source} ｜ 区间：${dateText} ｜ 样本：${data.count || 0} 条 ｜ 区间涨跌：<span class="${cls}">${perf}</span>
    <br><span class="${(data.count || 0) ? "muted" : "warn-text"}">${data.missing_hint || ""}</span>
  `;
}

async function loadIndustryOverview() {
  const code = document.getElementById("companyCode").value.trim();
  if (!code) return;
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}/industry-overview?limit=20`);
  const data = await res.json();
  const s = data.stats || {},
    r = data.ranks || {};
  document.getElementById("industryOverview").innerHTML = `
    行业：${data.industry || "--"} ｜ 样本数：${data.count || 0}<br>
    行业中位数：PE ${fmtNum(s.median_pe)} / PB ${fmtNum(s.median_pb)} / ROE ${fmtPct(s.median_roe)} / 毛利率 ${fmtPct(s.median_gross_margin)} / 资产负债率 ${fmtPct(s.median_debt_ratio)}<br>
    行业排名：低PE第 ${r.pe_low_rank || "-"} / 低PB第 ${r.pb_low_rank || "-"} / 高ROE第 ${r.roe_high_rank || "-"} / 高毛利第 ${r.gross_margin_high_rank || "-"} / 低负债第 ${r.debt_ratio_low_rank || "-"}
  `;
}

function exportCompareCsv() {
  const codes = (document.getElementById("compareCodes").value || "").trim();
  if (!codes) return;
  window.open(`${API}/api/compare/export?codes=${encodeURIComponent(codes)}`, "_blank");
}

function putNumIfValid(params, key, value) {
  if (value === "" || value == null) return;
  const n = Number(value);
  if (Number.isNaN(n)) return;
  params.set(key, String(n));
}

function fillIndustrySelect(selectId, items) {
  const el = document.getElementById(selectId);
  if (!el) return;
  const current = el.value;
  el.innerHTML = '<option value="">全部行业</option>';
  items.forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    el.appendChild(opt);
  });
  if (current && items.includes(current)) el.value = current;
}

async function loadIndustryOptions() {
  const res = await fetch(`${API}/api/industries`);
  const data = await res.json();
  const items = data.items || [];
  fillIndustrySelect("screenerIndustry", items);
  fillIndustrySelect("boardIndustry", items);
}

function renderScreenerTable(items) {
  const tbody = document.querySelector("#screenerTable tbody");
  tbody.innerHTML = "";
  items.forEach((it) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${it.code || ""}</td>
      <td>${it.name || ""}</td>
      <td>${it.industry || ""}</td>
      <td>${fmtNum(it.pe)}</td>
      <td>${fmtNum(it.pb)}</td>
      <td>${fmtPct(it.roe)}</td>
      <td>${fmtPct(it.gross_margin)}</td>
      <td>${fmtPct(it.debt_ratio)}</td>
      <td>${fmtPct(it.revenue_yoy)}</td>
      <td>${fmtPct(it.profit_yoy)}</td>
      <td>${fmtDate(it.price_date)}</td>
      <td>${fmtDate(it.report_date)}</td>
      <td>${sourceLineOfItem(it)}</td>
      <td class="${(it.missing_fields || []).length ? "warn-text" : "ok-text"}">${it.missing_hint || "关键字段完整"}</td>
    `;
    tbody.appendChild(tr);
  });
}

async function runScreener() {
  const params = new URLSearchParams();
  const industry = document.getElementById("screenerIndustry").value;
  const sampleLimit = document.getElementById("screenerSampleLimit").value;
  const resultLimit = document.getElementById("screenerResultLimit").value;
  const sortBy = document.getElementById("screenerSortBy").value;
  const sortDir = document.getElementById("screenerSortDir").value;

  if (industry) params.set("industry", industry);
  putNumIfValid(params, "sample_limit", sampleLimit);
  putNumIfValid(params, "result_limit", resultLimit);
  params.set("sort_by", sortBy);
  params.set("sort_dir", sortDir);

  putNumIfValid(params, "pe_min", document.getElementById("scrPeMin").value);
  putNumIfValid(params, "pe_max", document.getElementById("scrPeMax").value);
  putNumIfValid(params, "pb_min", document.getElementById("scrPbMin").value);
  putNumIfValid(params, "pb_max", document.getElementById("scrPbMax").value);
  putNumIfValid(params, "roe_min", document.getElementById("scrRoeMin").value);
  putNumIfValid(params, "roe_max", document.getElementById("scrRoeMax").value);
  putNumIfValid(params, "gross_margin_min", document.getElementById("scrGrossMarginMin").value);
  putNumIfValid(params, "gross_margin_max", document.getElementById("scrGrossMarginMax").value);
  putNumIfValid(params, "debt_ratio_min", document.getElementById("scrDebtRatioMin").value);
  putNumIfValid(params, "debt_ratio_max", document.getElementById("scrDebtRatioMax").value);
  putNumIfValid(params, "revenue_yoy_min", document.getElementById("scrRevenueYoyMin").value);
  putNumIfValid(params, "revenue_yoy_max", document.getElementById("scrRevenueYoyMax").value);
  putNumIfValid(params, "profit_yoy_min", document.getElementById("scrProfitYoyMin").value);
  putNumIfValid(params, "profit_yoy_max", document.getElementById("scrProfitYoyMax").value);

  document.getElementById("screenerMeta").textContent = "筛选中，请稍候...";
  const res = await fetch(`${API}/api/screener?${params.toString()}`);
  const data = await res.json();

  renderScreenerTable(data.items || []);
  document.getElementById("screenerMeta").textContent = `行业：${data.industry || "全部"} ｜扫描：${data.scanned || 0}/${data.candidate_total || 0} ｜命中：${data.matched || 0} ｜排序：${data.sort?.by || "-"} ${data.sort?.dir || "-"}`;
}

function renderIndustryBoard(items) {
  const tbody = document.querySelector("#industryBoardTable tbody");
  tbody.innerHTML = "";
  items.forEach((it) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${it.rank || ""}</td>
      <td>${it.code || ""}</td>
      <td>${it.name || ""}</td>
      <td>${fmtNum(it.price)}</td>
      <td>${fmtNum(it.pe)}</td>
      <td>${fmtNum(it.pb)}</td>
      <td>${fmtPct(it.roe)}</td>
      <td>${fmtPct(it.gross_margin)}</td>
      <td>${fmtPct(it.debt_ratio)}</td>
      <td>${fmtPct(it.revenue_yoy)}</td>
      <td>${fmtPct(it.profit_yoy)}</td>
      <td>${fmtDate(it.price_date)}</td>
      <td>${fmtDate(it.report_date)}</td>
      <td>${sourceLineOfItem(it)}</td>
      <td class="${(it.missing_fields || []).length ? "warn-text" : "ok-text"}">${it.missing_hint || "关键字段完整"}</td>
    `;
    tbody.appendChild(tr);
  });
}

async function loadIndustryBoard() {
  const industry = document.getElementById("boardIndustry").value;
  if (!industry) {
    document.getElementById("industryBoardMeta").textContent = "请选择行业";
    return;
  }
  const params = new URLSearchParams({
    industry,
    sort_by: document.getElementById("boardSortBy").value,
    sort_dir: document.getElementById("boardSortDir").value,
  });
  putNumIfValid(params, "sample_limit", document.getElementById("boardSampleLimit").value);
  putNumIfValid(params, "result_limit", document.getElementById("boardResultLimit").value);

  document.getElementById("industryBoardMeta").textContent = "加载行业看板中...";
  const res = await fetch(`${API}/api/industry/ranking?${params.toString()}`);
  const data = await res.json();
  renderIndustryBoard(data.items || []);
  document.getElementById("industryBoardMeta").textContent = `行业：${data.industry || ""} ｜样本：${data.scanned || 0} ｜排序：${data.sort?.by || "-"} ${data.sort?.dir || "-"}`;
}

async function bootstrap() {
  renderWatchlist();
  await Promise.all([loadIndustryOptions(), loadTemplateOptions()]);
  setPricePeriodButtons(currentPricePeriod);
}

window.sortCompareBy = sortCompareBy;
window.searchStock = searchStock;
window.loadCompany = loadCompany;
window.compareCompanies = compareCompanies;
window.loadPeers = loadPeers;
window.loadTrend = loadTrend;
window.loadPriceHistory = loadPriceHistory;
window.loadIndustryOverview = loadIndustryOverview;
window.loadStructureAnalysis = loadStructureAnalysis;
window.exportStructureCsv = exportStructureCsv;
window.loadTemplateAnalysis = loadTemplateAnalysis;
window.exportTemplateAnalysisCsv = exportTemplateAnalysisCsv;
window.addToWatchlist = addToWatchlist;
window.exportCompareCsv = exportCompareCsv;
window.runScreener = runScreener;
window.loadIndustryBoard = loadIndustryBoard;
bootstrap();
