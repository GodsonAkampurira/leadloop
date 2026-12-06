const API = "/api";
let leads = [];
let activeStage = "All";
let activeFollowUp = "All";
let editingLeadId = null;

const money = amount => new Intl.NumberFormat("en-UG", {
  style: "currency", currency: "UGX", maximumFractionDigits: 0
}).format(Number(amount || 0));

const todayISO = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};

async function request(path, options = {}) {
  const response = await fetch(API + path, {
    headers: {"Content-Type": "application/json"},
    ...options
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const detail = Array.isArray(error.detail) ? error.detail.map(item => item.msg).join("; ") : error.detail;
    throw new Error(detail || "Something went wrong. Please try again.");
  }
  return response.status === 204 ? null : response.json();
}

function notify(message) {
  const toast = document.querySelector("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  window.setTimeout(() => toast.classList.remove("show"), 2800);
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[char]);
}

async function loadDashboard() {
  const data = await request("/dashboard");
  document.querySelector("#totalLeads").textContent = data.total_leads;
  document.querySelector("#activeLeads").textContent = data.active_leads;
  document.querySelector("#pipelineValue").textContent = money(data.pipeline_value);
  document.querySelector("#followUpsDue").textContent = data.overdue_follow_ups + data.follow_ups_today;
  document.querySelector("#conversionRate").textContent = data.conversion_rate + "%";
}

async function loadLeads() {
  leads = await request("/leads");
  renderLeads();
  await loadDashboard();
}

function followUpStatus(lead) {
  if (["Won", "Lost"].includes(lead.stage)) return "closed";
  if (!lead.next_follow_up) return "none";
  if (lead.next_follow_up < todayISO()) return "overdue";
  if (lead.next_follow_up === todayISO()) return "today";
  return "upcoming";
}

function renderLeads() {
  const query = document.querySelector("#searchInput").value.trim().toLowerCase();
  const filtered = leads.filter(lead => {
    const matchesStage = activeStage === "All" || lead.stage === activeStage;
    const status = followUpStatus(lead);
    const matchesFollowUp = activeFollowUp === "All" || status === activeFollowUp;
    const searchable = [lead.name, lead.phone, lead.business, lead.notes].join(" ").toLowerCase();
    return matchesStage && matchesFollowUp && searchable.includes(query);
  });
  const tbody = document.querySelector("#leadTable");
  if (!filtered.length) {
    tbody.innerHTML = '<tr><td colspan="5" class="empty">No matching leads. Try another filter or add a lead.</td></tr>';
    return;
  }
  tbody.innerHTML = filtered.map(lead => {
    const status = followUpStatus(lead);
    const stageClass = lead.stage.toLowerCase().replaceAll(" ", "-");
    const followLabel = status === "overdue" ? "Overdue" :
      status === "today" ? "Due today" :
      status === "closed" ? "—" :
      lead.next_follow_up || "Not scheduled";
    const followClass = status === "overdue" ? "follow-up overdue" :
      status === "today" ? "follow-up today" : "follow-up";
    return '<tr>' +
      '<td><span class="contact-name">' + escapeHTML(lead.name) + '</span><span class="subline">' + escapeHTML(lead.business || lead.phone) + '</span></td>' +
      '<td>' + money(lead.value) + '</td>' +
      '<td><span class="stage stage-' + stageClass + '">' + escapeHTML(lead.stage) + '</span></td>' +
      '<td><span class="' + followClass + '">' + escapeHTML(followLabel) + '</span></td>' +
      '<td><div class="actions">' +
      '<button class="action-btn" data-action="whatsapp" data-id="' + lead.id + '">WhatsApp</button>' +
      '<button class="action-btn" data-action="edit" data-id="' + lead.id + '">Edit</button>' +
      '<button class="action-btn danger-btn" data-action="delete" data-id="' + lead.id + '">Delete</button>' +
      '</div></td></tr>';
  }).join("");
}

const dialog = document.querySelector("#leadDialog");
const leadForm = document.querySelector("#leadForm");

function openCreateDialog() {
  editingLeadId = null;
  leadForm.reset();
  document.querySelector("#dialogEyebrow").textContent = "NEW OPPORTUNITY";
  document.querySelector("#dialogTitle").textContent = "Add a lead";
  document.querySelector("#saveLeadBtn").textContent = "Save lead";
  dialog.showModal();
}

function openEditDialog(lead) {
  editingLeadId = lead.id;
  for (const [key, value] of Object.entries(lead)) {
    const field = leadForm.elements.namedItem(key);
    if (field) field.value = value ?? "";
  }
  document.querySelector("#dialogEyebrow").textContent = "UPDATE OPPORTUNITY";
  document.querySelector("#dialogTitle").textContent = "Edit lead";
  document.querySelector("#saveLeadBtn").textContent = "Save changes";
  dialog.showModal();
}

document.querySelector("#addLeadBtn").addEventListener("click", openCreateDialog);
document.querySelector("#closeDialog").addEventListener("click", () => dialog.close());
document.querySelector("#cancelDialog").addEventListener("click", () => dialog.close());
document.querySelector("#searchInput").addEventListener("input", renderLeads);
document.querySelector("#followUpFilter").addEventListener("change", event => {
  activeFollowUp = event.target.value;
  renderLeads();
});

document.querySelectorAll(".filter").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".filter").forEach(item => item.classList.remove("active"));
    button.classList.add("active");
    activeStage = button.dataset.filter;
    renderLeads();
  });
});

leadForm.addEventListener("submit", async event => {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(leadForm).entries());
  payload.value = Number(payload.value || 0);
  try {
    if (editingLeadId) {
      await request("/leads/" + editingLeadId, {method: "PATCH", body: JSON.stringify(payload)});
      notify("Lead updated successfully");
    } else {
      await request("/leads", {method: "POST", body: JSON.stringify(payload)});
      notify("Lead saved successfully");
    }
    dialog.close();
    await loadLeads();
  } catch (error) {
    notify(error.message);
  }
});

document.querySelector("#leadTable").addEventListener("click", async event => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const id = Number(button.dataset.id);
  const lead = leads.find(item => item.id === id);
  if (!lead) return;
  try {
    if (button.dataset.action === "whatsapp") {
      const phone = lead.phone.replace(/\D/g, "");
      if (phone.length < 10) return notify("Add a valid international phone number first.");
      const message = encodeURIComponent("Hello " + lead.name + ", I'm following up on your " +
        (lead.business || "inquiry") + ". How can I help you move forward?");
      window.open("https://wa.me/" + phone + "?text=" + message, "_blank", "noopener,noreferrer");
    } else if (button.dataset.action === "edit") {
      openEditDialog(lead);
    } else if (button.dataset.action === "delete") {
      if (!window.confirm("Delete " + lead.name + "? This cannot be undone.")) return;
      await request("/leads/" + id, {method: "DELETE"});
      await loadLeads();
      notify("Lead deleted");
    }
  } catch (error) {
    notify(error.message);
  }
});

loadLeads().catch(error => notify("Could not load LeadLoop: " + error.message));