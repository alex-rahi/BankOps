const token = window.SECUREBANK_OPS_TOKEN || "";

function text(value) {
  return String(value ?? "");
}

function table(columns, rows) {
  if (!rows.length) {
    return "<p class='hint'>Nothing to show.</p>";
  }
  const head = columns.map((column) => `<th>${column.label}</th>`).join("");
  const body = rows
    .map((row) => {
      const cells = columns
        .map((column) => `<td>${column.cell(row)}</td>`)
        .join("");
      return `<tr>${cells}</tr>`;
    })
    .join("");
  return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function status(value) {
  const safe = text(value).replace(/[^a-z_]/gi, "");
  return `<span class="status ${safe}">${text(value).replaceAll("_", " ")}</span>`;
}

function render(data) {
  document.getElementById("mode").textContent = data.mode === "gitlab" ? "GitLab connected" : "Simulation mode";
  document.getElementById("mode-copy").textContent = data.mode_label;
  document.getElementById("services").innerHTML = data.services
    .map((service) => `<article class="card"><span>Service</span><strong>${service.name}</strong>${status(service.status)}</article>`)
    .join("");
  const dora = data.dora;
  const note = dora.includes_simulation
    ? "This window includes simulated production history. Local rollbacks are excluded because they are not production deployments."
    : "Production window.";
  document.getElementById("dora-note").textContent = note;
  const cards = [
    ["Deployment frequency", dora.deployment_frequency_per_week, "/ week"],
    ["Lead time", dora.lead_time_hours_median ?? "—", "hours median"],
    ["Change failure rate", `${Math.round(dora.change_failure_rate * 1000) / 10}%`, "of prod deploys"],
    ["Recovery time", dora.recovery_time_minutes_median ?? "—", "minutes median"],
  ];
  document.getElementById("dora-metrics").innerHTML = cards
    .map(([label, value, unit]) => `<article class="card metric"><span>${label}</span><strong>${value}</strong><span>${unit}</span></article>`)
    .join("");
  document.getElementById("pipelines-table").innerHTML = table(
    [
      { label: "Pipeline", cell: (row) => `${row.id}<div class="origin">${row.origin}</div>` },
      { label: "Ref", cell: (row) => row.ref },
      { label: "Stage", cell: (row) => row.stage },
      { label: "Status", cell: (row) => status(row.status) },
    ],
    data.pipelines,
  );
  document.getElementById("releases").innerHTML = table(
    [
      { label: "Version", cell: (row) => `${row.service} ${row.version}<div class="origin">${row.origin}</div>` },
      { label: "Env", cell: (row) => row.environment },
      { label: "Status", cell: (row) => status(row.status) },
    ],
    data.releases.slice(0, 8),
  );
  document.getElementById("mobile-versions").innerHTML = data.mobile_versions
    .map((item) => `<article class="card"><span>${item.platform}</span><strong>${item.version}</strong><span>${item.track}</span><div>${status(item.status)}</div></article>`)
    .join("");
  document.getElementById("findings").innerHTML = table(
    [
      { label: "Item", cell: (row) => `${row.component}<div class="origin">${row.origin}</div>` },
      { label: "Severity", cell: (row) => row.severity },
      { label: "Status", cell: (row) => status(row.status) },
    ],
    data.security_findings,
  );
  const scan = data.local_security_scan;
  document.getElementById("scan").innerHTML = scan
    ? `<article class="card"><span>Generated ${scan.generated_at || ""}</span><strong>${scan.status || "recorded"}</strong><p>${scan.summary || ""}</p></article>`
    : "<p class='hint'>No local report yet. Run make security-scan.</p>";
  document.getElementById("approvals-list").innerHTML = data.approvals
    .map((item) => {
      const controls = item.status === "pending"
        ? `<button type="button" data-approval="${item.id}" data-decision="approved">Record local approval</button>`
        : status(item.status);
      return `<article class="card"><span>${item.environment}</span><strong>${item.title}</strong><div class="origin">${item.origin}</div>${controls}</article>`;
    })
    .join("");
  document.getElementById("incidents-list").innerHTML = table(
    [
      { label: "Incident", cell: (row) => `${row.summary}<div class="origin">${row.origin}</div>` },
      { label: "Status", cell: (row) => status(row.status) },
    ],
    data.incidents.slice(0, 6),
  );
  document.getElementById("infrastructure").innerHTML = table(
    [
      { label: "Component", cell: (row) => `${row.name}<div>${row.detail}</div>` },
      { label: "Env", cell: (row) => row.environment },
      { label: "Status", cell: (row) => status(row.status) },
    ],
    data.infrastructure,
  );
  document.getElementById("audit-list").innerHTML = table(
    [
      { label: "When", cell: (row) => row.occurred_at },
      { label: "Action", cell: (row) => row.action },
      { label: "Result", cell: (row) => status(row.result) },
    ],
    data.audit_events,
  );
  document.querySelectorAll("[data-approval]").forEach((button) => {
    button.addEventListener("click", () => decide(button.dataset.approval, button.dataset.decision));
  });
}

async function load() {
  const error = document.getElementById("error");
  error.hidden = true;
  try {
    const response = await fetch("/api/snapshot");
    if (!response.ok) throw new Error("Snapshot failed");
    render(await response.json());
  } catch (err) {
    error.hidden = false;
    error.textContent = err.message || "The operations API did not respond. Start it with make dev.";
  }
}

async function post(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Ops-Token": token },
    body: JSON.stringify(body || {}),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error?.message || "Request failed");
  }
  await load();
}

function decide(id, decision) {
  post(`/api/simulation/approvals/${id}`, { decision }).catch(showError);
}

function showError(error) {
  const node = document.getElementById("error");
  node.hidden = false;
  node.textContent = error.message;
}

document.getElementById("refresh").addEventListener("click", load);
document.getElementById("incident").addEventListener("click", () => {
  post("/api/simulation/incident", { summary: "Local exercise: transfer processing paused" }).catch(showError);
});
document.getElementById("rollback").addEventListener("click", () => {
  post("/api/simulation/rollback", {}).catch(showError);
});
load();
