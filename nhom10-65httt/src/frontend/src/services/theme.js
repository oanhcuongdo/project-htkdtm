export const THEME_STORAGE_KEY = 'hotel-bi-theme';

export function getInitialTheme(storage = globalThis.localStorage, win = globalThis.window) {
  try {
    const saved = storage?.getItem?.(THEME_STORAGE_KEY);
    if (saved === 'dark' || saved === 'light') {
      return saved;
    }
  } catch {
    // Bỏ qua lỗi truy cập storage trong môi trường hạn chế
  }

  try {
    if (win?.matchMedia?.('(prefers-color-scheme: dark)')?.matches) {
      return 'dark';
    }
  } catch {
    // Bỏ qua lỗi matchMedia
  }

  return 'light';
}

export function toggleTheme(currentTheme) {
  return currentTheme === 'dark' ? 'light' : 'dark';
}

export function applyTheme(theme, doc = globalThis.document, storage = globalThis.localStorage) {
  const normalized = theme === 'dark' ? 'dark' : 'light';

  if (doc?.documentElement) {
    doc.documentElement.dataset.theme = normalized;
    doc.documentElement.style.colorScheme = normalized;
  }

  try {
    storage?.setItem?.(THEME_STORAGE_KEY, normalized);
  } catch {
    // Bỏ qua lỗi lưu storage
  }

  return normalized;
}
