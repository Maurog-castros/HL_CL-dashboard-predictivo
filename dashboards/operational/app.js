const API_BASE = window.HL_API_BASE || "http://localhost:8000/api/v1";

const fallbackMetrics = {
  total_containers: 2320,
  total_bls: 2158,
  total_clients: 188,
  containers_with_missing_uploads: 2271,
  containers_without_actual_eta: 484,
  containers_without_delivered_document: 565,
  containers_pending_payment: 612,
  containers_in_open_status: 118,
  by_status: [
    { key: "ARCHIVADO", label: "ARCHIVADO", count: 1870 },
    { key: "EN_MAR", label: "EN MAR", count: 92 },
    { key: "ENTREGADO", label: "ENTREGADO", count: 86 },
  ],
  by_carrier: [
    { key: "COSCO", label: "COSCO", count: 546 },
    { key: "MSC", label: "MSC", count: 428 },
    { key: "MAERSK", label: "MAERSK", count: 312 },
  ],
  top_clients: [
    {
      legacy_client_id: 110,
      client_name: "COMERCIAL ALMACEN LUIS LTDA",
      container_count: 50,
      bl_count: 50,
    },
    {
      legacy_client_id: 90,
      client_name: "BAISHENG SPA",
      container_count: 46,
      bl_count: 46,
    },
    {
      legacy_client_id: 4,
      client_name: "IMPORTADORA Y EXPORTADORA CHENG FENG LIMITADA",
      container_count: 45,
      bl_count: 45,
    },
  ],
};

const fallbackShipments = {
  total: 3,
  limit: 50,
  offset: 0,
  items: [
    {
      bl_number: "COSU6452102290",
      container_number: "FCIU9824367",
      client_name: "SOCIEDAD COMERCIAL HUIYUAN SPA",
      carrier_name: "COSCO",
      scheduled_eta: "2026-07-04",
      status_code: "EN_MAR",
      status_name: "EN MAR",
      container_document_count: 2,
      client_document_count: 1,
      missing_upload_document_count: 1,
    },
    {
      bl_number: "MEDUWU277416",
      container_number: "MSMU7062530",
      client_name: "IMPORTADORA Y EXPORTADORA EFRATA LIMITADA",
      carrier_name: "MSC",
      scheduled_eta: "2026-06-02",
      status_code: "EN_MAR",
      status_name: "EN MAR",
      container_document_count: 4,
      client_document_count: 2,
      missing_upload_document_count: 0,
    },
    {
      bl_number: "COSU6450548320",
      container_number: "OOCU6046139",
      client_name: "SHIHAODONG SPA",
      carrier_name: "COSCO",
      scheduled_eta: "2026-06-05",
      status_code: "ARCHIVADO",
      status_name: "ARCHIVADO",
      container_document_count: 1,
      client_document_count: 2,
      missing_upload_document_count: 2,
    },
  ],
};

const fallbackMissingDocuments = {
  total: 2,
  limit: 100,
  offset: 0,
  items: [
    {
      priority: "alta",
      bl_number: "COSU6452102290",
      container_number: "FCIU9824367",
      client_name: "SOCIEDAD COMERCIAL HUIYUAN SPA",
      document_type: "OTRO",
      original_name: "packing-list.pdf",
      storage_name: "missing.pdf",
    },
    {
      priority: "media",
      bl_number: "COSU6450548320",
      container_number: "OOCU6046139",
      client_name: "SHIHAODONG SPA",
      document_type: "CLIENTE_FRENTE",
      original_name: "CLIENTE_FRENTE",
      storage_name: "client-front.png",
    },
  ],
};

const elements = {
  status: document.querySelector("#connection-status"),
  refresh: document.querySelector("#refresh-button"),
  exportButton: document.querySelector("#export-button"),
  missingButton: document.querySelector("#missing-button"),
  search: document.querySelector("#search-input"),
  carrier: document.querySelector("#carrier-select"),
  statusFilter: document.querySelector("#status-select"),
  metrics: {
    containers: document.querySelector("#metric-containers"),
    bls: document.querySelector("#metric-bls"),
    clients: document.querySelector("#metric-clients"),
    payments: document.querySelector("#metric-payments"),
    missing: document.querySelector("#metric-missing"),
    open: document.querySelector("#metric-open"),
  },
  statusBars: document.querySelector("#status-bars"),
  carrierBars: document.querySelector("#carrier-bars"),
  topClients: document.querySelector("#top-clients"),
  tableCount: document.querySelector("#table-count"),
  tableBody: document.querySelector("#shipments-body"),
  missingPanel: document.querySelector("#missing-panel"),
  missingCount: document.querySelector("#missing-count"),
  missingBody: document.querySelector("#missing-body"),
};

function number(value) {
  return new Intl.NumberFormat("es-CL").format(value ?? 0);
}

function queryString() {
  const params = new URLSearchParams();
  const search = elements.search.value.trim();
  const carrier = elements.carrier.value;
  const status = elements.statusFilter.value;

  if (search) params.set("search", search);
  if (carrier) params.set("carrier_name", carrier);
  if (status) params.set("status_code", status);
  params.set("limit", "50");
  return params.toString();
}

