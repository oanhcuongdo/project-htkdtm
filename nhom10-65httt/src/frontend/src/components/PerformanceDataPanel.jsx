import React, { useMemo, useState } from 'react';
import {
  AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, Download,
  FileSpreadsheet, Pencil, Plus, RefreshCw, Search, Trash2, Upload, XCircle,
} from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { useHotelData } from '../data/HotelDataProvider';
import { supabase } from '../services/supabase';
import {
  buildPerformanceHealthSummary,
  buildPerformanceTemplateCsv,
  computeRowKpis,
  normalizeReportMonth,
  parsePerformanceCsvText,
  parsePerformanceImportTable,
  validatePerformanceRecord,
} from '../services/performanceManagement';
import './priceImport.css';

const PAGE_SIZE = 10;
const UPSERT_CHUNK = 100;

const money = (value) => new Intl.NumberFormat('vi-VN').format(Math.round(value || 0));

function formatMonthLabel(value) {
  if (!value) return '—';
  const normalized = normalizeReportMonth(value);
  return normalized ? normalized.slice(0, 7) : String(value);
}

function downloadCsvFile(content, filename) {
  const blob = new Blob(['\ufeff', content], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function exportPerformanceRowsCsv(rows, filename) {
  if (!rows.length) return;
  const headers = [
    'Khách sạn', 'Thành phố', 'Tháng báo cáo', 'Phòng khả dụng',
    'Phòng đã bán', 'Công suất (%)', 'ADR (VNĐ)', 'RevPAR (VNĐ)',
    'Doanh thu phòng (VNĐ)', 'Nguồn dữ liệu',
  ];
  const lines = [
    headers.join(','),
    ...rows.map((row) => [
      row.hotel,
      row.city,
      row.month,
      row.roomsAvailable,
      row.roomsSold,
      row.kpis.occupancyPct.toFixed(1),
      Math.round(row.kpis.adr),
      Math.round(row.kpis.revpar),
      Math.round(row.roomRevenue),
      row.source || '',
    ].map((cell) => `"${String(cell ?? '').replaceAll('"', '""')}"`).join(',')),
  ];
  downloadCsvFile(lines.join('\r\n'), filename);
}

async function readPerformanceFile(file, options) {
  const name = file.name.toLowerCase();
  if (name.endsWith('.csv') || name.endsWith('.txt')) {
    return parsePerformanceCsvText(await file.text(), options);
  }
  if (name.endsWith('.xlsx')) {
    const { default: readXlsxFile } = await import('read-excel-file/browser');
    const sheets = await readXlsxFile(file);
    const sheet = sheets.find((s) => /perf|hieu|van.?hanh|kpi|month/i.test(s.sheet)) || sheets[0];
    return parsePerformanceImportTable(sheet ? sheet.data : [], options);
  }
  throw new Error('Chỉ hỗ trợ file .xlsx hoặc .csv');
}

function TablePagination({ page, total, onChange }) {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  return (
    <div className="pagination">
      <span>
        Hiển thị <b>{total ? (page - 1) * PAGE_SIZE + 1 : 0}–{Math.min(page * PAGE_SIZE, total)}</b> trên <b>{total}</b> bản ghi
      </span>
      <div>
        <button disabled={page <= 1} onClick={() => onChange(Math.max(1, page - 1))} aria-label="Trang trước">
          <ChevronLeft size={16} />
        </button>
        <span>Trang {page} / {pages}</span>
        <button disabled={page >= pages} onClick={() => onChange(Math.min(pages, page + 1))} aria-label="Trang sau">
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}

function PerformanceEditorModal({ record, hotels, existingRecords, onClose, onSaved, notify }) {
  const [form, setForm] = useState(() => ({
    hotelId: String(record?.hotelId || hotels[0]?.id || ''),
    reportMonth: record?.month ? record.month.slice(0, 7) : '2026-01',
    roomsAvailable: record?.roomsAvailable ? String(record.roomsAvailable) : '',
    roomsSold: record?.roomsSold !== undefined && record?.roomsSold !== null ? String(record.roomsSold) : '',
    roomRevenue: record?.roomRevenue !== undefined && record?.roomRevenue !== null ? String(record.roomRevenue) : '',
    source: record?.source || 'Báo cáo vận hành nội bộ',
  }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const update = (key) => (event) => {
    setError('');
    setForm((current) => ({ ...current, [key]: event.target.value }));
  };

  const validation = useMemo(
    () => validatePerformanceRecord(form, {
      hotels,
      existingRecords,
      ignoreId: record?.id ?? null,
    }),
    [form, hotels, existingRecords, record],
  );

  const previewKpis = useMemo(
    () => computeRowKpis({
      roomsAvailable: Number(form.roomsAvailable) || 0,
      roomsSold: Number(form.roomsSold) || 0,
      roomRevenue: Number(form.roomRevenue) || 0,
    }),
    [form.roomsAvailable, form.roomsSold, form.roomRevenue],
  );

  async function handleSubmit(event) {
    event.preventDefault();
    if (!validation.valid) {
      setError(validation.errors[0] || 'Dữ liệu vận hành chưa hợp lệ.');
      return;
    }
    if (!record && validation.duplicateRecord) {
      setError('Đã tồn tại bản ghi cho khách sạn và tháng báo cáo này. Hãy sửa bản ghi cũ hoặc dùng Nhập từ file để cập nhật.');
      return;
    }
    if (!supabase) {
      setError('Chưa cấu hình kết nối Supabase.');
      return;
    }

    setBusy(true);
    setError('');
    try {
      const result = record
        ? await supabase
          .from('hotel_monthly_performance')
          .update(validation.payload)
          .eq('id', record.id)
          .select('id')
          .single()
        : await supabase
          .from('hotel_monthly_performance')
          .insert(validation.payload)
          .select('id')
          .single();
      if (result.error) throw result.error;
      onSaved();
      notify(record ? 'Đã cập nhật dữ liệu vận hành tháng.' : 'Đã thêm kỳ vận hành tháng mới.');
      onClose();
    } catch (saveError) {
      setError(saveError.message || 'Không thể lưu dữ liệu vận hành.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation">
      <form className="modal-card" onSubmit={handleSubmit} role="dialog" aria-modal="true" aria-labelledby="perf-editor-title">
        <div className="modal-title">
          <div>
            <small>QUẢN TRỊ DỮ LIỆU · HIỆU QUẢ VẬN HÀNH</small>
            <h2 id="perf-editor-title">{record ? 'Sửa dữ liệu vận hành tháng' : 'Thêm kỳ vận hành tháng'}</h2>
          </div>
          <button type="button" className="icon-button" aria-label="Đóng" onClick={onClose}>×</button>
        </div>

        {(error || validation.errors.length > 0) && (
          <div className="auth-error" role="alert">
            {error || validation.errors[0]}
          </div>
        )}
        {!error && !record && validation.duplicateRecord && (
          <div className="import-note">
            Khóa <b>(hotel_id, {form.reportMonth}-01)</b> đã có trong CSDL — không thể thêm trùng mới.
          </div>
        )}

        <div className="form-two">
          <label>
            Khách sạn
            <select required value={form.hotelId} onChange={update('hotelId')}>
              {hotels.map((hotel) => (
                <option key={hotel.id} value={hotel.id}>
                  {hotel.name} — {hotel.city}
                </option>
              ))}
            </select>
          </label>
          <label>
            Tháng báo cáo (chuẩn hóa YYYY-MM-01)
            <input required type="month" value={form.reportMonth} onChange={update('reportMonth')} />
          </label>
        </div>

        <div className="form-two">
          <label>
            Số phòng khả dụng (&gt; 0)
            <input required type="number" min="1" step="1" value={form.roomsAvailable} onChange={update('roomsAvailable')} />
          </label>
          <label>
            Số phòng đã bán (&le; khả dụng)
            <input required type="number" min="0" step="1" value={form.roomsSold} onChange={update('roomsSold')} />
          </label>
        </div>

        <div className="form-two">
          <label>
            Doanh thu phòng (VNĐ)
            <input required type="number" min="0" step="1000" value={form.roomRevenue} onChange={update('roomRevenue')} />
          </label>
          <label>
            Nguồn dữ liệu
            <input maxLength={200} value={form.source} onChange={update('source')} placeholder="VD: Báo cáo vận hành nội bộ" />
          </label>
        </div>

        <div className="read-only-note" style={{ marginBottom: 0 }}>
          <b>KPI ước tính tự động:</b>{' '}
          Công suất <b>{previewKpis.occupancyPct.toFixed(1)}%</b> ·{' '}
          ADR <b>{money(previewKpis.adr)} ₫</b> ·{' '}
          RevPAR <b>{money(previewKpis.revpar)} ₫</b>
        </div>

        <div className="modal-actions">
          <button type="button" className="button button-outline" onClick={onClose}>Hủy</button>
          <button
            type="submit"
            className="button button-primary"
            disabled={busy || !hotels.length || !validation.valid || (!record && Boolean(validation.duplicateRecord))}
          >
            {busy ? 'Đang lưu...' : 'Lưu bản ghi'}
          </button>
        </div>
      </form>
    </div>
  );
}

function PerformanceImportModal({ hotels, existingRecords, onClose, onImported, notify }) {
  const [fileName, setFileName] = useState('');
  const [defaultSource, setDefaultSource] = useState('Báo cáo vận hành nội bộ');
  const [parsed, setParsed] = useState(null);
  const [fileError, setFileError] = useState('');
  const [reading, setReading] = useState(false);
  const [filter, setFilter] = useState('all');
  const [importing, setImporting] = useState(false);
  const [doneCount, setDoneCount] = useState(null);

  const handleFile = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setReading(true);
    setFileError('');
    setDoneCount(null);
    setFileName(file.name);
    try {
      const result = await readPerformanceFile(file, { hotels, existingRecords, defaultSource });
      setParsed(result);
    } catch (err) {
      setParsed(null);
      setFileError(err.message || 'Không thể đọc file dữ liệu.');
    } finally {
      setReading(false);
      event.target.value = '';
    }
  };

  const validCount = parsed?.validRows.length || 0;
  const updateCount = parsed?.validRows.filter((row) => row.isUpdate).length || 0;
  const insertCount = validCount - updateCount;
  const invalidCount = parsed?.invalidRows.length || 0;

  const combinedRows = useMemo(() => {
    if (!parsed) return [];
    const list = [
      ...parsed.validRows.map((row) => ({
        ...row,
        status: row.isUpdate ? 'update' : 'insert',
      })),
      ...parsed.invalidRows.map((row) => ({
        ...row,
        status: 'invalid',
      })),
    ].sort((a, b) => a.rowNumber - b.rowNumber);
    if (filter === 'all') return list;
    return list.filter((item) => item.status === filter);
  }, [parsed, filter]);

  const handleUpsert = async () => {
    if (!parsed?.validRows.length || !supabase) return;
    setImporting(true);
    setFileError('');
    try {
      const payloads = parsed.validRows.map((row) => row.payload);
      for (let i = 0; i < payloads.length; i += UPSERT_CHUNK) {
        const chunk = payloads.slice(i, i + UPSERT_CHUNK);
        const { error } = await supabase
          .from('hotel_monthly_performance')
          .upsert(chunk, { onConflict: 'hotel_id,report_month' });
        if (error) throw error;
      }
      setDoneCount(payloads.length);
      onImported();
      notify(`Đã nạp/cập nhật ${payloads.length} bản ghi vận hành tháng.`);
    } catch (err) {
      setFileError(err.message || 'Không thể nạp dữ liệu vào Supabase.');
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="modal-backdrop" role="presentation">
      <div className="modal-card import-dialog" role="dialog" aria-modal="true" aria-labelledby="perf-import-title">
        <div className="modal-title">
          <div>
            <small>NHẬP HÀNG LOẠT · UPSERT THEO (KHÁCH SẠN, THÁNG)</small>
            <h2 id="perf-import-title">Nhập dữ liệu hiệu quả vận hành từ CSV / Excel</h2>
          </div>
          <button type="button" className="icon-button" aria-label="Đóng" onClick={onClose}>×</button>
        </div>

        <ol className="import-steps">
          <li className={parsed ? 'done' : 'current'}>Tải mẫu &amp; chọn file</li>
          <li className={parsed && !parsed.missingHeaders.length ? 'done' : parsed ? 'current' : ''}>Kiểm tra ràng buộc</li>
          <li className={doneCount !== null ? 'done' : parsed?.validRows.length ? 'current' : ''}>Upsert vào Supabase</li>
        </ol>

        <div className="import-upload">
          <button
            type="button"
            className="button button-outline"
            onClick={() => downloadCsvFile(buildPerformanceTemplateCsv(hotels[0]), 'mau-nhap-hieu-qua-van-hanh.csv')}
          >
            <Download size={14} />Tải file mẫu CSV
          </button>
          <label className="button button-primary upload-button">
            <Upload size={14} />{reading ? 'Đang đọc...' : 'Chọn file .csv / .xlsx'}
            <input type="file" accept=".csv,.txt,.xlsx" onChange={handleFile} disabled={reading || importing} />
          </label>
          {fileName && <span className="import-file"><FileSpreadsheet size={14} />{fileName}</span>}
        </div>

        <p className="import-hint">
          Cột bắt buộc: <b>hotel</b> (tên hoặc ID khách sạn), <b>reportMonth</b> (VD: 2026-04 hoặc 2026-04-01), <b>roomsAvailable</b>, <b>roomsSold</b>, <b>roomRevenue</b>, tùy chọn <b>source</b>. Các kỳ trùng khóa <b>(hotel_id, report_month)</b> sẽ được tự động cập nhật (Upsert).
        </p>

        <label className="import-source">
          Nguồn mặc định nếu file không ghi cột source
          <input value={defaultSource} onChange={(e) => setDefaultSource(e.target.value)} maxLength={200} />
        </label>

        {fileError && <div className="auth-error" role="alert">{fileError}</div>}
        {parsed?.missingHeaders.length > 0 && (
          <div className="auth-error" role="alert">
            File thiếu các cột bắt buộc: {parsed.missingHeaders.join(', ')}.
          </div>
        )}
        {doneCount !== null && (
          <div className="import-success">
            Đã nạp thành công <b>{doneCount}</b> bản ghi vào bảng <code>hotel_monthly_performance</code>.
          </div>
        )}

        {parsed && !parsed.missingHeaders.length && (
          <>
            <div className="import-summary">
              <button type="button" className={filter === 'insert' ? 'active' : ''} onClick={() => setFilter('insert')}>
                <CheckCircle2 size={18} />
                <div><b>{insertCount}</b><br />Thêm mới</div>
              </button>
              <button type="button" className={filter === 'update' ? 'active' : ''} onClick={() => setFilter('update')}>
                <AlertTriangle size={18} />
                <div><b>{updateCount}</b><br />Cập nhật (Upsert)</div>
              </button>
              <button type="button" className={filter === 'invalid' ? 'active' : ''} onClick={() => setFilter('invalid')}>
                <XCircle size={18} />
                <div><b>{invalidCount}</b><br />Lỗi ràng buộc</div>
              </button>
              <button type="button" className={filter === 'all' ? 'active' : ''} onClick={() => setFilter('all')}>
                <FileSpreadsheet size={18} />
                <div><b>{validCount + invalidCount}</b><br />Tổng số dòng</div>
              </button>
            </div>

            <div className="table-wrap import-table">
              <table>
                <thead>
                  <tr>
                    <th>DÒNG</th>
                    <th>TRẠNG THÁI</th>
                    <th>KHÁCH SẠN</th>
                    <th>THÁNG</th>
                    <th>KHẢ DỤNG</th>
                    <th>ĐÃ BÁN</th>
                    <th>CÔNG SUẤT</th>
                    <th>REVPAR</th>
                    <th>GHI CHÚ</th>
                  </tr>
                </thead>
                <tbody>
                  {combinedRows.slice(0, 100).map((row) => (
                    <tr key={`${row.status}-${row.rowNumber}`} className={`import-row ${row.status === 'invalid' ? 'invalid' : 'valid'}`}>
                      <td>{row.rowNumber}</td>
                      <td>
                        {row.status === 'insert' && <span className="import-badge valid">Thêm mới</span>}
                        {row.status === 'update' && <span className="import-badge valid warning">Cập nhật</span>}
                        {row.status === 'invalid' && <span className="import-badge invalid">Lỗi</span>}
                      </td>
                      <td><b>{row.hotelName || row.raw?.hotel || '—'}</b></td>
                      <td>{row.payload?.report_month || row.raw?.reportMonth || '—'}</td>
                      <td>{row.payload ? money(row.payload.rooms_available) : (row.raw?.roomsAvailable || '—')}</td>
                      <td>{row.payload ? money(row.payload.rooms_sold) : (row.raw?.roomsSold || '—')}</td>
                      <td>{row.kpis ? `${row.kpis.occupancyPct.toFixed(1)}%` : '—'}</td>
                      <td>{row.kpis ? `${money(row.kpis.revpar)} ₫` : '—'}</td>
                      <td className="import-messages">
                        {row.errors?.length ? row.errors.join('; ') : (row.isUpdate ? 'Ghi đè bản ghi cùng kỳ' : 'Sẵn sàng nạp')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        <div className="modal-actions">
          <button type="button" className="button button-outline" onClick={onClose}>Đóng</button>
          <button
            type="button"
            className="button button-primary"
            disabled={importing || validCount === 0}
            onClick={handleUpsert}
          >
            {importing ? 'Đang nạp...' : `Nạp ${validCount} bản ghi hợp lệ`}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function PerformanceDataPanel({
  notify,
  showEditor = false,
  editingRecord = null,
  onEdit,
  onCloseEditor,
  showImport = false,
  onCloseImport,
}) {
  const { hotels, performanceRecords, source, refresh } = useHotelData();
  const { role } = useAuth();
  const [query, setQuery] = useState('');
  const [monthFilter, setMonthFilter] = useState('Tất cả');
  const [cityFilter, setCityFilter] = useState('Tất cả');
  const [page, setPage] = useState(1);

  const health = useMemo(
    () => buildPerformanceHealthSummary(performanceRecords, hotels),
    [performanceRecords, hotels],
  );

  const monthOptions = useMemo(() => {
    const months = [...new Set(performanceRecords.map((row) => row.month).filter(Boolean))].sort().reverse();
    return ['Tất cả', ...months];
  }, [performanceRecords]);

  const cityOptions = useMemo(() => {
    const cities = [...new Set(performanceRecords.map((row) => row.city).filter(Boolean))].sort();
    return ['Tất cả', ...cities];
  }, [performanceRecords]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return performanceRecords
      .filter((row) => {
        if (monthFilter !== 'Tất cả' && row.month !== monthFilter) return false;
        if (cityFilter !== 'Tất cả' && row.city !== cityFilter) return false;
        if (!needle) return true;
        return (
          (row.hotel || '').toLowerCase().includes(needle)
          || (row.city || '').toLowerCase().includes(needle)
          || (row.source || '').toLowerCase().includes(needle)
          || (row.month || '').toLowerCase().includes(needle)
        );
      })
      .map((row) => ({ ...row, kpis: computeRowKpis(row) }))
      .sort((a, b) => (b.month || '').localeCompare(a.month || '') || (a.hotel || '').localeCompare(b.hotel || ''));
  }, [performanceRecords, monthFilter, cityFilter, query]);

  const pageRows = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const filteredRevenue = filtered.reduce((sum, row) => sum + (Number(row.roomRevenue) || 0), 0);

  const handleExport = () => {
    if (!filtered.length) {
      notify('Không có dữ liệu vận hành để xuất.', 'error');
      return;
    }
    exportPerformanceRowsCsv(filtered, 'hotel-bi-hieu-qua-van-hanh-thang.csv');
    notify(`Đã xuất ${filtered.length} bản ghi vận hành tháng.`);
  };

  const removePerformance = async (row) => {
    if (!window.confirm(`Xóa dữ liệu vận hành tháng ${formatMonthLabel(row.month)} của ${row.hotel}?`)) return;
    try {
      const { error } = await supabase
        .from('hotel_monthly_performance')
        .delete()
        .eq('id', row.id)
        .select('id')
        .single();
      if (error) throw error;
      refresh();
      notify('Đã xóa bản ghi hiệu quả vận hành.');
    } catch (err) {
      notify(err.message || 'Không thể xóa bản ghi vận hành.', 'error');
    }
  };

  return (
    <>
      <div className="data-stats">
        <div className="metric-card">
          <span>Bản ghi vận hành tháng</span>
          <b>{money(health.totalRecords)}</b>
          <small>Bảng hotel_monthly_performance</small>
        </div>
        <div className="metric-card">
          <span>Độ phủ khách sạn</span>
          <b>{health.coveredHotels} / {health.totalHotels}</b>
          <small>Khách sạn đã có dữ liệu tháng</small>
        </div>
        <div className="metric-card">
          <span>Chất lượng &amp; Thiếu kỳ</span>
          <b>{health.duplicatePeriods + health.invalidRows} lỗi · {health.monthGaps} thiếu</b>
          <small>{health.duplicatePeriods} trùng khóa · {health.invalidRows} sai ràng buộc</small>
        </div>
        <div className="metric-card">
          <span>Công suất &amp; RevPAR TB</span>
          <b>{health.avgOccupancy.toFixed(1)}%</b>
          <small>RevPAR TB: {money(health.avgRevpar)} ₫</small>
        </div>
      </div>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Kho dữ liệu hiệu quả vận hành</h2>
            <p>{filtered.length} bản ghi phù hợp · Tổng doanh thu lọc: {money(filteredRevenue)} ₫</p>
          </div>
          <div className="data-actions">
            <select
              className="filter-input"
              aria-label="Lọc theo tháng báo cáo"
              value={monthFilter}
              onChange={(event) => { setMonthFilter(event.target.value); setPage(1); }}
            >
              {monthOptions.map((item) => (
                <option key={item} value={item}>
                  {item === 'Tất cả' ? 'Mọi tháng' : formatMonthLabel(item)}
                </option>
              ))}
            </select>
            <select
              className="filter-input"
              aria-label="Lọc theo thành phố"
              value={cityFilter}
              onChange={(event) => { setCityFilter(event.target.value); setPage(1); }}
            >
              {cityOptions.map((item) => (
                <option key={item} value={item}>
                  {item === 'Tất cả' ? 'Mọi thành phố' : item}
                </option>
              ))}
            </select>
            <label className="table-search">
              <Search size={14} />
              <input
                value={query}
                onChange={(event) => { setQuery(event.target.value); setPage(1); }}
                placeholder="Tìm khách sạn, thành phố..."
              />
            </label>
            <button type="button" className="button button-outline" onClick={handleExport} disabled={!filtered.length}>
              <Download size={15} />Export CSV
            </button>
          </div>
        </div>

        {source !== 'unconfigured' && (
          <div className="read-only-note">
            {role === 'admin'
              ? 'Bạn đang quản lý dữ liệu vận hành tháng (hotel_monthly_performance) với quyền admin. Các chỉ số Công suất, ADR và RevPAR được tính tự động từ dữ liệu gốc.'
              : 'Tài khoản user chỉ xem; chỉ admin được thêm, sửa, xóa hoặc nhập dữ liệu vận hành tháng.'}
          </div>
        )}

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>KHÁCH SẠN</th>
                <th>THÀNH PHỐ</th>
                <th>THÁNG</th>
                <th>PHÒNG KHẢ DỤNG</th>
                <th>PHÒNG ĐÃ BÁN</th>
                <th>CÔNG SUẤT</th>
                <th>ADR</th>
                <th>REVPAR</th>
                <th>DOANH THU</th>
                <th>NGUỒN</th>
                {role === 'admin' && <th>THAO TÁC</th>}
              </tr>
            </thead>
            <tbody>
              {pageRows.map((row) => (
                <tr key={row.id}>
                  <td><b>{row.hotel}</b></td>
                  <td>{row.city}</td>
                  <td>{formatMonthLabel(row.month)}</td>
                  <td>{money(row.roomsAvailable)}</td>
                  <td>{money(row.roomsSold)}</td>
                  <td>{row.kpis.occupancyPct.toFixed(1)}%</td>
                  <td className="money-cell">{money(row.kpis.adr)} ₫</td>
                  <td className="money-cell">{money(row.kpis.revpar)} ₫</td>
                  <td className="money-cell">{money(row.roomRevenue)} ₫</td>
                  <td><span className="source-tag">{row.source || '—'}</span></td>
                  {role === 'admin' && (
                    <td>
                      <div className="row-actions">
                        <button
                          type="button"
                          aria-label={`Sửa vận hành ${row.hotel} ${formatMonthLabel(row.month)}`}
                          onClick={() => onEdit?.(row)}
                        >
                          <Pencil size={13} />
                        </button>
                        <button
                          type="button"
                          className="delete-action"
                          aria-label={`Xóa vận hành ${row.hotel} ${formatMonthLabel(row.month)}`}
                          onClick={() => removePerformance(row)}
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          {pageRows.length === 0 && (
            <div className="empty-data">Chưa có dữ liệu hiệu quả vận hành phù hợp.</div>
          )}
        </div>

        <TablePagination page={page} total={filtered.length} onChange={setPage} />
      </section>

      {showEditor && (
        <PerformanceEditorModal
          record={editingRecord}
          hotels={hotels}
          existingRecords={performanceRecords}
          onClose={onCloseEditor}
          onSaved={refresh}
          notify={notify}
        />
      )}

      {showImport && (
        <PerformanceImportModal
          hotels={hotels}
          existingRecords={performanceRecords}
          onClose={onCloseImport}
          onImported={refresh}
          notify={notify}
        />
      )}
    </>
  );
}
