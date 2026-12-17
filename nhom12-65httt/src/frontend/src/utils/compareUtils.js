
export const MIN_COMPARE_ROOMS = 2;
export const MAX_COMPARE_ROOMS = 3;

// Chuan hoa ma phong
export function normalizeRoomId(value) {
  return typeof value === 'string'
    ? value.trim().toLowerCase()
    : '';
}

// Kiem tra UUID
export function isValidCompareId(value) {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
    .test(normalizeRoomId(value));
}

// Kiem tra danh sach phong so sanh
export function validateCompareIds(ids) {
  if (!Array.isArray(ids)) {
    return {
      valid: false,
      message: 'Danh sách phòng không hợp lệ.'
    };
  }

  if (ids.length < MIN_COMPARE_ROOMS) {
    return {
      valid: false,
      message: 'Vui lòng chọn ít nhất 2 phòng.'
    };
  }

  if (ids.length > MAX_COMPARE_ROOMS) {
    return {
      valid: false,
      message: 'Chỉ được so sánh tối đa 3 phòng.'
    };
  }

  if (!ids.every(isValidCompareId)) {
    return {
      valid: false,
      message: 'Danh sách chứa mã phòng không hợp lệ.'
    };
  }

  const normalized = ids.map(normalizeRoomId);

  if (new Set(normalized).size !== normalized.length) {
    return {
      valid: false,
      message: 'Danh sách có phòng bị trùng lặp.'
    };
  }

  return {
    valid: true,
    message: ''
  };
}

// Tim gia tri noi troi
export function getBestValue(values, direction) {
  if (
    !Array.isArray(values) ||
    values.length < MIN_COMPARE_ROOMS ||
    !values.every(Number.isFinite) ||
    !['min', 'max'].includes(direction)
  ) {
    return null;
  }

  const min = Math.min(...values);
  const max = Math.max(...values);

  if (min === max) return null;

  return direction === 'min' ? min : max;
}
