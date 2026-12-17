
import {
  normalizeRoomId,
  isValidCompareId
} from './compareUtils';

const STORAGE_PREFIX = 'smartrent_report_history_v1:';

// Luu tam trong bo nho khi Local Storage khong kha dung
const memoryHistory = new Set();

// Tao khoa luu tru theo phong va phien
function getStorageKey(factId, sessionId) {
  const normalizedId = normalizeRoomId(factId);

  if (
    !isValidCompareId(normalizedId) ||
    typeof sessionId !== 'string' ||
    sessionId.trim() === '' ||
    sessionId.length > 100
  ) {
    return null;
  }

  return (
    STORAGE_PREFIX +
    encodeURIComponent(sessionId.trim()) +
    ':' +
    normalizedId
  );
}

// Kiem tra phong da duoc bao cao
export function hasReportedRoom(
  factId,
  sessionId
) {
  const key = getStorageKey(factId, sessionId);

  if (!key) return false;

  if (memoryHistory.has(key)) {
    return true;
  }

  try {
    return localStorage.getItem(key) === '1';
  } catch {
    return false;
  }
}

// Luu dau bao cao thanh cong
export function markRoomAsReported(
  factId,
  sessionId
) {
  const key = getStorageKey(factId, sessionId);

  if (!key) return false;

  memoryHistory.add(key);

  try {
    localStorage.setItem(key, '1');
    return true;
  } catch {
    return false;
  }
}
