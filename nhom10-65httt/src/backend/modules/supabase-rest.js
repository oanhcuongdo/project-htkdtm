// Client REST tối giản cho Supabase (PostgREST) dùng trong công cụ quản lý dữ liệu.
// Phụ trách: Bùi Ngọc Tùng Sơn (2351160546) - Nhóm 10 - 65HTTT.
//
// Lý do không dùng @supabase/supabase-js: thư viện bản 2.120+ yêu cầu Node.js 22 (WebSocket gốc)
// nên báo lỗi trên Node.js 18/20. Công cụ đọc dữ liệu chỉ cần REST, dùng `fetch` có sẵn từ Node.js 18.

import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';

const backendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PLACEHOLDER = /YOUR_|<|>/;

function usable(value) {
  return Boolean(value) && !PLACEHOLDER.test(value);
}

function readEnvFile(file) {
  return existsSync(file) ? dotenv.parse(readFileSync(file)) : {};
}

/**
 * Đọc cấu hình kết nối theo thứ tự ưu tiên:
 *  1. Biến môi trường của tiến trình.
 *  2. `src/backend/.env` (SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY hoặc SUPABASE_ANON_KEY).
 *  3. `src/frontend/.env.local` (VITE_SUPABASE_URL + publishable key, chỉ đủ quyền đọc).
 */
export function loadConnectionConfig({ requireServiceRole = false } = {}) {
  const backendEnv = readEnvFile(path.join(backendDir, '.env'));
  const frontendEnv = readEnvFile(path.resolve(backendDir, '..', 'frontend', '.env.local'));
  const pick = (...keys) => keys.map((key) => process.env[key] ?? backendEnv[key] ?? frontendEnv[key]).find(usable);

  const url = pick('SUPABASE_URL', 'VITE_SUPABASE_URL');
  const serviceRoleKey = pick('SUPABASE_SERVICE_ROLE_KEY');
  const readKey = serviceRoleKey ?? pick('SUPABASE_ANON_KEY', 'SUPABASE_PUBLISHABLE_KEY', 'VITE_SUPABASE_ANON_KEY', 'VITE_SUPABASE_PUBLISHABLE_KEY');

  if (!url) throw new Error('Chưa cấu hình SUPABASE_URL (src/backend/.env) hoặc VITE_SUPABASE_URL (src/frontend/.env.local).');
  if (requireServiceRole && !serviceRoleKey) throw new Error('Thao tác ghi cần SUPABASE_SERVICE_ROLE_KEY trong src/backend/.env (không dùng ở frontend).');
  if (!readKey) throw new Error('Chưa cấu hình khóa truy cập Supabase (SUPABASE_SERVICE_ROLE_KEY, SUPABASE_ANON_KEY hoặc VITE_SUPABASE_PUBLISHABLE_KEY).');

  return { url, key: readKey, role: serviceRoleKey ? 'service_role' : 'anon (chỉ đọc)' };
}

export function createRestClient({ url, key, fetchImpl = globalThis.fetch }) {
  if (typeof fetchImpl !== 'function') throw new Error('Cần Node.js 18 trở lên (có sẵn fetch).');
  const base = `${url.replace(/\/+$/, '')}/rest/v1/`;
  const headers = { apikey: key, Authorization: `Bearer ${key}` };

  async function request(resource, init = {}) {
    const response = await fetchImpl(base + resource, { ...init, headers: { ...headers, ...init.headers } });
    if (!response.ok) {
      let detail = await response.text();
      try { detail = JSON.parse(detail).message ?? detail; } catch { /* giữ nguyên văn bản lỗi */ }
      const error = new Error(`Supabase ${response.status} tại "${resource.split('?')[0]}": ${detail}`);
      error.status = response.status;
      throw error;
    }
    return response;
  }

  return {
    /** Đọc toàn bộ bảng theo từng trang (PostgREST giới hạn mặc định 1000 dòng/lần). */
    async selectAll(table, { select = '*', order = 'id.asc', pageSize = 1000 } = {}) {
      const rows = [];
      for (let from = 0; ; from += pageSize) {
        const response = await request(`${table}?select=${encodeURIComponent(select)}&order=${order}`, {
          headers: { 'Range-Unit': 'items', Range: `${from}-${from + pageSize - 1}` },
        });
        const page = await response.json();
        rows.push(...page);
        if (page.length < pageSize) return rows;
      }
    },

    async count(table) {
      const response = await request(`${table}?select=id`, { method: 'HEAD', headers: { Prefer: 'count=exact', Range: '0-0' } });
      const total = response.headers.get('content-range')?.split('/')[1];
      return total === undefined || total === '*' ? null : Number(total);
    },

    async insert(table, rows) {
      const response = await request(table, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Prefer: 'return=representation' },
        body: JSON.stringify(rows),
      });
      return response.json();
    },
  };
}

/** Đọc 3 bảng dữ liệu nghiệp vụ chính của hệ thống. */
export async function loadBusinessTables(client) {
  const [hotels, snapshots, performance] = await Promise.all([
    client.selectAll('hotels', { select: 'id,name,city,area,stars,rating,rating_source_url,image_url,room_types,estimated_fields,created_at' }),
    client.selectAll('room_price_snapshots', { select: 'id,hotel_id,room_type,price,currency,stay_date,captured_at,source_name,source_url,created_at' }),
    client.selectAll('hotel_monthly_performance', { select: 'id,hotel_id,report_month,rooms_available,rooms_sold,room_revenue,source_name,created_at' }),
  ]);
  return { hotels, snapshots, performance };
}
