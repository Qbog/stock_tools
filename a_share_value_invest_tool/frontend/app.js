const API = "http://127.0.0.1:8000";

async function searchStock() {
  const q = document.getElementById("searchInput").value.trim();
  const res = await fetch(`${API}/api/search?q=${encodeURIComponent(q)}`);
  const data = await res.json();
  const ul = document.getElementById("searchResult");
  ul.innerHTML = "";
  (data.items || []).forEach((it) => {
    const li = document.createElement("li");
    li.textContent = `${it.ts_code} | ${it.name} | ${it.industry || ""}`;
    ul.appendChild(li);
  });
}

async function loadCompany() {
  const code = document.getElementById("companyCode").value.trim();
  const res = await fetch(`${API}/api/company/${encodeURIComponent(code)}`);
  const data = await res.json();
  document.getElementById("companyMetrics").textContent = JSON.stringify(data, null, 2);
}

async function compareCompanies() {
  const codes = document.getElementById("compareCodes").value.trim();
  const res = await fetch(`${API}/api/compare?codes=${encodeURIComponent(codes)}`);
  const data = await res.json();
  const tbody = document.querySelector("#compareTable tbody");
  tbody.innerHTML = "";
  (data.items || []).forEach((it) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${it.code || ""}</td>
      <td>${it.name || ""}</td>
      <td>${it.pe ?? ""}</td>
      <td>${it.pb ?? ""}</td>
      <td>${it.ps ?? ""}</td>
      <td>${it.dv_ratio ?? ""}</td>
      <td>${it.total_mv ?? ""}</td>
    `;
    tbody.appendChild(tr);
  });
}
