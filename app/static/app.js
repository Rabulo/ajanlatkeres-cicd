const $ = (selector) => document.querySelector(selector);

const STATUS_LABELS = { uj: "Új", folyamatban: "Folyamatban", lezarva: "Lezárva" };
const NEXT_STEP = {
  uj: { status: "folyamatban", label: "Feldolgozás indítása" },
  folyamatban: { status: "lezarva", label: "Lezárás" },
};
const FIELD_ERRORS = {
  name: "A név legalább 2 karakter legyen.",
  email: "Adj meg egy érvényes e-mail-címet.",
  description: "A leírás legalább 10 karakter legyen.",
};

async function api(path, method = "GET", body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body && JSON.stringify(body),
  });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) throw Object.assign(new Error("API hiba"), { detail: data.detail });
  return data;
}

const errorText = (error) =>
  typeof error.detail === "string" ? error.detail : "A szerver nem érhető el, próbáld újra.";

// textContent-et használunk, ezért a beírt szöveg sosem futhat le HTML-ként.
function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function renderItem(request) {
  const item = element("li", "", "");
  const top = element("div", "top", "");
  top.append(
    element("strong", "", request.name),
    element("span", `badge ${request.status}`, STATUS_LABELS[request.status]),
  );
  const date = new Date(request.created_at).toLocaleString("hu-HU");
  item.append(
    top,
    element("div", "meta", `${request.email} · ${date}`),
    element("p", "text", request.description),
  );

  const next = NEXT_STEP[request.status];
  const button = element("button", next ? "" : "danger", next ? next.label : "Törlés");
  button.addEventListener("click", async () => {
    const path = `/api/requests/${request.id}`;
    try {
      await (next ? api(path, "PATCH", { status: next.status }) : api(path, "DELETE"));
      await loadList();
    } catch (error) {
      $("#list-message").textContent = errorText(error);
    }
  });
  item.append(button);
  return item;
}

async function loadList() {
  const status = $("#filter").value;
  try {
    const requests = await api(`/api/requests${status ? `?status=${status}` : ""}`);
    $("#count").textContent = `(${requests.length})`;
    $("#list").replaceChildren(...requests.map(renderItem));
    $("#list-message").textContent = requests.length ? "" : "Nincs megjeleníthető ajánlatkérés.";
  } catch (error) {
    $("#list-message").textContent = errorText(error);
  }
}

function showView() {
  const current = location.hash === "#lista" ? "lista" : "uj";
  $("#view-uj").hidden = current !== "uj";
  $("#view-lista").hidden = current !== "lista";
  document.querySelectorAll("nav a").forEach((link) => {
    if (link.hash === `#${current}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (current === "lista") loadList();
}

$("#form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  document.querySelectorAll(".error").forEach((node) => (node.textContent = ""));
  $("#form-message").textContent = "";
  try {
    await api("/api/requests", "POST", Object.fromEntries(new FormData(form)));
    form.reset();
    $("#form-message").textContent = "Köszönjük, az ajánlatkérés beérkezett.";
  } catch (error) {
    if (!Array.isArray(error.detail)) {
      $("#form-message").textContent = errorText(error);
      return;
    }
    for (const { loc } of error.detail) {
      const field = loc.at(-1);
      $(`.error[data-for="${field}"]`).textContent = FIELD_ERRORS[field];
    }
  }
});

$("#filter").addEventListener("change", loadList);
window.addEventListener("hashchange", showView);
showView();
api("/health")
  .then((health) => ($("#version").textContent = health.version))
  .catch(() => ($("#version").textContent = "ismeretlen"));
