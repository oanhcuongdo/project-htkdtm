// Hộp thoại "Nhập từ file": tải CSV/Excel -> kiểm tra, làm sạch -> xem trước -> nạp vào Supabase.
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
import React, { useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle2, Download, FileSpreadsheet, Sparkles, Upload, XCircle } from 'lucide-react';
import { supabase } from '../services/supabase';
import {
  MAX_ROWS,
  buildReportCsv,
  buildTemplateCsv,
  parseCsv,
  tableToRows,
  validateRows,
} from '../services/priceImport';
import AiPriceCapture from './AiPriceCapture';
import './priceImport.css';

const PAGE_SIZE = 50;
const INSERT_CHUNK = 200;
const METHOD_LABELS = {
  file: 'Nhập từ file',
  ai_image: 'AI đọc ảnh chụp màn hình',
  ai_text: 'AI đọc văn bản',
  rule: 'Quy tắc (không dùng AI)',
};
const FILTERS = [
  ['all', 'Tất cả'],
  ['valid', 'Hợp lệ'],
  ['warning', 'Có cảnh báo'],
  ['invalid', 'Lỗi'],
  ['duplicate', 'Trùng'],
];

function download(content, filename) {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

async function readTable(file) {
  const name = file.name.toLowerCase();
  if (name.endsWith('.csv') || name.endsWith('.txt')) return parseCsv(await file.text());
  if (name.endsWith('.xlsx')) {
    const { default: readXlsxFile } = await import('read-excel-file/browser');
    const sheets = await readXlsxFile(file);
    // Ưu tiên sheet có tên chứa "price" (mẫu thu thập), nếu không lấy sheet đầu tiên
    const sheet = sheets.find((s) => /price|gia/i.test(s.sheet)) || sheets[0];
    return sheet ? sheet.data : [];
  }
  throw new Error('Chỉ hỗ trợ file .xlsx hoặc .csv');
}

export default function PriceImportDialog({ hotels, existing, onClose, onImported, notify }) {
  const [mode, setMode] = useState('file'); // 'file' | 'ai'
  const [method, setMethod] = useState('file');
  const [extractInfo, setExtractInfo] = useState(null); // { seconds, warnings }
  const [fileName, setFileName] = useState('');
  const [defaultSource, setDefaultSource] = useState('Thu thập thủ công');
  const [parsed, setParsed] = useState(null); // { rows, missing, unknown }
  const [fileError, setFileError] = useState('');
  const [reading, setReading] = useState(false);
  const [filter, setFilter] = useState('all');
  const [page, setPage] = useState(1);
  const [importing, setImporting] = useState(false);
  const [progress, setProgress] = useState(0);
  const [done, setDone] = useState(null);

  const checked = useMemo(
    () => (parsed && !parsed.missing.length ? validateRows(parsed.rows, { hotels, existing, defaultSource }) : null),
    [parsed, hotels, existing, defaultSource],
  );

  const visible = useMemo(() => {
    if (!checked) return [];
    return checked.results.filter((r) => filter === 'all'
      || (filter === 'warning' ? r.status === 'valid' && r.warnings.length : r.status === filter));
  }, [checked, filter]);
  const pageRows = visible.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const pages = Math.max(1, Math.ceil(visible.length / PAGE_SIZE));

  function resetResult() {
    setParsed(null);
    setDone(null);
    setFileError('');
    setExtractInfo(null);
    setFilter('all');
    setPage(1);
  }

  function switchMode(next) {
    if (importing || next === mode) return;
    resetResult();
    setFileName('');
    setMode(next);
  }

  function handleExtracted({ rows, label, method: usedMethod, seconds, warnings }) {
    resetResult();
    setMethod(usedMethod);
    setFileName(label);
    setExtractInfo({ seconds, warnings });
    setParsed({ rows, missing: [], unknown: [] });
  }

  async function handleFile(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setMethod('file');
    setExtractInfo(null);
    setFileName(file.name);
    setFileError('');
    setParsed(null);
    setDone(null);
    setFilter('all');
    setPage(1);
    setReading(true);
    try {
      const table = await readTable(file);
      const result = tableToRows(table);
      if (!result.rows.length && !result.missing.length) throw new Error('File không có dòng dữ liệu nào.');
      if (result.missing.length) setFileError(`File thiếu cột bắt buộc: ${result.missing.join(', ')}. Tải file mẫu để xem đúng tên cột.`);
      setParsed(result);
    } catch (error) {
      setFileError(error.message || 'Không đọc được file.');
    } finally {
      setReading(false);
    }
  }

  async function handleImport() {
    const valid = checked.results.filter((r) => r.status === 'valid');
    if (!valid.length) return;
    if (!window.confirm(`Nạp ${valid.length} dòng hợp lệ vào hệ thống?`)) return;
    setImporting(true);
    setProgress(0);
    let inserted = 0;
    let failure = null;
    for (let i = 0; i < valid.length; i += INSERT_CHUNK) {
      const chunk = valid.slice(i, i + INSERT_CHUNK).map((r) => {
        const payload = { ...r.payload };
        if (!payload.captured_at) delete payload.captured_at; // để database dùng now()
        return payload;
      });
      // eslint-disable-next-line no-await-in-loop
      const { error } = await supabase.from('room_price_snapshots').insert(chunk);
      if (error) { failure = error; break; }
      inserted += chunk.length;
      setProgress(inserted);
    }

    const { summary } = checked;
    const status = failure ? (inserted ? 'partial' : 'failed') : 'succeeded';
    // Ghi nhật ký vào data_import_logs nếu bảng đã được tạo (data_integrity.sql); lỗi ghi log không chặn việc nạp
    try {
      const { data: auth } = await supabase.auth.getUser();
      await supabase.from('data_import_logs').insert({
        job_name: method === 'file' ? 'web_price_import' : `web_price_capture_${method}`,
        target_table: 'room_price_snapshots',
        source_file: fileName,
        total_rows: summary.total,
        inserted_rows: inserted,
        duplicate_rows: summary.duplicate,
        invalid_rows: summary.invalid,
        status,
        details: { method, default_source: defaultSource, warnings: summary.warnings, error: failure?.message || null },
        executed_by: auth?.user?.id || null,
      });
    } catch { /* bảng nhật ký chưa có: bỏ qua */ }

    setImporting(false);
    setDone({ inserted, failure });
    if (inserted) onImported();
    if (failure) notify(`Đã nạp ${inserted}/${valid.length} dòng. Lỗi: ${failure.message}`, 'error');
    else notify(`Đã nạp ${inserted} snapshot giá (${METHOD_LABELS[method]}).`);
  }

  const summary = checked?.summary;
  const sampleHotel = hotels[0]?.name;

  return <div className="modal-backdrop" role="presentation">
    <div className="modal-card import-dialog" role="dialog" aria-modal="true" aria-labelledby="price-import-title">
      <div className="modal-title">
        <div><small>THU THẬP & TIỀN XỬ LÝ DỮ LIỆU</small><h2 id="price-import-title">Nhập & kiểm tra giá phòng</h2></div>
        <button type="button" className="icon-button" aria-label="Đóng" onClick={onClose} disabled={importing}>×</button>
      </div>

      <div className="import-mode" role="tablist">
        <button type="button" role="tab" aria-selected={mode === 'file'} className={mode === 'file' ? 'active' : ''} onClick={() => switchMode('file')} disabled={importing}><FileSpreadsheet size={15} />Từ file Excel / CSV</button>
        <button type="button" role="tab" aria-selected={mode === 'ai'} className={mode === 'ai' ? 'active' : ''} onClick={() => switchMode('ai')} disabled={importing}><Sparkles size={15} />Từ ảnh hoặc văn bản (AI)</button>
      </div>

      <ol className="import-steps">
        <li className={parsed ? 'done' : 'current'}>{mode === 'file' ? 'Tải file' : 'Trích xuất'}</li>
        <li className={checked ? 'done' : ''}>Kiểm tra & làm sạch</li>
        <li className={checked && !done ? 'current' : done ? 'done' : ''}>Xem trước</li>
        <li className={done ? 'done' : ''}>Nạp vào hệ thống</li>
      </ol>

      {mode === 'ai' && <AiPriceCapture hotels={hotels} disabled={importing || Boolean(done)} onExtracted={handleExtracted} onReset={() => { resetResult(); setFileName(''); }} />}

      {mode === 'file' && <><div className="import-upload">
        <label className="button button-primary upload-button">
          <Upload size={15} />{reading ? 'Đang đọc...' : 'Chọn file .xlsx / .csv'}
          <input type="file" accept=".xlsx,.csv,.txt" onChange={handleFile} disabled={reading || importing} />
        </label>
        <button type="button" className="button button-outline" onClick={() => download(buildTemplateCsv(sampleHotel), 'mau_nhap_gia_phong.csv')}>
          <Download size={15} />Tải file mẫu
        </button>
        {fileName && <span className="import-file"><FileSpreadsheet size={14} />{fileName}</span>}
      </div>
      <p className="import-hint">
        Cột bắt buộc: <b>hotel</b>, <b>roomType</b>, <b>price</b>. Tùy chọn: taxFee (cộng vào giá), stayDate, observedDate, channel, url.
        Chấp nhận tên cột tiếng Việt, giá dạng "7.500.000 đ", ngày dạng 13/12/2026. Tối đa {MAX_ROWS.toLocaleString('vi-VN')} dòng.
      </p>
      <label className="import-source">Nguồn mặc định (cho dòng để trống cột channel)
        <input value={defaultSource} maxLength={200} onChange={(e) => setDefaultSource(e.target.value)} disabled={importing} />
      </label></>}

      {fileError && <div className="auth-error" role="alert">{fileError}</div>}
      {parsed?.unknown?.length > 0 && !fileError && <div className="import-note">Bỏ qua các cột không dùng: {parsed.unknown.join(', ')}</div>}

      {summary && <>
        {extractInfo && <div className="import-extract-info">
          <Sparkles size={14} /><span><b>{METHOD_LABELS[method]}</b> trích được <b>{parsed.rows.length}</b> dòng trong {extractInfo.seconds.toLocaleString('vi-VN', { maximumFractionDigits: 1 })} giây. Hãy đối chiếu với trang gốc trước khi nạp.</span>
          {extractInfo.warnings.map((w) => <div key={w} className="import-extract-warning">{w}</div>)}
        </div>}
        <div className="import-summary">
          <button type="button" className={filter === 'valid' ? 'active' : ''} onClick={() => { setFilter('valid'); setPage(1); }}><CheckCircle2 size={15} /><b>{summary.valid}</b>hợp lệ</button>
          <button type="button" className={filter === 'warning' ? 'active' : ''} onClick={() => { setFilter('warning'); setPage(1); }}><AlertTriangle size={15} /><b>{summary.warnings}</b>cảnh báo</button>
          <button type="button" className={filter === 'invalid' ? 'active' : ''} onClick={() => { setFilter('invalid'); setPage(1); }}><XCircle size={15} /><b>{summary.invalid}</b>lỗi</button>
          <button type="button" className={filter === 'duplicate' ? 'active' : ''} onClick={() => { setFilter('duplicate'); setPage(1); }}><XCircle size={15} /><b>{summary.duplicate}</b>trùng</button>
        </div>
        {summary.skipped > 0 && <div className="import-note">Bỏ qua {summary.skipped} dòng chưa điền loại phòng và giá.</div>}
        {summary.truncated && <div className="import-note">Chỉ kiểm tra {summary.checked.toLocaleString('vi-VN')} dòng đầu (tối đa {MAX_ROWS.toLocaleString('vi-VN')}).</div>}

        <div className="import-filter">
          {FILTERS.map(([key, label]) => <button type="button" key={key} className={filter === key ? 'active' : ''} onClick={() => { setFilter(key); setPage(1); }}>{label}</button>)}
          <span>{visible.length} dòng</span>
        </div>
        <div className="table-wrap import-table"><table>
          <thead><tr><th>DÒNG</th><th>TRẠNG THÁI</th><th>KHÁCH SẠN</th><th>LOẠI PHÒNG</th><th>GIÁ ĐÃ CHUẨN HÓA</th><th>NGÀY LƯU TRÚ</th><th>NGUỒN</th><th>GHI CHÚ</th></tr></thead>
          <tbody>{pageRows.map((r) => <tr key={r.rowNumber} className={`import-row ${r.status}`}>
            <td>{r.rowNumber}</td>
            <td><span className={`import-badge ${r.status}${r.status === 'valid' && r.warnings.length ? ' warning' : ''}`}>{r.status === 'valid' ? (r.warnings.length ? 'Cảnh báo' : 'Hợp lệ') : r.status === 'duplicate' ? 'Trùng' : 'Lỗi'}</span></td>
            <td><b>{r.hotelName || '—'}</b></td>
            <td>{r.input.roomType || '—'}</td>
            <td className="money-cell">{r.payload ? `${r.payload.price.toLocaleString('vi-VN')} ₫` : r.input.price || '—'}</td>
            <td>{r.payload?.stay_date || r.input.stayDate || '—'}</td>
            <td>{r.input.source || '—'}</td>
            <td className="import-messages">{[...r.errors, ...r.warnings].map((m) => <div key={m}>{m}</div>)}{(r.notes || []).map((m) => <div key={m} className="import-info">{m}</div>)}</td>
          </tr>)}</tbody>
        </table>{!pageRows.length && <div className="empty-state">Không có dòng nào.</div>}</div>
        {pages > 1 && <div className="import-pager">
          <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}>‹</button>
          <span>Trang {page}/{pages}</span>
          <button type="button" disabled={page === pages} onClick={() => setPage(page + 1)}>›</button>
        </div>}
      </>}

      {done && <div className={done.failure ? 'auth-error' : 'import-success'}>
        {done.failure ? `Đã nạp ${done.inserted} dòng trước khi gặp lỗi: ${done.failure.message}` : `Đã nạp ${done.inserted} dòng. Dashboard đã được làm mới.`}
      </div>}

      <div className="modal-actions">
        {checked && <button type="button" className="button button-outline" onClick={() => download(buildReportCsv(checked.results), `bao_cao_kiem_tra_${(fileName.replace(/\.[^.]+$/, '') || 'du_lieu').replace(/[^\p{L}\p{N}_-]+/gu, '_')}.csv`)}>
          <Download size={15} />Tải báo cáo kiểm tra
        </button>}
        <button type="button" className="button button-outline" onClick={onClose} disabled={importing}>{done ? 'Đóng' : 'Hủy'}</button>
        <button type="button" className="button button-primary" onClick={handleImport} disabled={!summary?.valid || importing || !!done}>
          {importing ? `Đang nạp ${progress}/${summary.valid}...` : `Nạp ${summary?.valid || 0} dòng hợp lệ`}
        </button>
      </div>
    </div>
  </div>;
}
