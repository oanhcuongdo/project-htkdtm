import test from 'node:test';
import assert from 'node:assert/strict';
import {
  THEME_STORAGE_KEY,
  applyTheme,
  getInitialTheme,
  toggleTheme,
} from '../src/services/theme.js';

function createMemoryStorage(initial = {}) {
  const store = new Map(Object.entries(initial));
  return {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => {
      store.set(key, String(value));
    },
  };
}

test('toggleTheme chuyển đổi qua lại giữa light và dark', () => {
  assert.equal(toggleTheme('light'), 'dark');
  assert.equal(toggleTheme('dark'), 'light');
});

test('getInitialTheme ưu tiên giá trị đã lưu trong localStorage', () => {
  const darkStorage = createMemoryStorage({ [THEME_STORAGE_KEY]: 'dark' });
  const lightStorage = createMemoryStorage({ [THEME_STORAGE_KEY]: 'light' });

  assert.equal(getInitialTheme(darkStorage, null), 'dark');
  assert.equal(getInitialTheme(lightStorage, { matchMedia: () => ({ matches: true }) }), 'light');
});

test('getInitialTheme dùng prefers-color-scheme khi chưa lưu cấu hình', () => {
  const emptyStorage = createMemoryStorage();

  assert.equal(getInitialTheme(emptyStorage, { matchMedia: () => ({ matches: true }) }), 'dark');
  assert.equal(getInitialTheme(emptyStorage, { matchMedia: () => ({ matches: false }) }), 'light');
  assert.equal(getInitialTheme(emptyStorage, null), 'light');
});

test('applyTheme cập nhật dataset.theme, colorScheme và lưu vào storage', () => {
  const storage = createMemoryStorage();
  const doc = { documentElement: { dataset: {}, style: {} } };

  const result = applyTheme('dark', doc, storage);

  assert.equal(result, 'dark');
  assert.equal(doc.documentElement.dataset.theme, 'dark');
  assert.equal(doc.documentElement.style.colorScheme, 'dark');
  assert.equal(storage.getItem(THEME_STORAGE_KEY), 'dark');
});
