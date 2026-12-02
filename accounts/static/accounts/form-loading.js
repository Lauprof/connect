document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement) || !form.matches("[data-page-loading-form]")) {
    return;
  }

  const overlay = document.querySelector("[data-page-loading]");
  if (!overlay) return;
  if (form.dataset.submitting === "true") {
    event.preventDefault();
    return;
  }

  const message = overlay.querySelector("[data-page-loading-message]");
  if (message) {
    message.textContent = form.dataset.loadingMessage || "Please wait...";
  }

  form.dataset.submitting = "true";
  form.setAttribute("aria-busy", "true");
  form.querySelectorAll('button[type="submit"], input[type="submit"]').forEach((button) => {
    button.disabled = true;
  });

  overlay.hidden = false;
  overlay.setAttribute("aria-hidden", "false");
});

window.addEventListener("pageshow", () => {
  const overlay = document.querySelector("[data-page-loading]");
  if (!overlay) return;

  overlay.hidden = true;
  overlay.setAttribute("aria-hidden", "true");

  document.querySelectorAll("form[data-page-loading-form]").forEach((form) => {
    delete form.dataset.submitting;
    form.removeAttribute("aria-busy");
    form.querySelectorAll('button[type="submit"], input[type="submit"]').forEach((button) => {
      button.disabled = false;
    });
  });
});
