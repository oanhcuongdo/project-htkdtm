(() => {
  const form = document.querySelector("[data-assistant-form]");
  if (!form) return;

  const input = form.querySelector("[data-assistant-input]");
  const submit = form.querySelector("[data-assistant-submit]");
  const label = form.querySelector("[data-submit-label]");
  const spinner = form.querySelector(".assistant-spinner");
  const loading = form.querySelector("[data-assistant-loading]");

  form.addEventListener("submit", () => {
    if (!input.value.trim()) return;
    submit.disabled = true;
    form.setAttribute("aria-busy", "true");
    label.textContent = "Đang xử lý…";
    spinner.hidden = false;
    loading.hidden = false;
  });

  document.querySelectorAll("[data-assistant-example]").forEach((button) => {
    button.addEventListener("click", () => {
      input.value = button.dataset.assistantExample;
      input.focus();
    });
  });
})();
