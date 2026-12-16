const busy = document.querySelector("#busy");
function working(active) {
  busy.textContent = "Working…";
  busy.hidden = !active;
}
document.addEventListener("submit", event => {
  if (!event.submitter?.name) working(true);
});
window.addEventListener("pageshow", () => working(false));
document.addEventListener("htmx:beforeRequest", () => working(true));
document.addEventListener("htmx:afterRequest", event => {
  working(false);
  if (event.detail.failed) {
    busy.textContent = "Search failed. Refresh and try again.";
    busy.hidden = false;
  }
});
document.querySelectorAll("[data-print]").forEach(button =>
  button.addEventListener("click", () => window.print()));
document.querySelectorAll("nav a").forEach(link => {
  if (link.pathname === location.pathname) link.setAttribute("aria-current","page");
});
const kind = document.querySelector("select#id_kind");
if (kind) {
  function showFields() {
    for (const name of ["vendor", "starts", "contract_type", "interval"]) {
      const field = document.querySelector("#id_" + name);
      if (field) field.parentElement.hidden = (kind.value === "contract") === (name === "interval");
    }
  }
  kind.addEventListener("change",showFields);
  showFields();
}