async function getJson(path) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 2000);

  try {
    const response = await fetch(`${API_BASE}${path}`, { signal: controller.signal });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    return response.json();
  } finally {
    window.clearTimeout(timeout);
  }
}

async function loadData() {
  const qs = queryString();

  try {
    const [metrics, shipments, missingDocuments] = await Promise.all([
      getJson(`/shipments/metrics?${qs}`),
      getJson(`/shipments?${qs}`),
      getJson(`/shipments/missing-documents?${qs}`),
    ]);
    elements.status.textContent = "API activa";
    elements.status.classList.add("is-live");
    render(metrics, shipments, missingDocuments);
  } catch (error) {
    elements.status.textContent = "Modo local";
    elements.status.classList.remove("is-live");
    render(fallbackMetrics, fallbackShipments, fallbackMissingDocuments);
  }
}

function render(metrics, shipments, missingDocuments) {
  elements.metrics.containers.textContent = number(metrics.total_containers);
  elements.metrics.bls.textContent = number(metrics.total_bls);
  elements.metrics.clients.textContent = number(metrics.total_clients);
  elements.metrics.payments.textContent = number(metrics.containers_pending_payment);
  elements.metrics.missing.textContent = number(metrics.containers_with_missing_uploads);
  elements.metrics.open.textContent = number(metrics.containers_in_open_status);

  renderBars(elements.statusBars, metrics.by_status);
  renderBars(elements.carrierBars, metrics.by_carrier);
  renderClients(metrics.top_clients);
  renderTable(shipments);
  renderMissingDocuments(missingDocuments);
}

function renderBars(container, buckets) {
  const max = Math.max(...buckets.map((bucket) => bucket.count), 1);
  container.innerHTML = buckets
    .slice(0, 6)
    .map((bucket) => {
      const width = Math.max((bucket.count / max) * 100, 3);
      return `
        <div class="bar-row">
          <span>${escapeHtml(bucket.label)}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${width}%"></div></div>
          <strong>${number(bucket.count)}</strong>
        </div>
      `;
    })
    .join("");
}

function renderClients(clients) {
  elements.topClients.innerHTML = clients
    .slice(0, 6)
    .map(
      (client) => `
        <div class="client-row">
          <div>
            <strong title="${escapeHtml(client.client_name)}">${escapeHtml(client.client_name)}</strong>
            <span>${number(client.bl_count)} BL</span>
          </div>
          <strong>${number(client.container_count)}</strong>
        </div>
      `,
    )
    .join("");
}

function renderTable(shipments) {
  elements.tableCount.textContent = `${number(shipments.total)} registros`;
  elements.tableBody.innerHTML = shipments.items
    .map((item) => {
      const docs = (item.container_document_count ?? 0) + (item.client_document_count ?? 0);
      const statusClass = item.missing_upload_document_count > 0 ? "warn" : "";
      return `
        <tr>
          <td><strong>${escapeHtml(item.bl_number)}</strong></td>
          <td>${escapeHtml(item.container_number)}</td>
          <td>${escapeHtml(item.client_name)}</td>
          <td class="cell-muted">${escapeHtml(item.carrier_name || "-")}</td>
          <td>${escapeHtml(item.scheduled_eta || "-")}</td>
          <td><span class="status-chip ${statusClass}">${escapeHtml(item.status_name || "-")}</span></td>
          <td><span class="docs-count">${number(docs)}</span> / ${number(item.missing_upload_document_count)} falt.</td>
        </tr>
      `;
    })
    .join("");
}

function renderMissingDocuments(documents) {
  elements.missingCount.textContent = `${number(documents.total)} pendientes`;
  elements.missingBody.innerHTML = documents.items
    .map(
      (item) => `
        <tr>
          <td><span class="priority ${escapeHtml(item.priority)}">${escapeHtml(item.priority)}</span></td>
          <td><strong>${escapeHtml(item.bl_number)}</strong></td>
          <td>${escapeHtml(item.container_number)}</td>
          <td>${escapeHtml(item.client_name)}</td>
          <td>${escapeHtml(item.document_type || item.original_name || "-")}</td>
          <td class="cell-muted">${escapeHtml(item.storage_name)}</td>
        </tr>
      `,
    )
    .join("");
}

function exportCsv() {
  window.location.assign(`${API_BASE}/shipments/export.csv?${queryString()}`);
}

function toggleMissingPanel() {
  elements.missingPanel.classList.toggle("is-hidden");
  elements.missingButton.classList.toggle(
    "is-active",
    !elements.missingPanel.classList.contains("is-hidden"),
  );
}

function openMissingPanelFromHash() {
  if (window.location.hash !== "#missing") {
    return;
  }

  elements.missingPanel.classList.remove("is-hidden");
  elements.missingButton.classList.add("is-active");
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

let debounceTimer = 0;
function scheduleLoad() {
  window.clearTimeout(debounceTimer);
  debounceTimer = window.setTimeout(loadData, 250);
}

elements.refresh.addEventListener("click", loadData);
elements.exportButton.addEventListener("click", exportCsv);
elements.missingButton.addEventListener("click", toggleMissingPanel);
elements.search.addEventListener("input", scheduleLoad);
elements.carrier.addEventListener("change", loadData);
elements.statusFilter.addEventListener("change", loadData);

loadData();
openMissingPanelFromHash();
