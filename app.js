const refreshInterval = 10_000;
let containers = [];

const elements = {
  connectionDot: document.querySelector("#connection-dot"),
  connectionLabel: document.querySelector("#connection-label"),
  lastUpdated: document.querySelector("#last-updated"),
  totalCount: document.querySelector("#total-count"),
  runningCount: document.querySelector("#running-count"),
  stoppedCount: document.querySelector("#stopped-count"),
  rows: document.querySelector("#container-rows"),
  error: document.querySelector("#error-message"),
  search: document.querySelector("#search"),
  filter: document.querySelector("#state-filter"),
  refresh: document.querySelector("#refresh-button"),
  visibleCount: document.querySelector("#visible-count"),
};

function formatPorts(ports) {
  return ports
    .map((port) => {
      const target = `${port.PrivatePort}/${port.Type}`;
      return port.PublicPort ? `${port.PublicPort} → ${target}` : target;
    })
    .join(", ");
}

function statusClass(state) {
  if (state === "running") return "running";
  if (state === "exited" || state === "dead") return "stopped";
  return "other";
}

function render() {
  const query = elements.search.value.trim().toLocaleLowerCase();
  const selectedState = elements.filter.value;
  const filtered = containers.filter((container) => {
    const matchesText = [container.name, container.image, container.id]
      .some((value) => value.toLocaleLowerCase().includes(query));
    const matchesState =
      selectedState === "all" ||
      (selectedState === "running" && container.state === "running") ||
      (selectedState === "stopped" && container.state !== "running");
    return matchesText && matchesState;
  });

  elements.totalCount.textContent = containers.length;
  elements.runningCount.textContent =
    containers.filter((container) => container.state === "running").length;
  elements.stoppedCount.textContent =
    containers.filter((container) => container.state !== "running").length;
  elements.visibleCount.textContent = `${filtered.length} de ${containers.length}`;
  elements.rows.replaceChildren();

  if (filtered.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "empty-state";
    cell.textContent = containers.length ? "No hay resultados para este filtro." : "No hay contenedores.";
    row.append(cell);
    elements.rows.append(row);
    return;
  }

  for (const container of filtered) {
    const row = document.createElement("tr");
    const nameCell = document.createElement("td");
    const name = document.createElement("strong");
    const detail = document.createElement("span");
    name.className = "container-name";
    name.textContent = container.name;
    detail.className = "container-detail";
    detail.textContent = `Creado ${new Date(container.created * 1000).toLocaleDateString()}`;
    nameCell.append(name, detail);

    const imageCell = document.createElement("td");
    imageCell.className = "image-cell";
    imageCell.textContent = container.image || "—";

    const stateCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `state-badge ${statusClass(container.state)}`;
    const dot = document.createElement("span");
    dot.className = "state-dot";
    dot.setAttribute("aria-hidden", "true");
    const label = document.createElement("span");
    label.textContent = container.status || container.state;
    badge.append(dot, label);
    stateCell.append(badge);

    const portsCell = document.createElement("td");
    portsCell.className = "ports-cell";
    portsCell.textContent = formatPorts(container.ports) || "—";

    const idCell = document.createElement("td");
    const code = document.createElement("code");
    code.textContent = container.id || "—";
    idCell.append(code);

    row.append(nameCell, imageCell, stateCell, portsCell, idCell);
    elements.rows.append(row);
  }
}

async function loadContainers() {
  elements.refresh.disabled = true;
  try {
    const response = await fetch("/api/containers", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || `HTTP ${response.status}`);
    containers = payload.containers;
    elements.error.hidden = true;
    elements.error.textContent = "";
    elements.connectionDot.classList.add("connected");
    elements.connectionLabel.textContent = "Conectado";
    elements.lastUpdated.textContent = new Date().toLocaleTimeString();
    render();
  } catch (error) {
    elements.connectionDot.classList.remove("connected");
    elements.connectionLabel.textContent = "Sin conexión";
    elements.error.textContent = `No se pudieron cargar los contenedores: ${error.message}`;
    elements.error.hidden = false;
  } finally {
    elements.refresh.disabled = false;
  }
}

elements.search.addEventListener("input", render);
elements.filter.addEventListener("change", render);
elements.refresh.addEventListener("click", loadContainers);
loadContainers();
window.setInterval(loadContainers, refreshInterval);
