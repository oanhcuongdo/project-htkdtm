
import {
  getReportReason,
  REPORT_REASON_MIN_LENGTH,
  REPORT_REASON_MAX_LENGTH,
  REPORT_DESCRIPTION_MAX_LENGTH,
  REPORT_SESSION_MAX_LENGTH
} from '../data/reportReasons';

import {
  isValidCompareId,
  normalizeRoomId
} from './compareUtils';

function invalid(message) {
  return {
    valid: false,
    message,
    payload: null
  };
}

export function validateReport({
  factId,
  reporterSessionId,
  reasonId,
  description = ''
} = {}) {

  // 1. Kiem tra ma phong

  const normalizedFactId = normalizeRoomId(factId);

  if (!isValidCompareId(normalizedFactId)) {
    return invalid('Mã phòng trọ không hợp lệ.');
  }

  // 2. Kiem tra phien nguoi dung

  if (
    typeof reporterSessionId !== 'string' ||
    reporterSessionId.trim() === '' ||
    reporterSessionId.length > REPORT_SESSION_MAX_LENGTH
  ) {
    return invalid(
      'Không xác định được phiên người dùng. Vui lòng tải lại trang.'
    );
  }

  // 3. Kiem tra ly do

  const reason = getReportReason(reasonId);

  if (!reason) {
    return invalid('Vui lòng chọn lý do báo cáo.');
  }

  if (
    reason.label.length < REPORT_REASON_MIN_LENGTH ||
    reason.label.length > REPORT_REASON_MAX_LENGTH
  ) {
    return invalid('Lý do báo cáo không hợp lệ.');
  }

  // 4. Kiem tra mo ta

  if (typeof description !== 'string') {
    return invalid('Nội dung mô tả không hợp lệ.');
  }

  if (
    description.length > REPORT_DESCRIPTION_MAX_LENGTH
  ) {
    return invalid(
      'Mô tả không được vượt quá 1000 ký tự.'
    );
  }

  const cleanDescription = description.trim();

  // 5. Bat buoc mo ta neu chon ly do khac

  if (
    reasonId === 'other' &&
    cleanDescription === ''
  ) {
    return invalid(
      'Vui lòng mô tả cụ thể khi chọn lý do khác.'
    );
  }

  // 6. Tra ve du lieu san sang gui API

  return {
    valid: true,
    message: '',
    payload: {
      factId: normalizedFactId,
      reporterSessionId: reporterSessionId.trim(),
      reason: reason.label,
      description: cleanDescription || null
    }
  };
}
