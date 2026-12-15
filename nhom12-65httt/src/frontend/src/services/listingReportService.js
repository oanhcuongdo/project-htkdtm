
import {
  submitListingReport
} from './reportService';

// Chuyen loi API thanh thong bao de hieu
function getReportErrorMessage(error) {
  const status = error.response?.status;

  if (status === 400 || status === 422) {
    return 'Thông tin báo cáo không hợp lệ.';
  }

  if (status === 401) {
    return 'Phiên đăng nhập không hợp lệ. Vui lòng kiểm tra lại.';
  }

  if (status === 403) {
    return 'Bạn không có quyền thực hiện thao tác này.';
  }

  if (status === 404) {
    return 'Không tìm thấy tin đăng cần báo cáo.';
  }

  if (status === 409) {
    return 'Yêu cầu báo cáo bị xung đột hoặc đã tồn tại.';
  }

  if (status === 429) {
    return 'Bạn đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau.';
  }

  if (
    error.code === 'ECONNABORTED' ||
    error.code === 'ETIMEDOUT'
  ) {
    return 'Yêu cầu quá thời gian chờ. Chưa xác nhận được báo cáo đã lưu hay chưa.';
  }

  if (error.isAxiosError && !error.response) {
    return 'Không thể kết nối đến máy chủ. Chưa xác nhận được kết quả gửi báo cáo.';
  }

  if (status >= 500) {
    return 'Máy chủ gặp sự cố. Chưa xác nhận được báo cáo đã lưu hay chưa.';
  }

  return 'Không xác nhận được kết quả gửi báo cáo.';
}

// Gui bao cao thong qua service co san
export async function sendRoomReport({
  factId,
  reporterSessionId,
  reason,
  description
}) {
  let result;

  try {
    result = await submitListingReport({
      factId,
      reporterSessionId,
      reason,
      description: description || null
    });
  } catch (error) {
    throw new Error(getReportErrorMessage(error));
  }

  // Kiem tra du lieu Backend tra ve
  const validResponse =
    result &&
    Number.isSafeInteger(result.report_id) &&
    result.report_id > 0 &&
    typeof result.fact_id === 'string' &&
    result.fact_id.toLowerCase() === factId.toLowerCase() &&
    result.status === 'pending';

  if (!validResponse) {
    throw new Error(
      'Hệ thống trả về dữ liệu không hợp lệ. Chưa xác nhận được báo cáo đã lưu hay chưa.'
    );
  }

  return result;
}
