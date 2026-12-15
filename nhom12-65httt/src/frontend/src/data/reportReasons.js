
export const REPORT_REASONS = [
  {
    id: 'false_information',
    label: 'Tin đăng sai sự thật',
    description:
      'Thông tin phòng không đúng với tình trạng thực tế.'
  },
  {
    id: 'suspected_scam',
    label: 'Nghi ngờ lừa đảo',
    description:
      'Có dấu hiệu yêu cầu chuyển tiền hoặc giao dịch đáng ngờ.'
  },
  {
    id: 'incorrect_price',
    label: 'Giá thuê không đúng thực tế',
    description:
      'Giá thuê hoặc các khoản phí khác với nội dung tin đăng.'
  },
  {
    id: 'unavailable_room',
    label: 'Phòng đã được cho thuê',
    description:
      'Phòng không còn trống nhưng tin đăng vẫn hoạt động.'
  },
  {
    id: 'incorrect_images',
    label: 'Hình ảnh không đúng thực tế',
    description:
      'Hình ảnh không phản ánh đúng phòng được quảng cáo.'
  },
  {
    id: 'incorrect_contact',
    label: 'Thông tin liên hệ không chính xác',
    description:
      'Thông tin liên hệ không đúng hoặc không thể xác nhận.'
  },
  {
    id: 'duplicate_listing',
    label: 'Tin đăng trùng lặp',
    description:
      'Tin đăng bị lặp lại nhiều lần trên hệ thống.'
  },
  {
    id: 'other',
    label: 'Lý do khác',
    description:
      'Vấn đề khác chưa được liệt kê ở trên.'
  }
];

export const REPORT_REASON_MIN_LENGTH = 3;
export const REPORT_REASON_MAX_LENGTH = 100;
export const REPORT_DESCRIPTION_MAX_LENGTH = 1000;
export const REPORT_SESSION_MAX_LENGTH = 100;

export function getReportReason(reasonId) {
  return REPORT_REASONS.find(
    reason => reason.id === reasonId
  ) || null;
}
