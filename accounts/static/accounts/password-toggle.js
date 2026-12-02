document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-password-toggle]");
  if (!button) return;

  const inputGroup = button.closest(".input-group");
  const input = inputGroup && inputGroup.querySelector("input");
  if (!input) return;
  const openEye = button.querySelector("[data-eye-open]");
  const closedEye = button.querySelector("[data-eye-closed]");
  if (!openEye || !closedEye) return;

  const showPassword = input.type === "password";
  input.type = showPassword ? "text" : "password";
  button.setAttribute("aria-label", showPassword ? "Hide password" : "Show password");
  button.setAttribute("aria-pressed", String(showPassword));
  openEye.classList.toggle("d-none", showPassword);
  closedEye.classList.toggle("d-none", !showPassword);
});
