const procurementForm = document.querySelector("[data-procurement-form]");

if (procurementForm) {
  const mode = procurementForm.elements.namedItem("selection_mode");
  const historicalTime = procurementForm.querySelector("[data-historical-time]");
  const reference = procurementForm.elements.namedItem("reference_at");
  const descriptions = procurementForm.querySelectorAll("[data-mode-description]");

  function updateMode() {
    const isHistorical = mode.value === "historical_reference";
    historicalTime.hidden = !isHistorical;
    reference.disabled = !isHistorical;
    reference.required = isHistorical;
    for (const description of descriptions) {
      description.hidden = description.dataset.modeDescription !== mode.value;
    }
  }

  mode.addEventListener("change", updateMode);
  updateMode();
}
