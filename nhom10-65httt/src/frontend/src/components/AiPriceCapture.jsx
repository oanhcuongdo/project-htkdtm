// Thu thập giá bằng AI: dán ảnh chụp màn hình / văn bản trang đặt phòng -> trích xuất thành các dòng giá.
// Kết quả được chuyển cho PriceImportDialog để kiểm tra, xem trước và nạp như nhập từ file.
// Người phụ trách: Trịnh Thị Vân – thu thập và tiền xử lý dữ liệu.
import React, { useEffect, useRef, useState } from 'react';
import { Clipboard, FileText, Image as ImageIcon, Sparkles, Wand2, X } from 'lucide-react';
import { prepareImage, requestAiExtraction } from '../services/aiPriceExtraction';
import { extractPricesFromText } from '../services/priceTextExtraction';
import { matchHotel, buildHotelIndex } from '../services/priceImport';

const CHANNELS = ['Booking', 'Agoda', 'Traveloka', 'Trip.com', 'Expedia', 'Website khách sạn'];

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export default function AiPriceCapture({ hotels, disabled, onExtracted }) {
  const [inputKind, setInputKind] = useState('image');
  const [image, setImage] = useState(null); // { base64, mimeType, preview, name }
  const [text, setText] = useState('');
  const [hotel, setHotel] = useState('');
  const [channel, setChannel] = useState('Booking');
  const [stayDate, setStayDate] = useState('');
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const dropRef = useRef(null);

  async function takeImage(file, name) {
    setError('');
    try {
      const prepared = await prepareImage(file);
      setImage({ ...prepared, name: name || file.name || 'ảnh dán từ clipboard' });
    } catch (err) {
      setError(err.message);
    }
  }

  // Dán ảnh bằng Ctrl + V khi đang ở chế độ ảnh
  useEffect(() => {
    if (inputKind !== 'image' || disabled) return undefined;
    const onPaste = (event) => {
      const item = [...(event.clipboardData?.items || [])].find((entry) => entry.type.startsWith('image/'));
      if (!item) return;
      event.preventDefault();
      takeImage(item.getAsFile(), 'ảnh dán từ clipboard');
    };
    window.addEventListener('paste', onPaste);
    return () => window.removeEventListener('paste', onPaste);
  }, [inputKind, disabled]);

  function finish(result, method, startedAt) {
    const index = buildHotelIndex(hotels);
    // Ưu tiên khách sạn người dùng chọn; nếu trống, dùng tên AI đọc được trên trang (khớp với danh mục)
    const detected = result.hotel ? matchHotel(result.hotel, index) : null;
    const hotelName = hotel.trim() || detected?.hotel?.name || detected?.suggestion?.name || result.hotel || '';
    const observedDate = todayIso();
    const rows = result.rows.map((row, i) => ({
      rowNumber: i + 1,
      hotel: hotelName,
      roomType: row.roomType,
      price: row.price,
      taxFee: row.taxFee,
      currency: row.currency,
      stayDate,
      observedDate,
      source: channel,
      sourceUrl: url.trim(),
      extraWarnings: row.warnings || [],
      notes: [
        ...(row.cancellation ? [`Điều kiện hủy: ${row.cancellation}`] : []),
        ...(row.breakfast ? ['Gồm bữa sáng'] : []),
      ],
    }));
    const label = method === 'rule'
      ? 'văn bản (quy tắc)'
      : `${inputKind === 'image' ? image.name : 'văn bản'} (AI)`;
    onExtracted({
      rows,
      label,
      method,
      seconds: (performance.now() - startedAt) / 1000,
      warnings: [
        ...result.warnings,
        ...(!hotel.trim() && result.hotel ? [`AI đọc được tên khách sạn trên trang: "${result.hotel}"`] : []),
        ...(!hotelName ? ['Chưa xác định được khách sạn. Hãy chọn khách sạn rồi trích xuất lại.'] : []),
      ],
    });
  }

  async function runAi() {
    setBusy('ai');
    setError('');
    const startedAt = performance.now();
    try {
      const result = await requestAiExtraction(inputKind === 'image'
        ? { image: image.base64, mimeType: image.mimeType, hotel, channel, stayDate }
        : { text, hotel, channel, stayDate });
      if (!result.rows.length) throw new Error(result.warnings[0] || 'AI không tìm thấy giá phòng nào trong đầu vào.');
      finish(result, inputKind === 'image' ? 'ai_image' : 'ai_text', startedAt);
    } catch (err) {
      setError(err.message || 'Không trích xuất được dữ liệu.');
    } finally {
      setBusy('');
    }
  }

  function runRules() {
    const startedAt = performance.now();
    const result = extractPricesFromText(text);
    if (!result.rows.length) {
      setError(result.warnings[0]);
      return;
    }
    setError('');
    finish({ hotel: '', ...result }, 'rule', startedAt);
  }

  const ready = inputKind === 'image' ? Boolean(image) : text.trim().length > 0;

  return <div className="ai-capture">
    <div className="ai-capture-kind">
      <button type="button" className={inputKind === 'image' ? 'active' : ''} onClick={() => setInputKind('image')} disabled={disabled}><ImageIcon size={14} />Ảnh chụp màn hình</button>
      <button type="button" className={inputKind === 'text' ? 'active' : ''} onClick={() => setInputKind('text')} disabled={disabled}><FileText size={14} />Văn bản sao chép</button>
    </div>

    {inputKind === 'image'
      ? <div ref={dropRef} className={`ai-drop${image ? ' has-image' : ''}`}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); const file = e.dataTransfer.files?.[0]; if (file) takeImage(file); }}>
        {image
          ? <>
            <img src={image.preview} alt="Ảnh bảng giá đã chọn" />
            <div className="ai-drop-meta"><b>{image.name}</b><span>{image.width}×{image.height}px</span>
              <button type="button" className="icon-button" aria-label="Bỏ ảnh" onClick={() => setImage(null)} disabled={disabled}><X size={14} /></button>
            </div>
          </>
          : <div className="ai-drop-empty">
            <Clipboard size={22} />
            <b>Nhấn Ctrl + V để dán ảnh chụp bảng giá</b>
            <span>hoặc kéo thả ảnh vào đây, hoặc
              <label className="ai-link">chọn ảnh<input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) takeImage(f); }} disabled={disabled} /></label>
            </span>
            <small>Mẹo: chụp riêng phần bảng "Phòng trống" (Windows + Shift + S) để AI đọc chính xác hơn.</small>
          </div>}
      </div>
      : <textarea className="ai-text" value={text} onChange={(e) => setText(e.target.value)} maxLength={20000} disabled={disabled}
        placeholder={'Bôi đen bảng phòng trên trang đặt phòng, Ctrl + C rồi dán vào đây.\nVí dụ:\nPhòng Deluxe Giường Đôi\nVND 2.500.000\n+VND 300.000 thuế và phí\nMiễn phí hủy trước 18/12'} />}

    <div className="ai-context">
      <label>Khách sạn
        <input list="ai-hotel-options" value={hotel} onChange={(e) => setHotel(e.target.value)} placeholder="Để trống: AI tự đọc trên trang" disabled={disabled} />
        <datalist id="ai-hotel-options">{hotels.map((h) => <option key={h.id} value={h.name} />)}</datalist>
      </label>
      <label>Kênh
        <select value={channel} onChange={(e) => setChannel(e.target.value)} disabled={disabled}>{CHANNELS.map((c) => <option key={c}>{c}</option>)}</select>
      </label>
      <label>Ngày nhận phòng
        <input type="date" value={stayDate} onChange={(e) => setStayDate(e.target.value)} disabled={disabled} />
      </label>
      <label>Link trang đã xem
        <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.booking.com/..." disabled={disabled} />
      </label>
    </div>

    {error && <div className="auth-error" role="alert">{error}</div>}

    <div className="ai-capture-actions">
      <button type="button" className="button button-primary" onClick={runAi} disabled={!ready || disabled || Boolean(busy)}>
        <Sparkles size={15} />{busy === 'ai' ? 'AI đang đọc...' : 'Trích xuất bằng AI'}
      </button>
      {inputKind === 'text' && <button type="button" className="button button-outline" onClick={runRules} disabled={!ready || disabled || Boolean(busy)} title="Phương pháp đối chứng không dùng AI">
        <Wand2 size={15} />Trích xuất bằng quy tắc
      </button>}
      <span className="ai-capture-note">AI chỉ đọc những gì bạn đã xem trên trang; mọi dòng vẫn được kiểm tra trước khi nạp.</span>
    </div>
  </div>;
}
