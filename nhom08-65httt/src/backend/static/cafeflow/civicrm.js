(() => {
  const picker = document.querySelector("[data-civicrm-picker]");
  if (!picker) return;

  const url = picker.dataset.searchUrl;
  const search = picker.querySelector("#civicrm-organization-search");
  const selectedId = picker.querySelector("input[name='civicrm_organization_id']");
  const results = picker.querySelector("#civicrm-organization-results");
  const status = picker.querySelector("#civicrm-organization-status");
  const clear = picker.querySelector("[data-civicrm-clear]");
  let timer;
  let controller;

  function clearResults() {
    results.replaceChildren();
  }

  async function lookup(query) {
    if (controller) controller.abort();
    controller = new AbortController();
    const params = new URLSearchParams({ q: query });
    status.textContent = "Đang tìm tổ chức…";
    try {
      const response = await fetch(`${url}?${params}`, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
        signal: controller.signal,
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Không thể tìm trong CiviCRM.");
      clearResults();
      if (!body.results.length) {
        status.textContent = "Không tìm thấy tổ chức phù hợp.";
        return;
      }
      for (const organization of body.results) {
        const item = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.setAttribute("role", "option");
        button.textContent = organization.display_name;
        button.addEventListener("click", () => {
          selectedId.value = organization.id;
          search.value = organization.display_name;
          status.textContent = `Đã chọn ${organization.display_name}.`;
          clearResults();
        });
        item.append(button);
        results.append(item);
      }
      status.textContent = body.has_more
        ? "Có nhiều kết quả. Hãy nhập thêm để thu hẹp danh sách."
        : "Chọn một tổ chức trong danh sách.";
    } catch (error) {
      if (error.name === "AbortError") return;
      clearResults();
      status.textContent = error.message || "CiviCRM hiện không khả dụng.";
    }
  }

  search.addEventListener("input", () => {
    window.clearTimeout(timer);
    if (controller) controller.abort();
    selectedId.value = "";
    clearResults();
    const query = search.value.trim();
    if (query.length < 2) {
      status.textContent = "Nhập ít nhất 2 ký tự để tìm tổ chức.";
      return;
    }
    timer = window.setTimeout(() => lookup(query), 250);
  });

  clear.addEventListener("click", () => {
    window.clearTimeout(timer);
    if (controller) controller.abort();
    selectedId.value = "";
    search.value = "";
    clearResults();
    status.textContent = "Kế hoạch sẽ không liên kết với tổ chức CiviCRM.";
  });
})();
