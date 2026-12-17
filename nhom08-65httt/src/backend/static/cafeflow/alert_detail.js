(() => {
  const root = document.querySelector("[data-alert-detail]");
  if (!root) return;

  const detailEndpoint = root.dataset.detailEndpoint;
  const actionsEndpoint = root.dataset.actionsEndpoint;
  const assigneesEndpoint = root.dataset.assigneesEndpoint;
  const assignmentEndpoint = root.dataset.assignmentEndpoint;
  const detailSection = root.querySelector("[data-detail-section]");
  const detailLoading = root.querySelector("[data-detail-loading]");
  const detailError = root.querySelector("[data-detail-error]");
  const detailErrorMessage = root.querySelector("[data-detail-error-message]");
  const detailContent = root.querySelector("[data-detail-content]");
  const detailRetry = root.querySelector("[data-detail-retry]");
  const headingId = root.querySelector("[data-detail-heading-id]");
  const statusBadge = root.querySelector("[data-detail-status]");
  const detailFields = root.querySelector("[data-detail-fields]");
  const assignmentPanel = root.querySelector("[data-assignment-panel]");
  const currentAssignee = root.querySelector("[data-current-assignee]");
  const assignmentUnavailable = root.querySelector("[data-assignment-unavailable]");
  const assignmentForm = root.querySelector("[data-assignment-form]");
  const assignmentAssignee = root.querySelector("[data-assignment-assignee]");
  const assigneeOptionsError = root.querySelector("[data-assignee-options-error]");
  const assigneeOptionsRetry = root.querySelector("[data-assignee-options-retry]");
  const assignmentFeedback = root.querySelector("[data-assignment-feedback]");
  const assignmentSubmit = root.querySelector("[data-assignment-submit]");
  const assignmentUnassign = root.querySelector("[data-assignment-unassign]");
  const transitionPanel = root.querySelector("[data-transition-panel]");
  const transitionUnavailable = root.querySelector("[data-transition-unavailable]");
  const transitionForm = root.querySelector("[data-transition-form]");
  const transitionStatus = root.querySelector("[data-transition-status]");
  const transitionNote = root.querySelector("[data-transition-note]");
  const transitionNoteError = root.querySelector("[data-transition-note-error]");
  const transitionFeedback = root.querySelector("[data-transition-feedback]");
  const transitionSubmit = root.querySelector("[data-transition-submit]");
  const evidenceContent = root.querySelector("[data-evidence-content]");
  const evidenceEmpty = root.querySelector("[data-evidence-empty]");
  const actionsSection = root.querySelector("[data-actions-section]");
  const actionsLoading = root.querySelector("[data-actions-loading]");
  const actionsEmpty = root.querySelector("[data-actions-empty]");
  const actionsError = root.querySelector("[data-actions-error]");
  const actionsErrorMessage = root.querySelector("[data-actions-error-message]");
  const actionsRetry = root.querySelector("[data-actions-retry]");
  const actionsContent = root.querySelector("[data-actions-content]");
  const actionsRows = root.querySelector("[data-actions-rows]");
  const actionsPagination = root.querySelector("[data-actions-pagination]");
  const actionsPrevious = root.querySelector("[data-actions-previous]");
  const actionsNext = root.querySelector("[data-actions-next]");
  const actionsPage = root.querySelector("[data-actions-page]");
  const backLink = root.querySelector("[data-alert-back]");
  const actionsState = { currentUrl: actionsEndpoint, currentPage: 1, nextUrl: null, previousUrl: null };
  const assignmentPendingStorageKey = `cafeflow:alert:${root.dataset.alertId}:assignment-pending`;
  let currentAlert = null;
  let transitionSubmitting = false;
  let transitionPendingPayload = null;
  let transitionConflictDraft = null;
  let assignmentSubmitting = false;
  let assignmentPendingPayload = restoreAssignmentPayload();
  let assignmentConflictDraft = null;
  let assignmentConflictNeedsFreshDetail = false;
  const actionTimeoutMs = 15000;

  function isAssignmentPayload(payload) {
    return payload && typeof payload === "object"
      && (payload.assignee_id === null
        || (Number.isSafeInteger(payload.assignee_id) && payload.assignee_id > 0))
      && Number.isSafeInteger(payload.expected_version) && payload.expected_version > 0
      && typeof payload.request_id === "string"
      && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(payload.request_id)
      && typeof payload.note === "string";
  }

  function restoreAssignmentPayload() {
    try {
      const serialized = window.sessionStorage.getItem(assignmentPendingStorageKey);
      if (!serialized) return null;
      const payload = JSON.parse(serialized);
      if (isAssignmentPayload(payload)) return payload;
      window.sessionStorage.removeItem(assignmentPendingStorageKey);
    } catch (_error) {
      // Storage can be unavailable in restricted browser contexts.
    }
    return null;
  }

  function persistAssignmentPayload() {
    try {
      window.sessionStorage.setItem(assignmentPendingStorageKey, JSON.stringify(assignmentPendingPayload));
      return true;
    } catch (_error) {
      return false;
    }
  }

  function clearAssignmentPendingPayload() {
    assignmentPendingPayload = null;
    try {
      window.sessionStorage.removeItem(assignmentPendingStorageKey);
    } catch (_error) {
      // In-memory state is still cleared if browser storage is unavailable.
    }
  }

  const labels = {
    id: "Mã cảnh báo",
    rule_id: "Mã quy tắc",
    rule_version: "Phiên bản quy tắc",
    alert_type: "Loại cảnh báo",
    priority: "Mức ưu tiên",
    reason: "Lý do",
    status: "Trạng thái",
    version: "Phiên bản xử lý",
    plan_id: "Mã kế hoạch",
    snapshot_id: "Mã snapshot",
    assignee: "Người phụ trách",
    created_at: "Thời gian tạo",
    updated_at: "Cập nhật lần cuối",
    schema_version: "Phiên bản schema",
    is_actionable: "Có thể xử lý",
    evaluated_at: "Thời điểm đánh giá",
    target_type: "Loại đối tượng",
    series_id: "Mã chuỗi giá",
    series_code: "Mã chuỗi",
    commodity: "Hàng hóa",
    market: "Thị trường",
    contract_code: "Mã hợp đồng",
    source_code: "Mã nguồn",
    source_name: "Tên nguồn",
    stream_kind: "Loại dữ liệu",
    currency_code: "Mã tiền tệ",
    rate_type: "Loại tỷ giá",
    observed_value: "Giá trị quan sát",
    threshold_value: "Ngưỡng",
    operator: "Phép so sánh",
    unit: "Đơn vị",
    delta: "Chênh lệch so với ngưỡng",
    details: "Chi tiết chỉ số",
    role: "Vai trò bản ghi",
    observation_id: "Mã quan sát",
    revision: "Revision",
    value: "Giá trị",
    effective_at: "Ngày hiệu lực",
    collected_at: "Thời điểm thu thập",
    source_url: "URL nguồn",
    run_id: "Mã lượt thu thập",
    raw_document_id: "Mã tài liệu raw",
    content_hash: "Hash nội dung",
    run_status: "Trạng thái lượt thu thập",
    started_at: "Thời điểm bắt đầu",
    kind: "Loại thao tác",
    from_status: "Trạng thái trước",
    to_status: "Trạng thái sau",
    actor_id: "Mã người thực hiện",
    from_assignee_id: "Mã người phụ trách trước",
    to_assignee_id: "Mã người phụ trách sau",
    alert_version: "Phiên bản cảnh báo sau thao tác",
    note: "Ghi chú",
    request_id: "Mã yêu cầu",
  };

  const statusLabels = {
    open: "Chờ xử lý",
    in_progress: "Đang xử lý",
    resolved: "Đã xử lý",
    dismissed: "Đã bỏ qua",
  };

  const alertTypeLabels = {
    market_price_threshold: "Ngưỡng giá thị trường",
    market_price_threshold_crossing: "Vượt ngưỡng giá",
    market_price_change: "Biến động giá",
    procurement_budget_exceeded: "Vượt ngân sách thu mua",
    data_quality_stale: "Dữ liệu quá hạn",
    data_quality_missing: "Thiếu dữ liệu",
  };

  const priorityLabels = {
    low: "Thấp",
    medium: "Trung bình",
    high: "Cao",
  };

  const reasonLabels = {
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

  const actionLabels = {
    transition: "Chuyển trạng thái",
    assignment: "Thay đổi người phụ trách",
  };

  function setVisible(element, visible) {
    element.hidden = !visible;
  }

  function displayValue(value, key = "") {
    if (value === null || value === undefined || value === "") return "Không có dữ liệu";
    if (key === "status" || key === "from_status" || key === "to_status") return statusLabels[value] || String(value);
    if (key === "alert_type") return alertTypeLabels[value] || String(value);
    if (key === "priority") return priorityLabels[value] || String(value);
    if (key === "reason" || key === "reason_code") return reasonLabels[value] || String(value);
    if (key === "is_actionable") return value ? "Có" : "Không";
    if (key === "assignee") return value && value.username ? value.username : "Chưa được giao";
    if (typeof value === "object") return JSON.stringify(value);
    return String(value);
  }

  function addField(list, key, value) {
    const term = document.createElement("dt");
    term.textContent = labels[key] || key;
    const description = document.createElement("dd");
    description.textContent = displayValue(value, key);
    list.append(term, description);
  }

  function renderFields(container, object, keys = Object.keys(object)) {
    const list = document.createElement("dl");
    list.className = "alert-evidence-list";
    for (const key of keys) {
      if (Object.prototype.hasOwnProperty.call(object, key)) addField(list, key, object[key]);
    }
    container.append(list);
  }

  function formatDate(value) {
    if (typeof value !== "string" || !value) return "Không có dữ liệu";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat("vi-VN", {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: "Asia/Ho_Chi_Minh",
    }).format(date);
  }

  function dateCell(value) {
    const cell = document.createElement("td");
    const time = document.createElement("time");
    time.dateTime = typeof value === "string" ? value : "";
    time.textContent = formatDate(value);
    cell.append(time);
    return cell;
  }

  async function responseError(response, resource) {
    if (response.status === 401 || response.status === 403) {
      return "Bạn chưa đăng nhập hoặc tài khoản hiện tại không có quyền xem cảnh báo này.";
    }
    if (response.status === 404) return "Không tìm thấy cảnh báo hoặc bạn không có quyền xem cảnh báo này.";
    let detail = "";
    try {
      const payload = await response.json();
      if (payload && typeof payload.detail === "string") detail = ` ${payload.detail}`;
    } catch (_error) {
      // Response may not contain JSON.
    }
    return `Không thể tải ${resource} (HTTP ${response.status}).${detail}`;
  }

  function validateDetail(payload) {
    const requiredStrings = ["rule_id", "rule_version", "alert_type", "priority", "reason", "status"];
    if (!payload || typeof payload !== "object" || !Number.isInteger(payload.id)
      || requiredStrings.some((key) => typeof payload[key] !== "string")
      || !Number.isInteger(payload.version)
      || typeof payload.can_assign !== "boolean"
      || !(payload.assignee === null || (payload.assignee && Number.isInteger(payload.assignee.id)
        && typeof payload.assignee.username === "string"))
      || !Array.isArray(payload.allowed_transitions)
      || payload.allowed_transitions.some((status) => typeof status !== "string")
      || typeof payload.created_at !== "string" || typeof payload.updated_at !== "string"
      || !payload.evidence || typeof payload.evidence !== "object") {
      throw new Error("Chi tiết cảnh báo không đúng schema API.");
    }
    const evidence = payload.evidence;
    if (typeof evidence.schema_version !== "string" || typeof evidence.alert_type !== "string"
      || typeof evidence.status !== "string" || typeof evidence.reason_code !== "string"
      || !evidence.target || typeof evidence.target !== "object"
      || !evidence.metric || typeof evidence.metric !== "object"
      || !Array.isArray(evidence.records)
      || !(evidence.latest_run === null || typeof evidence.latest_run === "object")
      || !Array.isArray(evidence.missing_context)) {
      throw new Error("Evidence không đúng schema API.");
    }
  }

  function renderDetail(alert) {
    currentAlert = alert;
    headingId.textContent = `#${alert.id}`;
    statusBadge.textContent = statusLabels[alert.status] || alert.status;
    detailFields.replaceChildren();
    const fields = {
      id: alert.id,
      rule_id: alert.rule_id,
      rule_version: alert.rule_version,
      alert_type: alert.alert_type,
      priority: alert.priority,
      reason: alert.reason,
      status: alert.status,
      version: alert.version,
      plan_id: alert.plan_id,
      snapshot_id: alert.snapshot_id,
      assignee: alert.assignee,
      created_at: formatDate(alert.created_at),
      updated_at: formatDate(alert.updated_at),
    };
    renderFields(detailFields, fields);
    renderAssignmentPanel(alert);
    renderTransitionPanel(alert.allowed_transitions);
    renderEvidence(alert.evidence);
  }

  function renderAssignmentPanel(alert) {
    if (!assignmentPanel) return;
    currentAssignee.textContent = alert.assignee && alert.assignee.username
      ? `Người phụ trách hiện tại: ${alert.assignee.username}`
      : "Người phụ trách hiện tại: Chưa được giao";
    const hasPendingAssignment = Boolean(assignmentPendingPayload);
    setVisible(assignmentUnavailable, !alert.can_assign);
    setVisible(assignmentForm, alert.can_assign);
    setVisible(assignmentUnassign, (alert.can_assign && alert.assignee !== null)
      || (assignmentPendingPayload && assignmentPendingPayload.assignee_id === null));
    assignmentUnassign.textContent = assignmentPendingPayload?.assignee_id === null
      ? "Gửi lại yêu cầu bỏ giao" : "Bỏ giao";
    assignmentUnassign.disabled = assignmentSubmitting;
    setVisible(assignmentPanel, true);
    if (alert.can_assign) {
      setVisible(assigneeOptionsError, false);
      setVisible(assignmentFeedback, false);
      loadAssignees();
    }
  }

  function setAssignmentFeedback(message, isError = false) {
    assignmentFeedback.textContent = message;
    assignmentFeedback.classList.toggle("alert-validation-example", isError);
    setVisible(assignmentFeedback, true);
  }

  function sameOriginAssigneesUrl(value) {
    const url = new URL(value, window.location.origin);
    const endpointUrl = new URL(assigneesEndpoint, window.location.origin);
    if (url.origin !== window.location.origin || url.pathname !== endpointUrl.pathname) {
      throw new Error("Liên kết phân trang người được phân công không thuộc API này.");
    }
    return url.toString();
  }

  async function fetchAssignees() {
    const people = [];
    const visited = new Set();
    let url = sameOriginAssigneesUrl(assigneesEndpoint);
    while (url) {
      if (visited.has(url)) throw new Error("API trả về vòng lặp phân trang người được phân công.");
      visited.add(url);
      const response = await fetch(url, {
        method: "GET",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) {
        if (response.status === 403) throw new Error("Tài khoản hiện tại không có quyền phân công cảnh báo.");
        if (response.status === 404) throw new Error("Không tìm thấy danh sách người được phân công (HTTP 404).");
        throw new Error(`Không thể tải danh sách người được phân công (HTTP ${response.status}).`);
      }
      const payload = await response.json();
      if (!payload || !Number.isInteger(payload.count) || !Array.isArray(payload.results)
        || !(payload.next === null || typeof payload.next === "string")
        || !(payload.previous === null || typeof payload.previous === "string")) {
        throw new Error("Danh sách người được phân công không đúng schema API.");
      }
      for (const person of payload.results) {
        if (!person || !Number.isInteger(person.id) || typeof person.username !== "string") {
          throw new Error("Một tài khoản trong danh sách không đúng schema API.");
        }
        people.push(person);
      }
      url = payload.next ? sameOriginAssigneesUrl(payload.next) : null;
    }
    return people;
  }

  async function loadAssignees() {
    assignmentAssignee.disabled = true;
    assignmentSubmit.disabled = true;
    setVisible(assigneeOptionsRetry, false);
    assignmentAssignee.replaceChildren(new Option("Đang tải danh sách…", ""));
    try {
      const people = await fetchAssignees();
      const placeholder = new Option("Chọn người được phân công", "");
      assignmentAssignee.replaceChildren(placeholder);
      for (const person of people) {
        assignmentAssignee.append(new Option(person.username, String(person.id)));
      }
      if (assignmentPendingPayload && assignmentPendingPayload.assignee_id !== null) {
        assignmentAssignee.value = String(assignmentPendingPayload.assignee_id);
      } else if (assignmentConflictDraft) {
        assignmentAssignee.value = String(assignmentConflictDraft.assignee_id);
      }
      if (people.length === 0) {
        setVisible(assigneeOptionsError, true);
        assigneeOptionsError.textContent = "Không có tài khoản đủ điều kiện để phân công.";
      } else {
        setVisible(assigneeOptionsError, false);
      }
    } catch (error) {
      assignmentAssignee.replaceChildren(new Option("Không tải được danh sách", ""));
      setVisible(assigneeOptionsError, true);
      assigneeOptionsError.textContent = error.message || "Không thể tải danh sách người được phân công.";
      setVisible(assigneeOptionsRetry, true);
    } finally {
      assignmentAssignee.disabled = Boolean(assignmentPendingPayload) || assignmentSubmitting;
      assignmentSubmit.disabled = assignmentSubmitting
        || (assignmentPendingPayload?.assignee_id === null)
        || (!assignmentPendingPayload && assignmentAssignee.options.length < 2);
      assignmentSubmit.textContent = assignmentPendingPayload?.assignee_id !== null && assignmentPendingPayload
        ? "Gửi lại cùng yêu cầu" : assignmentConflictDraft ? "Xác nhận phân công" : "Phân công";
    }
  }

  function assignmentErrorMessage(response, payload, wasUnassignment = false) {
    const code = payload && typeof payload.code === "string" ? payload.code : "";
    const detail = payload && typeof payload.detail === "string" ? payload.detail : "";
    const fieldErrors = payload && payload.fields && typeof payload.fields === "object"
      ? Object.entries(payload.fields).flatMap(([field, messages]) =>
        (Array.isArray(messages) ? messages : [messages]).map((message) => `${field}: ${String(message)}`))
      : [];
    if (response.status === 400) {
      if (code === "assignment_closed") return "Cảnh báo đã đóng và không thể thay đổi người phụ trách.";
      if (code === "assignment_unchanged") {
        return wasUnassignment
          ? "Cảnh báo hiện không có người phụ trách để bỏ giao."
          : "Người được chọn đang là người phụ trách hiện tại.";
      }
      if (code === "invalid_assignee") return "Tài khoản được chọn không còn đủ điều kiện nhận cảnh báo.";
      return [detail || "Yêu cầu phân công không hợp lệ (HTTP 400).", ...fieldErrors].join(" ");
    }
    if (response.status === 403) return "Bạn không có quyền thay đổi người phụ trách cảnh báo. " + detail;
    if (response.status === 404) return "Không tìm thấy cảnh báo hoặc bạn không có quyền truy cập (HTTP 404).";
    if (response.status === 409) {
      if (code === "request_id_conflict") return "Mã yêu cầu đã được dùng cho thao tác khác.";
      return "Cảnh báo đã thay đổi. Dữ liệu mới đã được tải lại; hãy kiểm tra trước khi thử lại.";
    }
    return detail || `Không thể phân công cảnh báo (HTTP ${response.status}).`;
  }

  function setAssignmentSubmitting(isSubmitting) {
    assignmentSubmitting = isSubmitting;
    assignmentAssignee.disabled = isSubmitting || Boolean(assignmentPendingPayload);
    assignmentSubmit.disabled = isSubmitting
      || (assignmentPendingPayload?.assignee_id === null)
      || (!assignmentPendingPayload && assignmentAssignee.options.length < 2);
    assignmentUnassign.disabled = isSubmitting;
    assignmentSubmit.textContent = isSubmitting
      ? "Đang gửi…"
      : assignmentPendingPayload ? "Gửi lại cùng yêu cầu"
        : assignmentConflictDraft ? "Xác nhận phân công" : "Phân công";
    assignmentUnassign.textContent = assignmentPendingPayload?.assignee_id === null
      ? "Gửi lại yêu cầu bỏ giao" : "Bỏ giao";
  }

  async function submitAssignment(event) {
    event.preventDefault();
    if (assignmentSubmitting || !currentAlert || !currentAlert.can_assign) return;

    const csrfInput = document.querySelector('form.nav-logout-form input[name="csrfmiddlewaretoken"]');
    if (!csrfInput || !csrfInput.value) {
      setAssignmentFeedback("Không tìm thấy CSRF token. Hãy tải lại trang rồi thử lại.", true);
      return;
    }

    if (assignmentConflictDraft) {
      if (!currentAlert.can_assign || assignmentConflictNeedsFreshDetail) {
        setAssignmentFeedback("Tải lại chi tiết cảnh báo trước khi xác nhận phân công.", true);
        if (assignmentConflictNeedsFreshDetail) await loadDetail();
        return;
      }
      const assigneeId = Number(assignmentAssignee.value);
      if (!Number.isSafeInteger(assigneeId) || assigneeId < 1) {
        setAssignmentFeedback("Hãy chọn người được phân công.", true);
        assignmentAssignee.focus();
        return;
      }
      if (!window.confirm(`Dữ liệu cảnh báo đã thay đổi. Xác nhận phân công ở phiên bản ${currentAlert.version}?`)) {
        return;
      }
      try {
        assignmentPendingPayload = {
          assignee_id: assigneeId,
          expected_version: currentAlert.version,
          request_id: newRequestId(),
          note: assignmentConflictDraft.note,
        };
        if (!persistAssignmentPayload()) {
          assignmentPendingPayload = null;
          setAssignmentFeedback("Trình duyệt không lưu được yêu cầu retry. Hãy bật session storage rồi gửi lại.", true);
          return;
        }
        assignmentConflictDraft = null;
      } catch (error) {
        setAssignmentFeedback(error.message, true);
        return;
      }
    } else if (!assignmentPendingPayload) {
      const assigneeId = Number(assignmentAssignee.value);
      if (!Number.isSafeInteger(assigneeId) || assigneeId < 1) {
        setAssignmentFeedback("Hãy chọn người được phân công.", true);
        assignmentAssignee.focus();
        return;
      }
      try {
        assignmentPendingPayload = {
          assignee_id: assigneeId,
          expected_version: currentAlert.version,
          request_id: newRequestId(),
          note: "",
        };
        if (!persistAssignmentPayload()) {
          assignmentPendingPayload = null;
          setAssignmentFeedback("Trình duyệt không lưu được yêu cầu retry. Hãy bật session storage rồi gửi lại.", true);
          return;
        }
      } catch (error) {
        setAssignmentFeedback(error.message, true);
        return;
      }
    }

    if (assignmentPendingPayload.assignee_id === null) return;
    await sendPendingAssignment();
  }

  async function submitUnassignment() {
    if (assignmentSubmitting || !currentAlert) return;
    if (!assignmentPendingPayload) {
      if (!currentAlert.can_assign || currentAlert.assignee === null) return;
      const username = currentAlert.assignee.username || "người phụ trách hiện tại";
      if (!window.confirm(`Bỏ giao cảnh báo #${currentAlert.id} cho ${username}?`)) return;
      try {
        assignmentPendingPayload = {
          assignee_id: null,
          expected_version: currentAlert.version,
          request_id: newRequestId(),
          note: "",
        };
      } catch (error) {
        setAssignmentFeedback(error.message, true);
        return;
      }
      if (!persistAssignmentPayload()) {
        assignmentPendingPayload = null;
        setAssignmentFeedback("Trình duyệt không lưu được yêu cầu retry. Hãy bật session storage rồi gửi lại.", true);
        return;
      }
    } else if (assignmentPendingPayload.assignee_id !== null) {
      return;
    }
    await sendPendingAssignment();
  }

  async function sendPendingAssignment() {
    const wasUnassignment = assignmentPendingPayload.assignee_id === null;
    const csrfInput = document.querySelector('form.nav-logout-form input[name="csrfmiddlewaretoken"]');
    if (!csrfInput || !csrfInput.value) {
      setAssignmentFeedback("Không tìm thấy CSRF token. Hãy tải lại trang rồi thử lại.", true);
      return;
    }

    setVisible(assignmentFeedback, false);
    setAssignmentSubmitting(true);
    try {
      const response = await fetchActionWithTimeout(assignmentEndpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-CSRFToken": csrfInput.value,
        },
        body: JSON.stringify(assignmentPendingPayload),
      });
      const responsePayload = await readResponsePayload(response);
      if (!response.ok) {
        const message = assignmentErrorMessage(response, responsePayload, wasUnassignment);
        if (response.status === 409 && responsePayload?.code === "alert_version_conflict"
          && !wasUnassignment && assignmentPendingPayload) {
          assignmentConflictDraft = {
            assignee_id: assignmentPendingPayload.assignee_id,
            note: assignmentPendingPayload.note,
          };
          assignmentConflictNeedsFreshDetail = true;
          clearAssignmentPendingPayload();
          await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);
          setAssignmentFeedback("Dữ liệu cảnh báo đã thay đổi. Lựa chọn người nhận vẫn được giữ; hãy kiểm tra chi tiết mới và xác nhận lại trước khi gửi.");
          return;
        }
        if ([400, 403, 404, 409].includes(response.status)) clearAssignmentPendingPayload();
        if (response.status === 403 || response.status === 409
          || response.status === 404
          || (response.status === 400 && responsePayload?.code === "assignment_closed")) {
          await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);
        }
        if (response.status >= 500) {
          setAssignmentFeedback(`${message} Chưa rõ thao tác đã được ghi nhận chưa; có thể gửi lại cùng yêu cầu.`, true);
          return;
        }
        setAssignmentFeedback(message, true);
        return;
      }

      clearAssignmentPendingPayload();
      assignmentConflictDraft = null;
      assignmentConflictNeedsFreshDetail = false;
      await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);
      setAssignmentFeedback(wasUnassignment
        ? "Đã bỏ giao cảnh báo thành công."
        : "Đã phân công cảnh báo thành công.");
    } catch (_error) {
      const timedOut = _error.name === "TimeoutError";
      setAssignmentFeedback(timedOut
        ? `Yêu cầu ${wasUnassignment ? "bỏ giao" : "phân công"} đã hết thời gian chờ; chưa xác định được máy chủ đã ghi nhận hay chưa. Hãy thử gửi lại cùng yêu cầu.`
        : `Mất kết nối khi ${wasUnassignment ? "bỏ giao" : "phân công"}; chưa xác định được máy chủ đã ghi nhận hay chưa. Hãy thử gửi lại cùng yêu cầu.`, true);
      void Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);
    } finally {
      setAssignmentSubmitting(false);
    }
  }

  function renderTransitionPanel(allowedTransitions) {
    transitionStatus.replaceChildren();
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "Chọn trạng thái";
    transitionStatus.append(placeholder);

    for (const status of allowedTransitions) {
      const option = document.createElement("option");
      option.value = status;
      option.textContent = statusLabels[status] || status;
      transitionStatus.append(option);
    }

    const preservedStatus = transitionPendingPayload?.status || transitionConflictDraft?.status;
    if (preservedStatus && !allowedTransitions.includes(preservedStatus)) {
      const option = document.createElement("option");
      option.value = preservedStatus;
      option.disabled = !transitionPendingPayload;
      option.textContent = transitionPendingPayload
        ? statusLabels[preservedStatus] || preservedStatus
        : `Đã chọn trước đó: ${statusLabels[preservedStatus] || preservedStatus} (không còn được phép)`;
      transitionStatus.append(option);
    }

    if (transitionPendingPayload) {
      const pendingStatusOption = Array.from(transitionStatus.options)
        .find((option) => option.value === transitionPendingPayload.status);
      if (pendingStatusOption) transitionStatus.value = transitionPendingPayload.status;
      transitionNote.value = transitionPendingPayload.note;
    } else if (transitionConflictDraft) {
      const draftStatusOption = Array.from(transitionStatus.options)
        .find((option) => option.value === transitionConflictDraft.status);
      if (draftStatusOption) transitionStatus.value = transitionConflictDraft.status;
      transitionNote.value = transitionConflictDraft.note;
    } else {
      transitionNote.value = "";
    }
    transitionNote.required = false;
    transitionStatus.disabled = Boolean(transitionPendingPayload);
    transitionNote.disabled = Boolean(transitionPendingPayload);
    transitionSubmit.textContent = transitionPendingPayload ? "Gửi lại cùng yêu cầu" : "Chuyển trạng thái";
    transitionSubmit.disabled = !transitionPendingPayload && allowedTransitions.length === 0;
    setVisible(transitionNoteError, false);
    setVisible(transitionFeedback, false);
    setVisible(transitionUnavailable, allowedTransitions.length === 0 && !transitionPendingPayload);
    setVisible(transitionForm, allowedTransitions.length > 0 || Boolean(transitionPendingPayload) || Boolean(transitionConflictDraft));
    setVisible(transitionPanel, true);
    updateNoteRequirement();
  }

  function updateNoteRequirement() {
    const required = ["resolved", "dismissed"].includes(transitionStatus.value);
    transitionNote.required = required;
  }

  function newRequestId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    if (!window.crypto || typeof window.crypto.getRandomValues !== "function") {
      throw new Error("Trình duyệt không hỗ trợ tạo mã yêu cầu an toàn.");
    }
    const bytes = window.crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }

  function setTransitionFeedback(message, isError = false) {
    transitionFeedback.textContent = message;
    transitionFeedback.classList.toggle("alert-validation-example", isError);
    setVisible(transitionFeedback, true);
  }

  async function readResponsePayload(response) {
    try {
      return await response.json();
    } catch (_error) {
      return null;
    }
  }

  async function fetchActionWithTimeout(url, options) {
    const controller = new AbortController();
    let timedOut = false;
    const timeout = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, actionTimeoutMs);
    try {
      return await fetch(url, { ...options, signal: controller.signal });
    } catch (error) {
      if (timedOut) {
        const timeoutError = new Error("Yêu cầu đã hết thời gian chờ.");
        timeoutError.name = "TimeoutError";
        throw timeoutError;
      }
      throw error;
    } finally {
      window.clearTimeout(timeout);
    }
  }

  function transitionErrorMessage(response, payload) {
    const code = payload && typeof payload.code === "string" ? payload.code : "";
    const detail = payload && typeof payload.detail === "string" ? payload.detail : "";
    const fieldErrors = payload && payload.fields && typeof payload.fields === "object"
      ? Object.entries(payload.fields).flatMap(([field, messages]) =>
        (Array.isArray(messages) ? messages : [messages]).map((message) => `${field}: ${String(message)}`))
      : [];
    if (response.status === 400) {
      if (code === "note_required" || (payload && payload.fields && payload.fields.note)) {
        return "Vui lòng nhập ghi chú khi hoàn thành hoặc bỏ qua cảnh báo.";
      }
      if (code === "invalid_transition") return "Trạng thái này không còn được phép. Dữ liệu mới đã được tải lại.";
      return [detail || "Yêu cầu chuyển trạng thái không hợp lệ (HTTP 400).", ...fieldErrors].join(" ");
    }
    if (response.status === 403) {
      return "Bạn không có quyền chuyển trạng thái cảnh báo này. " + (detail || "Hãy kiểm tra tài khoản và quyền phụ trách.");
    }
    if (response.status === 404) return "Không tìm thấy cảnh báo hoặc bạn không có quyền truy cập (HTTP 404).";
    if (response.status === 409) {
      if (code === "request_id_conflict") {
        return "Mã yêu cầu đã được dùng cho thao tác khác. Dữ liệu cảnh báo đã được tải lại.";
      }
      return "Cảnh báo đã thay đổi kể từ lần tải gần nhất. Dữ liệu mới đã được tải lại; hãy kiểm tra trước khi thử lại.";
    }
    return detail || `Không thể chuyển trạng thái (HTTP ${response.status}).`;
  }

  function setTransitionSubmitting(isSubmitting) {
    transitionSubmitting = isSubmitting;
    transitionStatus.disabled = isSubmitting || Boolean(transitionPendingPayload);
    transitionNote.disabled = isSubmitting || Boolean(transitionPendingPayload);
    transitionSubmit.disabled = isSubmitting
      || (!transitionPendingPayload && Boolean(currentAlert) && currentAlert.allowed_transitions.length === 0);
    transitionSubmit.textContent = isSubmitting
      ? "Đang gửi…"
      : transitionPendingPayload ? "Gửi lại cùng yêu cầu" : "Chuyển trạng thái";
  }

  async function submitTransition(event) {
    event.preventDefault();
    if (transitionSubmitting || !currentAlert) return;

    const nextStatus = transitionPendingPayload ? transitionPendingPayload.status : transitionStatus.value;
    const note = transitionPendingPayload ? transitionPendingPayload.note : transitionNote.value.trim();
    if (!transitionPendingPayload && !currentAlert.allowed_transitions.includes(nextStatus)) {
      setTransitionFeedback("Trạng thái đã chọn không nằm trong danh sách API cho phép.", true);
      return;
    }
    if (!transitionPendingPayload && ["resolved", "dismissed"].includes(nextStatus) && !note) {
      setVisible(transitionNoteError, true);
      transitionNote.focus();
      return;
    }
    setVisible(transitionNoteError, false);

    const csrfInput = document.querySelector('form.nav-logout-form input[name="csrfmiddlewaretoken"]');
    if (!csrfInput || !csrfInput.value) {
      setTransitionFeedback("Không tìm thấy CSRF token. Hãy tải lại trang rồi thử lại.", true);
      return;
    }

    if (!transitionPendingPayload) {
      try {
        transitionPendingPayload = {
          status: nextStatus,
          expected_version: currentAlert.version,
          request_id: newRequestId(),
          note,
        };
        transitionConflictDraft = null;
      } catch (error) {
        setTransitionFeedback(error.message, true);
        return;
      }
    }
    setVisible(transitionFeedback, false);
    setTransitionSubmitting(true);
    try {
      const response = await fetchActionWithTimeout(actionsEndpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-CSRFToken": csrfInput.value,
        },
        body: JSON.stringify(transitionPendingPayload),
      });
      const responsePayload = await readResponsePayload(response);
      if (!response.ok) {
        const message = transitionErrorMessage(response, responsePayload);
        if ([400, 403, 404, 409].includes(response.status)) transitionPendingPayload = null;
        if (response.status === 409) {
          transitionConflictDraft = { status: nextStatus, note };
        }
        if (response.status === 409 || response.status === 404
          || (response.status === 400 && responsePayload?.code === "invalid_transition")) {
          await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);
        }
        if (response.status >= 500) {
          setTransitionFeedback(`${message} Chưa rõ thao tác đã được ghi nhận chưa; hãy gửi lại cùng yêu cầu.`, true);
          return;
        }
        setTransitionFeedback(message, true);
        return;
      }

      transitionPendingPayload = null;
      transitionConflictDraft = null;
      await Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);
      setTransitionFeedback(`Đã chuyển cảnh báo sang “${statusLabels[nextStatus] || nextStatus}”.`);
    } catch (_error) {
      const timedOut = _error.name === "TimeoutError";
      setTransitionFeedback(timedOut
        ? "Yêu cầu chuyển trạng thái đã hết thời gian chờ; chưa xác định được máy chủ đã ghi nhận hay chưa. Nút gửi lại sẽ dùng cùng request ID."
        : "Mất kết nối khi chuyển trạng thái; chưa xác định được máy chủ đã ghi nhận hay chưa. Nút gửi lại sẽ dùng cùng request ID.", true);
      void Promise.all([loadDetail(), loadActionsPage(actionsEndpoint, 1)]);
    } finally {
      setTransitionSubmitting(false);
    }
  }

  function renderEvidence(evidence) {
    evidenceContent.replaceChildren();

    const overview = document.createElement("div");
    overview.className = "alert-evidence-overview";
    renderFields(overview, {
      schema_version: evidence.schema_version,
      alert_type: evidence.alert_type,
      rule_id: evidence.rule_id,
      rule_version: evidence.rule_version,
      status: evidence.status,
      reason_code: evidence.reason_code,
      is_actionable: evidence.is_actionable,
      evaluated_at: formatDate(evidence.evaluated_at),
    });
    evidenceContent.append(overview);

    for (const [key, title] of [["target", "Đối tượng"], ["metric", "Chỉ số đánh giá"]]) {
      const group = document.createElement("section");
      group.className = "alert-evidence-group";
      const heading = document.createElement("h3");
      heading.textContent = title;
      group.append(heading);
      const value = evidence[key];
      renderFields(group, value);
      evidenceContent.append(group);
    }

    for (const [index, record] of evidence.records.entries()) {
      const group = document.createElement("section");
      group.className = "alert-evidence-group";
      const heading = document.createElement("h3");
      heading.textContent = `Bản ghi nguồn ${index + 1}${record.role ? ` · ${record.role}` : ""}`;
      group.append(heading);
      renderFields(group, record);
      evidenceContent.append(group);
    }

    if (evidence.latest_run) {
      const group = document.createElement("section");
      group.className = "alert-evidence-group";
      const heading = document.createElement("h3");
      heading.textContent = "Lượt thu thập mới nhất";
      group.append(heading);
      renderFields(group, evidence.latest_run);
      evidenceContent.append(group);
    }

    if (evidence.missing_context.length) {
      const group = document.createElement("section");
      group.className = "alert-evidence-group";
      const heading = document.createElement("h3");
      heading.textContent = "Ngữ cảnh còn thiếu";
      const list = document.createElement("ul");
      for (const item of evidence.missing_context) {
        const entry = document.createElement("li");
        entry.textContent = String(item);
        list.append(entry);
      }
      group.append(heading, list);
      evidenceContent.append(group);
    }

    setVisible(evidenceEmpty, evidence.records.length === 0);
  }

  function setReturnLink() {
    const fallback = new URL("/alerts/", window.location.origin);
    const returnTo = new URLSearchParams(window.location.search).get("return_to");
    if (returnTo) {
      try {
        const candidate = new URL(returnTo, window.location.origin);
        if (candidate.origin === window.location.origin && candidate.pathname === fallback.pathname) {
          backLink.href = candidate.toString();
          return;
        }
      } catch (_error) {
        // Keep the safe list URL when the return target is malformed.
      }
    }
    backLink.href = fallback.toString();
  }

  async function loadDetail() {
    setVisible(detailError, false);
    setVisible(detailContent, false);
    setVisible(detailLoading, true);
    detailSection.setAttribute("aria-busy", "true");
    try {
      const response = await fetch(detailEndpoint, {
        method: "GET",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) throw new Error(await responseError(response, "chi tiết cảnh báo"));
      const payload = await response.json();
      validateDetail(payload);
      renderDetail(payload);
      if (assignmentConflictDraft) assignmentConflictNeedsFreshDetail = false;
      setVisible(detailContent, true);
    } catch (error) {
      detailErrorMessage.textContent = error.message || "Đã xảy ra lỗi khi tải chi tiết cảnh báo.";
      setVisible(detailError, true);
    } finally {
      setVisible(detailLoading, false);
      detailSection.setAttribute("aria-busy", "false");
    }
  }

  function validateActions(payload) {
    if (!payload || typeof payload !== "object" || !Number.isInteger(payload.count)
      || !Array.isArray(payload.results)
      || !(payload.next === null || typeof payload.next === "string")
      || !(payload.previous === null || typeof payload.previous === "string")) {
      throw new Error("Lịch sử xử lý không đúng cấu trúc phân trang API.");
    }
    const validUser = (user) => user && Number.isInteger(user.id)
      && typeof user.username === "string" && user.username.trim();
    for (const action of payload.results) {
      if (!action || typeof action !== "object" || !Number.isInteger(action.id)
        || !Number.isInteger(action.actor_id) || typeof action.kind !== "string"
        || !validUser(action.actor)
        || !(action.from_assignee === null || validUser(action.from_assignee))
        || !(action.to_assignee === null || validUser(action.to_assignee))
        || typeof action.from_status !== "string" || typeof action.to_status !== "string"
        || !Number.isInteger(action.alert_version) || typeof action.note !== "string"
        || typeof action.created_at !== "string") {
        throw new Error("Một thao tác lịch sử không đúng schema API.");
      }
    }
  }

  function renderActions(actions) {
    const fragment = document.createDocumentFragment();
    for (const action of actions) {
      const row = document.createElement("tr");
      const kind = historyCell("Thao tác", actionLabels[action.kind] || action.kind);
      const fromStatus = historyCell("Trạng thái trước", statusLabels[action.from_status] || action.from_status);
      const toStatus = historyCell("Trạng thái sau", statusLabels[action.to_status] || action.to_status);
      const actor = historyCell("Người thực hiện", action.actor.username);
      const fromAssignee = historyCell(
        "Người phụ trách trước", action.from_assignee ? action.from_assignee.username : "Chưa giao",
      );
      const toAssignee = historyCell(
        "Người phụ trách sau", action.to_assignee ? action.to_assignee.username : "Chưa giao",
      );
      const note = historyCell("Ghi chú", action.note.trim() || "Không có ghi chú", "alert-history-note");
      const createdAt = dateCell(action.created_at);
      createdAt.dataset.label = "Thời điểm";
      row.append(kind, fromStatus, toStatus, actor, fromAssignee, toAssignee, note, createdAt);
      fragment.append(row);
    }
    actionsRows.replaceChildren(fragment);
  }

  function historyCell(label, value, className = "") {
    const cell = document.createElement("td");
    cell.dataset.label = label;
    cell.textContent = value;
    if (className) cell.className = className;
    return cell;
  }

  async function loadActions() {
    return loadActionsPage(actionsState.currentUrl, actionsState.currentPage);
  }

  function pageNumber(url, fallback) {
    const value = new URL(url, window.location.origin).searchParams.get("page");
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback;
  }

  function sameOriginActionsUrl(value) {
    if (value === null) return null;
    const url = new URL(value, window.location.origin);
    const endpointUrl = new URL(actionsEndpoint, window.location.origin);
    if (url.origin !== window.location.origin || url.pathname !== endpointUrl.pathname) {
      throw new Error("Liên kết phân trang lịch sử không thuộc endpoint cảnh báo này.");
    }
    return url.toString();
  }

  async function loadActionsPage(url, page) {
    actionsState.currentUrl = url;
    actionsState.currentPage = page;
    setVisible(actionsError, false);
    setVisible(actionsEmpty, false);
    setVisible(actionsContent, false);
    setVisible(actionsLoading, true);
    actionsSection.setAttribute("aria-busy", "true");
    try {
      const response = await fetch(url, {
        method: "GET",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) throw new Error(await responseError(response, "lịch sử xử lý"));
      const payload = await response.json();
      validateActions(payload);
      actionsState.nextUrl = sameOriginActionsUrl(payload.next);
      actionsState.previousUrl = sameOriginActionsUrl(payload.previous);
      actionsState.currentPage = pageNumber(url, page);
      if (payload.results.length === 0) {
        setVisible(actionsEmpty, true);
        return;
      }
      renderActions(payload.results);
      actionsPage.textContent = `Trang ${actionsState.currentPage}`;
      setVisible(actionsContent, true);
      setVisible(actionsPagination, Boolean(actionsState.nextUrl || actionsState.previousUrl));
      actionsPrevious.disabled = !actionsState.previousUrl;
      actionsNext.disabled = !actionsState.nextUrl;
    } catch (error) {
      actionsErrorMessage.textContent = error.message || "Đã xảy ra lỗi khi tải lịch sử xử lý.";
      setVisible(actionsError, true);
    } finally {
      setVisible(actionsLoading, false);
      actionsSection.setAttribute("aria-busy", "false");
      actionsPrevious.disabled = !actionsState.previousUrl;
      actionsNext.disabled = !actionsState.nextUrl;
    }
  }

  detailRetry.addEventListener("click", loadDetail);
  transitionStatus.addEventListener("change", updateNoteRequirement);
  transitionStatus.addEventListener("change", () => {
    if (transitionConflictDraft) transitionConflictDraft.status = transitionStatus.value;
  });
  transitionNote.addEventListener("input", () => {
    if (transitionConflictDraft) transitionConflictDraft.note = transitionNote.value;
  });
  transitionForm.addEventListener("submit", submitTransition);
  if (assignmentForm) assignmentForm.addEventListener("submit", submitAssignment);
  if (assignmentUnassign) assignmentUnassign.addEventListener("click", submitUnassignment);
  if (assigneeOptionsRetry) assigneeOptionsRetry.addEventListener("click", loadAssignees);
  actionsRetry.addEventListener("click", loadActions);
  actionsPrevious.addEventListener("click", () => {
    if (actionsState.previousUrl) loadActionsPage(actionsState.previousUrl, actionsState.currentPage - 1);
  });
  actionsNext.addEventListener("click", () => {
    if (actionsState.nextUrl) loadActionsPage(actionsState.nextUrl, actionsState.currentPage + 1);
  });
  setReturnLink();
  loadDetail();
  loadActions();
})();
