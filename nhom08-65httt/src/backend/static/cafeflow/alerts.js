(() => {
  const root = document.querySelector("[data-alert-list]");
  if (!root) return;

  const endpoint = "/api/v1/alerts/";
  const pageSize = 25;
  const form = root.querySelector("[data-alert-filter-form]");
  const results = root.querySelector("[data-alert-results]");
  const loading = root.querySelector("[data-alert-loading]");
  const empty = root.querySelector("[data-alert-empty]");
  const errorPanel = root.querySelector("[data-alert-error]");
  const errorMessage = root.querySelector("[data-alert-error-message]");
  const content = root.querySelector("[data-alert-results-content]");
  const rows = root.querySelector("[data-alert-rows]");
  const countText = root.querySelector("[data-alert-count]");
  const pagination = root.querySelector("[data-alert-pagination]");
  const previousButton = root.querySelector("[data-alert-previous]");
  const nextButton = root.querySelector("[data-alert-next]");
  const pageText = root.querySelector("[data-alert-page]");
  const retryButton = root.querySelector("[data-alert-retry]");
  const listPath = "/alerts/";

  const state = {
    page: 1,
    count: 0,
    next: false,
    previous: false,
    requestNumber: 0,
    controller: null,
  };

  function setVisible(element, visible) {
    element.hidden = !visible;
  }

  function setBusy(isBusy) {
    results.setAttribute("aria-busy", String(isBusy));
    loading.hidden = !isBusy;
    previousButton.disabled = isBusy || !state.previous;
    nextButton.disabled = isBusy || !state.next;
  }

  function setError(message) {
    errorMessage.textContent = message;
    setVisible(errorPanel, true);
    setVisible(content, false);
    setVisible(empty, false);
    setVisible(pagination, false);
    countText.hidden = true;
  }

  function makeCell(value, className = "") {
    const cell = document.createElement("td");
    if (className) cell.className = className;
    cell.textContent = value;
    return cell;
  }

  const ALERT_TYPE_LABELS = {
    market_price_threshold: "Ngưỡng giá thị trường",
    market_price_threshold_crossing: "Vượt ngưỡng giá",
    market_price_change: "Biến động giá",
    procurement_budget_exceeded: "Vượt ngân sách thu mua",
    price_threshold: "Ngưỡng giá thị trường",
    price_change: "Biến động giá",
    procurement_budget_overrun: "Vượt ngân sách thu mua",
    data_quality_stale: "Dữ liệu quá hạn",
    data_quality_missing: "Thiếu dữ liệu",
  };
  const PRIORITY_LABELS = {
    low: "Thấp",
    medium: "Trung bình",
    high: "Cao",
  };
  const STATUS_LABELS = {
    open: "Chờ xử lý",
    in_progress: "Đang xử lý",
    resolved: "Đã xử lý",
    dismissed: "Đã bỏ qua",
  };
  const REASON_LABELS = {
    budget_exceeded: "Chi phí vượt ngân sách",
    under_budget: "Trong ngân sách",
    condition_met: "Đạt điều kiện cảnh báo",
    condition_not_met: "Chưa đạt điều kiện",
    threshold_crossed: "Vượt ngưỡng cảnh báo",
    already_met: "Đã vượt ngưỡng trước đó",
    condition_exited: "Thoát khỏi ngưỡng",
    stale_data: "Dữ liệu quá hạn",
    data_stale: "Dữ liệu quá hạn",
    missing_data: "Thiếu dữ liệu",
    no_observation: "Thiếu dữ liệu",
    no_valid_observation: "Thiếu dữ liệu",
  };

  function labelFrom(map, value, fallback = "Không xác định") {
    if (typeof value !== "string" || !value) return fallback;
    return map[value] || value;
  }

  function makeBadge(value, labels = STATUS_LABELS) {
    const badge = document.createElement("span");
    badge.className = "status";
    if (typeof value === "string" && value) {
      badge.dataset.status = value;
    }
    badge.textContent = labelFrom(labels, value);
    return badge;
  }

  function makeDateCell(value) {
    if (typeof value !== "string" || !value) return makeCell("Không xác định");
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return makeCell("Không xác định");

    const cell = document.createElement("td");
    const time = document.createElement("time");
    time.dateTime = value;
    time.textContent = new Intl.DateTimeFormat("vi-VN", {
      dateStyle: "short",
      timeStyle: "short",
      timeZone: "Asia/Ho_Chi_Minh",
    }).format(date);
    cell.append(time);
    return cell;
  }

  function assigneeLabel(assignee) {
    if (assignee === null) return "Chưa được giao";
    if (assignee && typeof assignee === "object" && typeof assignee.username === "string") {
      return assignee.username;
    }
    return "Không xác định";
  }

  function renderRows(items) {
    const fragment = document.createDocumentFragment();
    for (const item of items) {
      if (!item || typeof item !== "object") {
        throw new Error("API trả về một mục cảnh báo không hợp lệ.");
      }
      const row = document.createElement("tr");
      const idCell = document.createElement("td");
      if (Number.isInteger(item.id) && item.id > 0) {
        const link = document.createElement("a");
        link.textContent = String(item.id);
        const returnUrl = new URL(listPath, window.location.origin);
        for (const [name, value] of Object.entries(readFilters())) returnUrl.searchParams.set(name, value);
        returnUrl.searchParams.set("page", String(state.page));
        const detailUrl = new URL(`${listPath}${item.id}/`, window.location.origin);
        detailUrl.searchParams.set("return_to", `${returnUrl.pathname}${returnUrl.search}`);
        link.href = detailUrl.toString();
        idCell.append(link);
      } else {
        idCell.textContent = "Không xác định";
      }
      row.append(
        idCell,
        makeCell(labelFrom(ALERT_TYPE_LABELS, item.alert_type)),
        makeCell(labelFrom(PRIORITY_LABELS, item.priority)),
        makeCell(labelFrom(REASON_LABELS, item.reason)),
      );

      const statusCell = document.createElement("td");
      if (typeof item.status === "string") statusCell.append(makeBadge(item.status, STATUS_LABELS));
      else statusCell.textContent = "Không xác định";
      row.append(statusCell, makeCell(assigneeLabel(item.assignee)));
      row.append(makeDateCell(item.created_at), makeDateCell(item.updated_at));
      fragment.append(row);
    }
    rows.replaceChildren(fragment);
  }

  function readFilters() {
    const data = new FormData(form);
    const filters = {};
    for (const name of ["status", "priority", "alert_type", "assignee"]) {
      const value = String(data.get(name) || "").trim();
      if (value) filters[name] = value;
    }
    return filters;
  }

  function validateEnvelope(payload) {
    if (!payload || typeof payload !== "object" || !Number.isInteger(payload.count)
      || payload.count < 0 || !Array.isArray(payload.results)
      || !(payload.next === null || typeof payload.next === "string")
      || !(payload.previous === null || typeof payload.previous === "string")) {
      throw new Error("Phản hồi danh sách không đúng định dạng theo hợp đồng API.");
    }
    if ((payload.count === 0) !== (payload.results.length === 0)) {
      throw new Error("Số lượng và danh sách trong phản hồi API không nhất quán.");
    }
  }

  async function responseError(response) {
    let payload = null;
    try {
      payload = await response.json();
    } catch (_error) {
      // A non-JSON response can occur when a session has expired and HTML is returned.
    }

    if (payload && typeof payload === "object") {
      const parts = [payload.code, payload.detail].filter((part) => typeof part === "string" && part);
      if (parts.length) return `${parts.join(" — ")} (HTTP ${response.status})`;
    }
    return `Yêu cầu danh sách thất bại (HTTP ${response.status}).`;
  }

  async function loadAlerts() {
    const requestNumber = ++state.requestNumber;
    if (state.controller) state.controller.abort();
    state.controller = new AbortController();

    setVisible(errorPanel, false);
    setVisible(empty, false);
    setVisible(content, false);
    setVisible(pagination, false);
    setBusy(true);

    const url = new URL(endpoint, window.location.origin);
    const filters = readFilters();
    for (const [name, value] of Object.entries(filters)) url.searchParams.set(name, value);
    url.searchParams.set("page", String(state.page));

    try {
      const response = await fetch(url, {
        method: "GET",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
        signal: state.controller.signal,
      });
      if (!response.ok) throw new Error(await responseError(response));

      const payload = await response.json();
      validateEnvelope(payload);
      if (requestNumber !== state.requestNumber) return;

      state.count = payload.count;
      state.next = Boolean(payload.next);
      state.previous = Boolean(payload.previous);
      if (payload.count === 0) {
        rows.replaceChildren();
        countText.hidden = true;
        setVisible(empty, true);
        return;
      }

      renderRows(payload.results);
      const pageCount = Math.ceil(payload.count / pageSize);
      countText.textContent = `${payload.count} cảnh báo · Trang ${state.page} / ${pageCount}`;
      countText.hidden = false;
      pageText.textContent = `Trang ${state.page} / ${pageCount}`;
      setVisible(content, true);
      setVisible(pagination, true);
      previousButton.disabled = !state.previous;
      nextButton.disabled = !state.next;
    } catch (error) {
      if (error.name === "AbortError" || requestNumber !== state.requestNumber) return;
      setError(error.message || "Không thể kết nối tới API cảnh báo.");
    } finally {
      if (requestNumber === state.requestNumber) {
        setBusy(false);
        previousButton.disabled = !state.previous;
        nextButton.disabled = !state.next;
      }
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    state.page = 1;
    loadAlerts();
  });

  form.addEventListener("reset", () => {
    window.setTimeout(() => {
      state.page = 1;
      loadAlerts();
    }, 0);
  });

  previousButton.addEventListener("click", () => {
    if (state.previous && state.page > 1) {
      state.page -= 1;
      loadAlerts();
    }
  });

  nextButton.addEventListener("click", () => {
    if (state.next) {
      state.page += 1;
      loadAlerts();
    }
  });

  async function enhanceAssigneeFilter(initialAssignee) {
    const field = form.elements.namedItem("assignee");
    if (!field || field.tagName !== "INPUT") return;
    try {
      const response = await fetch("/api/v1/alerts/assignees/", {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!response.ok) return;
      const payload = await response.json();
      const items = Array.isArray(payload)
        ? payload
        : (Array.isArray(payload?.results) ? payload.results : (Array.isArray(payload?.items) ? payload.items : []));
      if (!items.length) return;
      const select = document.createElement("select");
      select.id = field.id;
      select.name = field.name;
      const allOption = document.createElement("option");
      allOption.value = "";
      allOption.textContent = "Tất cả người phụ trách";
      select.append(allOption);
      for (const user of items) {
        if (!user || user.id === undefined || !user.username) continue;
        const opt = document.createElement("option");
        opt.value = String(user.id);
        opt.textContent = user.username;
        select.append(opt);
      }
      if (initialAssignee) select.value = initialAssignee;
      const label = form.querySelector(`label[for="${field.id}"]`);
      if (label) label.textContent = "Người phụ trách";
      field.replaceWith(select);
    } catch (_err) {
      // Giữ nguyên ô nhập ID nếu không tải được danh sách theo quyền hiện tại.
    }
  }

  function updateScrollHint() {
    const scrollHint = root.querySelector("[data-alert-scroll-hint]");
    const scrollBox = root.querySelector("[data-alert-scroll]");
    if (!scrollHint || !scrollBox) return;
    scrollHint.hidden = !(scrollBox.scrollWidth > scrollBox.clientWidth + 2);
  }

  window.addEventListener("resize", updateScrollHint);

  retryButton.addEventListener("click", loadAlerts);
  const initialParams = new URLSearchParams(window.location.search);
  for (const name of ["status", "priority", "alert_type", "assignee"]) {
    const value = initialParams.get(name);
    const field = form.elements.namedItem(name);
    if (value && field) field.value = value;
  }
  const initialPage = Number(initialParams.get("page"));
  if (Number.isInteger(initialPage) && initialPage > 0) state.page = initialPage;
  enhanceAssigneeFilter(initialParams.get("assignee") || "");
  Promise.resolve(loadAlerts()).finally(() => window.requestAnimationFrame(updateScrollHint));
})();
