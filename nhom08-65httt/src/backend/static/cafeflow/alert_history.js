(() => {
  const root = document.querySelector("[data-alert-history]");
  if (!root) return;

  const endpoint = root.dataset.historyEndpoint;
  const loading = root.querySelector("[data-history-loading]");
  const empty = root.querySelector("[data-history-empty]");
  const errorPanel = root.querySelector("[data-history-error]");
  const errorMessage = root.querySelector("[data-history-error-message]");
  const retryButton = root.querySelector("[data-history-retry]");
  const content = root.querySelector("[data-history-content]");
  const rows = root.querySelector("[data-history-rows]");
  const countText = root.querySelector("[data-history-count]");
  const pagination = root.querySelector("[data-history-pagination]");
  const previousButton = root.querySelector("[data-history-previous]");
  const nextButton = root.querySelector("[data-history-next]");
  const pageText = root.querySelector("[data-history-page]");

  const state = {
    currentPage: 1,
    nextUrl: null,
    previousUrl: null,
    currentUrl: endpoint,
    requestNumber: 0,
    controller: null,
  };

  const statusLabels = {
    open: "Mở",
    in_progress: "Đang xử lý",
    resolved: "Đã hoàn thành",
    dismissed: "Đã bỏ qua",
  };

  const actionLabels = {
    transition: "Chuyển trạng thái",
    assignment: "Thay đổi người phụ trách",
  };

  function setVisible(element, visible) {
    element.hidden = !visible;
  }

  function setBusy(isBusy) {
    root.setAttribute("aria-busy", String(isBusy));
    loading.hidden = !isBusy;
    previousButton.disabled = isBusy || !state.previousUrl;
    nextButton.disabled = isBusy || !state.nextUrl;
  }

  function showError(message) {
    errorMessage.textContent = message;
    setVisible(errorPanel, true);
    setVisible(empty, false);
    setVisible(content, false);
    setVisible(pagination, false);
    setVisible(countText, false);
  }

  function isInteger(value) {
    return typeof value === "number" && Number.isInteger(value) && value >= 0;
  }

  function validateUser(value, fieldName, nullable) {
    if (nullable && value === null) return;
    if (!value || typeof value !== "object" || !isInteger(value.id)
      || typeof value.username !== "string" || !value.username.trim()) {
      throw new Error(`Trường ${fieldName} trong response không đúng schema API.`);
    }
  }

  function validateRecord(item) {
    if (!item || typeof item !== "object"
      || !isInteger(item.id) || !isInteger(item.alert_id)
      || typeof item.kind !== "string"
      || typeof item.from_status !== "string" || typeof item.to_status !== "string"
      || typeof item.note !== "string" || !isInteger(item.alert_version)
      || typeof item.created_at !== "string" || !item.created_at) {
      throw new Error("Một bản ghi lịch sử không đúng schema API.");
    }
    validateUser(item.actor, "actor", true);
    validateUser(item.from_assignee, "from_assignee", true);
    validateUser(item.to_assignee, "to_assignee", true);
  }

  function validateEnvelope(payload) {
    if (!payload || typeof payload !== "object" || !isInteger(payload.count)
      || !Array.isArray(payload.results)
      || !(payload.next === null || typeof payload.next === "string")
      || !(payload.previous === null || typeof payload.previous === "string")) {
      throw new Error("Response lịch sử không đúng cấu trúc phân trang của API.");
    }
    if ((payload.count === 0) !== (payload.results.length === 0)) {
      throw new Error("Số lượng và danh sách trong response lịch sử không nhất quán.");
    }
    for (const item of payload.results) validateRecord(item);
  }

  function makeCell(value, className = "") {
    const cell = document.createElement("td");
    if (className) cell.className = className;
    cell.textContent = value;
    return cell;
  }

  function userLabel(user, nullLabel) {
    if (user === null) return nullLabel;
    if (user && typeof user.username === "string" && user.username.trim()) return user.username;
    return "Không xác định";
  }

  function statusCell(value) {
    const cell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = "status alert-history-status";
    badge.textContent = statusLabels[value] || value || "Không xác định";
    cell.append(badge);
    return cell;
  }

  function dateCell(value) {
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

  function renderRows(items) {
    const fragment = document.createDocumentFragment();
    for (const item of items) {
      const row = document.createElement("tr");
      const alertCode = document.createElement("code");
      alertCode.className = "alert-history-id";
      alertCode.textContent = `#${item.alert_id}`;

      const alertCell = document.createElement("td");
      alertCell.append(alertCode);
      row.append(
        alertCell,
        makeCell(userLabel(item.actor, "Không xác định")),
        makeCell(actionLabels[item.kind] || item.kind || "Không xác định"),
        statusCell(item.from_status),
        statusCell(item.to_status),
        makeCell(userLabel(item.from_assignee, "Chưa được giao")),
        makeCell(userLabel(item.to_assignee, "Chưa được giao")),
        makeCell(item.note.trim() ? item.note : "Không có ghi chú", "alert-history-note"),
        dateCell(item.created_at),
      );
      fragment.append(row);
    }
    rows.replaceChildren(fragment);
  }

  function sameOriginHistoryUrl(value) {
    if (value === null) return null;
    const url = new URL(value, window.location.origin);
    if (url.origin !== window.location.origin || url.pathname !== new URL(endpoint, window.location.origin).pathname) {
      throw new Error("Liên kết phân trang từ API không thuộc endpoint lịch sử hiện tại.");
    }
    return url.toString();
  }

  function pageNumber(url, fallback) {
    const value = new URL(url, window.location.origin).searchParams.get("page");
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback;
  }

  async function responseError(response) {
    if (response.status === 401 || response.status === 403) {
      return "Bạn chưa đăng nhập hoặc tài khoản hiện tại không có quyền xem lịch sử cảnh báo.";
    }
    if (response.status >= 500) return "Máy chủ đang gặp sự cố. Vui lòng thử lại sau.";
    return `Không thể tải lịch sử cảnh báo (HTTP ${response.status}).`;
  }

  async function loadHistory(url = state.currentUrl, page = state.currentPage) {
    const requestNumber = ++state.requestNumber;
    if (state.controller) state.controller.abort();
    state.controller = new AbortController();
    state.currentUrl = url;
    state.currentPage = page;

    setVisible(errorPanel, false);
    setVisible(empty, false);
    setVisible(content, false);
    setVisible(pagination, false);
    setVisible(countText, false);
    setBusy(true);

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

      state.nextUrl = sameOriginHistoryUrl(payload.next);
      state.previousUrl = sameOriginHistoryUrl(payload.previous);
      state.currentPage = pageNumber(url, page);
      countText.textContent = `${payload.count} thao tác lịch sử`;
      setVisible(countText, true);

      if (payload.results.length === 0) {
        rows.replaceChildren();
        setVisible(empty, true);
        return;
      }

      renderRows(payload.results);
      pageText.textContent = `Trang ${state.currentPage}`;
      setVisible(content, true);
      setVisible(pagination, true);
      previousButton.disabled = !state.previousUrl;
      nextButton.disabled = !state.nextUrl;
    } catch (error) {
      if (error.name === "AbortError" || requestNumber !== state.requestNumber) return;
      showError(error.message || "Không thể kết nối tới API lịch sử cảnh báo.");
    } finally {
      if (requestNumber === state.requestNumber) {
        setBusy(false);
        previousButton.disabled = !state.previousUrl;
        nextButton.disabled = !state.nextUrl;
      }
    }
  }

  previousButton.addEventListener("click", () => {
    if (state.previousUrl) loadHistory(state.previousUrl, pageNumber(state.previousUrl, state.currentPage - 1));
  });

  nextButton.addEventListener("click", () => {
    if (state.nextUrl) loadHistory(state.nextUrl, pageNumber(state.nextUrl, state.currentPage + 1));
  });

  retryButton.addEventListener("click", () => loadHistory(state.currentUrl, state.currentPage));
  loadHistory(endpoint, 1);
})();
