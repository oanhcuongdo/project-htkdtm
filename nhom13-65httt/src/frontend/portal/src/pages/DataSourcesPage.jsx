import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BellRing,
  Building2,
  CheckCircle2,
  Cpu,
  FileSpreadsheet,
  Image as ImageIcon,
  KeyRound,
  Mail,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  UploadCloud,
  Webhook,
} from 'lucide-react'
import api from '../api/client'
import BrokenLine from '../components/brand/BrokenLine'

export default function DataSourcesPage() {
  const [sources, setSources] = useState([])
  const [uploadResult, setUploadResult] = useState(null)
  const [ocrResult, setOcrResult] = useState(null)
  const [aiStatus, setAiStatus] = useState(null)
  const [busy, setBusy] = useState('')

  // Form cấu hình SePay Open Banking API
  const [sepayToken, setSepayToken] = useState('')
  const [sepayTokenMasked, setSepayTokenMasked] = useState('')
  const [sepayHasToken, setSepayHasToken] = useState(false)
  const [sepayLastSync, setSepayLastSync] = useState(null)
  const [sepayAccountFilter, setSepayAccountFilter] = useState('')
  const [sepayWebhookSecret, setSepayWebhookSecret] = useState('')
  const [sepayWebhookEndpoint, setSepayWebhookEndpoint] = useState('')
  const [sepayGeneratedSecret, setSepayGeneratedSecret] = useState('')
  const [sepayEnabled, setSepayEnabled] = useState(true)
  const [sepaySyncResult, setSepaySyncResult] = useState(null)
  const [showWebhookBox, setShowWebhookBox] = useState(false)

  // Form cấu hình IMAP & Telegram
  const [imapEmail, setImapEmail] = useState('')
  const [imapPass, setImapPass] = useState('')
  const [imapEnabled, setImapEnabled] = useState(false)
  const [tgChatId, setTgChatId] = useState('')
  const [tgEnabled, setTgEnabled] = useState(false)
  const [tgTestResult, setTgTestResult] = useState(null)
  const [saveMsg, setSaveMsg] = useState('')

  const loadSources = async () => {
    try {
      const res = await api.get('/sources')
      const list = res.data.sources || []
      setSources(list)

      const sepay = list.find((s) => s.source_type === 'OPEN_BANKING_SEPAY')
      if (sepay) {
        setSepayEnabled(sepay.is_configured ? sepay.is_enabled : true)
        setSepayHasToken(Boolean(sepay.config_masked?.has_api_token))
        setSepayTokenMasked(sepay.config_masked?.sepay_api_token || '')
        setSepayLastSync(sepay.last_sync_at || null)
        setSepayAccountFilter(sepay.config_masked?.sepay_account_number || '')
        setSepayWebhookEndpoint(sepay.config_masked?.webhook_endpoint || '')
      }

      const imap = list.find((s) => s.source_type === 'EMAIL_IMAP')
      if (imap) {
        setImapEnabled(imap.is_enabled)
        setImapEmail(imap.config_masked?.imap_email || '')
      }

      const tg = list.find((s) => s.source_type === 'TELEGRAM_OCR')
      if (tg) {
        setTgEnabled(tg.is_enabled)
        setTgChatId(tg.config_masked?.telegram_chat_id || '')
      }
    } catch (err) {
      console.error(err)
    }
  }

  useEffect(() => {
    loadSources()
  }, [])

  const saveSePayConfig = async () => {
    const res = await api.post('/sources/configure', {
      source_type: 'OPEN_BANKING_SEPAY',
      is_enabled: sepayEnabled,
      sepay_api_token: sepayToken.trim() || undefined,
      sepay_account_number: sepayAccountFilter.trim(),
      sepay_webhook_secret: sepayWebhookSecret.trim() || undefined,
    })
    setSaveMsg(res.data.message)
    if (res.data.webhook_secret_once) {
      setSepayGeneratedSecret(res.data.webhook_secret_once)
    }
    if (res.data.webhook_endpoint) {
      setSepayWebhookEndpoint(res.data.webhook_endpoint)
    }
    setSepayToken('')
    setSepayWebhookSecret('')
    await loadSources()
    return res.data
  }

  const handleSaveSePay = async (e) => {
    e.preventDefault()
    if (!sepayToken.trim() && !sepayHasToken) {
      setSepaySyncResult({ error: 'Vui lòng dán API Token lấy từ SePay (Cấu hình Công ty -> API Access).' })
      return
    }
    setBusy('sepay-save')
    setSaveMsg('')
    setSepaySyncResult(null)
    try {
      await saveSePayConfig()
    } catch (err) {
      setSepaySyncResult({ error: err.response?.data?.detail || 'Lỗi lưu cấu hình SePay API.' })
    } finally {
      setBusy('')
    }
  }

  const handleSyncSePay = async () => {
    setBusy('sepay-sync')
    setSepaySyncResult(null)
    setSaveMsg('')
    try {
      // Nếu người dùng vừa dán token mới mà chưa bấm Lưu, tự động lưu mã hóa trước khi đồng bộ
      if (sepayToken.trim()) {
        await saveSePayConfig()
      }
      const res = await api.post('/sources/sepay/sync', {
        limit: 50,
        account_number: sepayAccountFilter.trim() || null,
      })
      setSepaySyncResult(res.data)
      loadSources()
    } catch (err) {
      setSepaySyncResult({
        error: err.response?.data?.detail || 'Không thể đồng bộ giao dịch từ SePay API.',
      })
    } finally {
      setBusy('')
    }
  }

  const handleStatementUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setBusy('upload')
    setUploadResult(null)
    try {
      const formData = new FormData()
      formData.append('file', file)
      const res = await api.post('/ingestion/upload-statement', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setUploadResult(res.data)
      loadSources()
    } catch (err) {
      setUploadResult({ error: err.response?.data?.detail || 'Lỗi tải lên file sao kê.' })
    } finally {
      setBusy('')
      e.target.value = ''
    }
  }

  const handleReceiptUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setBusy('ocr')
    setOcrResult(null)
    try {
      const formData = new FormData()
      formData.append('file', file)
      const res = await api.post('/ingestion/ingest-receipt-image', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setOcrResult(res.data)
      loadSources()
    } catch (err) {
      setOcrResult({ error: err.response?.data?.detail || 'Lỗi xử lý OCR biên lai.' })
    } finally {
      setBusy('')
      e.target.value = ''
    }
  }

  const handleSaveImap = async (e) => {
    e.preventDefault()
    setBusy('imap')
    setSaveMsg('')
    try {
      const res = await api.post('/sources/configure', {
        source_type: 'EMAIL_IMAP',
        is_enabled: imapEnabled,
        imap_email: imapEmail,
        imap_app_password: imapPass,
      })
      setSaveMsg(res.data.message)
      setImapPass('')
      loadSources()
    } catch (err) {
      setSaveMsg(err.response?.data?.detail || 'Lỗi lưu cấu hình Email.')
    } finally {
      setBusy('')
    }
  }

  const handleSaveTelegram = async (e) => {
    e.preventDefault()
    setBusy('tg')
    setSaveMsg('')
    setTgTestResult(null)
    try {
      const res = await api.post('/sources/configure', {
        source_type: 'TELEGRAM_OCR',
        is_enabled: tgEnabled,
        telegram_chat_id: tgChatId,
      })
      setSaveMsg(res.data.message)
      loadSources()
    } catch (err) {
      setSaveMsg(err.response?.data?.detail || 'Lỗi lưu cấu hình Telegram.')
    } finally {
      setBusy('')
    }
  }

  const handleTestTelegramAlert = async () => {
    setBusy('tg-test')
    setTgTestResult(null)
    try {
      // Nếu người dùng vừa điền Chat ID mới, tự động lưu & bật trước khi gửi tin nhắn kiểm thử
      if (tgChatId.trim()) {
        await api.post('/sources/configure', {
          source_type: 'TELEGRAM_OCR',
          is_enabled: true,
          telegram_chat_id: tgChatId.trim(),
        })
        setTgEnabled(true)
        loadSources()
      }
      const res = await api.post('/sources/telegram/test-alert')
      setTgTestResult({ ok: true, text: res.data.message })
    } catch (err) {
      setTgTestResult({
        ok: false,
        text: err.response?.data?.detail || 'Không thể gửi tin nhắn test Telegram.',
      })
    } finally {
      setBusy('')
    }
  }

  const handleRunAI = async () => {
    setBusy('ai')
    setAiStatus(null)
    try {
      const [anom, fc] = await Promise.all([
        api.post('/ai/detect-anomalies?persist=true'),
        api.post('/ai/forecast?horizon_days=30&persist=true'),
      ])
      setAiStatus({
        anomalies: anom.data.anomalies_detected,
        forecast_30d: fc.data.total_predicted_30d_expense,
        mape: fc.data.evaluation?.mape_pct,
      })
    } catch (err) {
      setAiStatus({ error: 'Không thể chạy cập nhật mô hình AI.' })
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="text-left">
          <p className="text-xs font-semibold uppercase tracking-widest text-estonia-blue mb-1">
            Thu thập dữ liệu không xâm phạm & Open Banking API
          </p>
          <h2 className="font-display font-bold text-2xl sm:text-3xl tracking-tight text-boulder-mustkivi">
            Trung tâm Kết nối Nguồn Ngân hàng
          </h2>
          <div className="mt-2 mb-2">
            <BrokenLine color="#0030DE" className="w-32 h-2.5" strokeWidth={2.5} />
          </div>
          <p className="text-sm text-boulder-majakivi">
            Kết nối trực tiếp Open Banking API (SePay) hoặc tải lên sao kê — dữ liệu tách biệt hoàn toàn theo tài khoản của bạn.
          </p>
        </div>
        <button
          onClick={handleRunAI}
          disabled={busy === 'ai'}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-60 text-white text-xs font-semibold transition-colors"
        >
          <Cpu className="w-4 h-4" />
          {busy === 'ai' ? 'Đang chạy AI...' : 'Cập nhật Bất thường & Dự báo 30 ngày AI'}
        </button>
      </div>

      {aiStatus && (
        <div className="p-4 rounded-limestone bg-estonia-parnu/60 border border-estonia-blue/30 text-xs text-boulder-mustkivi flex items-center gap-3">
          <CheckCircle2 className="w-4 h-4 text-estonia-blue shrink-0" />
          {aiStatus.error ? (
            <span>{aiStatus.error}</span>
          ) : (
            <span className="tabular-nums-vnd">
              Đã chạy xong AI: phát hiện <strong>{aiStatus.anomalies}</strong> giao dịch bất thường; dự báo 30 ngày tới{' '}
              <strong>{Number(aiStatus.forecast_30d || 0).toLocaleString('vi-VN')} VND</strong> (MAPE {aiStatus.mape}%).
            </span>
          )}
        </div>
      )}

      {saveMsg && (
        <div className="p-3.5 rounded-limestone bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 font-medium flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{saveMsg}</span>
        </div>
      )}

      {/* Thống kê trạng thái 4 kênh */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {sources.map((src) => (
          <div key={src.source_type} className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="font-mono text-[11px] font-bold text-estonia-blue truncate">{src.source_type}</span>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold shrink-0 ${
                  src.is_enabled ? 'bg-emerald-100 text-emerald-800' : 'bg-boulder-pahkla text-boulder-kabelikivi'
                }`}
              >
                {src.is_enabled ? 'Đang bật' : 'Chưa kích hoạt'}
              </span>
            </div>
            <h3 className="font-display text-sm font-semibold text-boulder-mustkivi">{src.display_name}</h3>
            <p className="text-xs text-boulder-kabelikivi mt-1">{src.description}</p>
            <div className="mt-3 pt-2.5 border-t border-boulder-pahkla text-xs text-boulder-majakivi tabular-nums-vnd">
              Đã nạp: <strong className="text-boulder-mustkivi">{src.transactions_ingested}</strong> giao dịch
            </div>
          </div>
        ))}
      </div>

      {/* Kênh nổi bật: Kết nối API Ngân hàng trực tiếp (SePay Open Banking) */}
      <div className="bg-boulder-ehakivi p-6 rounded-limestone border-2 border-estonia-blue/30 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl bg-estonia-blue text-white flex items-center justify-center shrink-0">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-display font-bold text-boulder-mustkivi text-base">
                  1. Kết nối API Ngân hàng trực tiếp (SePay Open Banking)
                </h3>
                <span className="px-2.5 py-0.5 rounded-full bg-estonia-parnu text-estonia-blue text-[11px] font-semibold">
                  Tự động đồng bộ mỗi 1 phút
                </span>
              </div>
              <p className="text-xs text-boulder-kabelikivi mt-0.5">
                Lấy giao dịch thật trực tiếp từ MB Bank, Vietcombank, BIDV, VietinBank, ACB, VPBank... Lưu API Token 1 lần duy nhất (mã hóa Fernet), hệ thống tự kéo giao dịch mới ngầm mỗi 1 phút — không cần nhập lại token.
              </p>
              {sepayHasToken && (
                <p className="text-[11px] text-emerald-700 font-medium mt-1">
                  ✓ Đã lưu API Token an toàn ({sepayTokenMasked || '••••••••'}) • Để trống ô Token và bấm “Đồng bộ ngay” nếu muốn kéo tức thì
                  {sepayLastSync ? ` • Đồng bộ gần nhất: ${new Date(sepayLastSync).toLocaleString('vi-VN')}` : ''}
                </p>
              )}
            </div>
          </div>

          <label className="inline-flex items-center gap-2 text-xs font-semibold text-boulder-majakivi cursor-pointer">
            <input
              type="checkbox"
              checked={sepayEnabled}
              onChange={(e) => setSepayEnabled(e.target.checked)}
              className="w-4 h-4 accent-estonia-blue"
            />
            Kích hoạt kênh SePay
          </label>
        </div>

        <form onSubmit={handleSaveSePay} className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-end">
          <div className="lg:col-span-5">
            <label className="block text-xs font-semibold text-boulder-mustkivi mb-1.5">
              SePay API Token{' '}
              {sepayHasToken && (
                <span className="font-mono font-normal text-emerald-700 ml-1">
                  (Đã lưu: {sepayTokenMasked || '••••••••'})
                </span>
              )}
            </label>
            <div className="relative">
              <KeyRound className="w-4 h-4 text-boulder-kabelikivi absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="password"
                value={sepayToken}
                onChange={(e) => setSepayToken(e.target.value)}
                placeholder={
                  sepayHasToken
                    ? 'Đã lưu token an toàn (để trống nếu giữ nguyên)'
                    : 'Dán API Token từ SePay -> Cấu hình Công ty -> API Access'
                }
                className="w-full pl-10 pr-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
              />
            </div>
          </div>

          <div className="lg:col-span-3">
            <label className="block text-xs font-semibold text-boulder-mustkivi mb-1.5">
              Lọc theo số TK (tùy chọn)
            </label>
            <input
              type="text"
              value={sepayAccountFilter}
              onChange={(e) => setSepayAccountFilter(e.target.value)}
              placeholder="Để trống = lấy tất cả TK"
              className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
            />
          </div>

          <div className="lg:col-span-4 flex flex-wrap gap-2.5">
            <button
              type="submit"
              disabled={busy === 'sepay-save' || busy === 'sepay-sync'}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-boulder-mustkivi hover:bg-boulder-majakivi disabled:opacity-60 text-white text-xs font-semibold transition-colors"
            >
              <Save className="w-3.5 h-3.5" />
              {busy === 'sepay-save' ? 'Đang lưu...' : 'Lưu API Token'}
            </button>

            <button
              type="button"
              onClick={handleSyncSePay}
              disabled={busy === 'sepay-sync' || busy === 'sepay-save' || (!sepayHasToken && !sepayToken.trim())}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-50 text-white text-xs font-semibold transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${busy === 'sepay-sync' ? 'animate-spin' : ''}`} />
              {busy === 'sepay-sync' ? 'Đang đồng bộ từ SePay...' : 'Đồng bộ giao dịch ngay từ SePay'}
            </button>
          </div>
        </form>

        {/* Kết quả đồng bộ SePay */}
        {sepaySyncResult && (
          <div className="p-4 rounded-xl bg-boulder-pahkla border border-boulder-hellamaa text-xs space-y-2">
            {sepaySyncResult.error ? (
              <p className="text-rose-600 font-medium">{sepaySyncResult.error}</p>
            ) : (
              <>
                <p className="font-semibold text-emerald-700">✓ {sepaySyncResult.message}</p>
                <p className="tabular-nums-vnd text-boulder-majakivi">
                  Giao thức: <strong className="font-mono uppercase">SePay API {sepaySyncResult.api_version}</strong> • Đọc từ SePay:{' '}
                  <strong>{sepaySyncResult.fetched_count}</strong> • Nạp mới:{' '}
                  <strong className="text-emerald-700">{sepaySyncResult.etl_summary?.inserted}</strong> • Khử trùng lặp:{' '}
                  <strong className="text-amber-700">{sepaySyncResult.etl_summary?.deduplicated}</strong> • 5 luật Data Quality:{' '}
                  <strong className="text-estonia-blue">
                    {sepaySyncResult.etl_summary?.data_quality_passed ? 'ĐẠT 100%' : 'Cần kiểm tra'}
                  </strong>
                </p>

                {sepaySyncResult.telegram_alert?.sent && (
                  <p className="text-emerald-700 font-semibold">
                    🔔 Đã gửi cảnh báo Telegram tức thì cho {sepaySyncResult.telegram_alert.notified_count} giao dịch mới
                    {sepaySyncResult.telegram_alert.budget_warnings > 0
                      ? ` (kèm ${sepaySyncResult.telegram_alert.budget_warnings} cảnh báo ngân sách)`
                      : ''}!
                  </p>
                )}

                {Array.isArray(sepaySyncResult.bank_accounts) && sepaySyncResult.bank_accounts.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {sepaySyncResult.bank_accounts.map((acc, idx) => (
                      <span
                        key={`${acc.bank_name}-${idx}`}
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-boulder-ehakivi border border-boulder-hellamaa font-mono text-[11px] text-boulder-mustkivi"
                      >
                        <Building2 className="w-3 h-3 text-estonia-blue" />
                        {acc.bank_name} ({acc.account_number_mask})
                      </span>
                    ))}
                  </div>
                )}

                <div className="pt-2">
                  <Link
                    to="/cashflow?source=OPEN_BANKING"
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
                  >
                    Xem chi tiết dòng tiền vừa đồng bộ từ SePay
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </>
            )}
          </div>
        )}

        {/* Khối nâng cao: Webhook thời gian thực (tùy chọn cho public server / ngrok) */}
        <div className="pt-2 border-t border-boulder-pahkla">
          <button
            type="button"
            onClick={() => setShowWebhookBox((prev) => !prev)}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-boulder-majakivi hover:text-estonia-blue"
          >
            <Webhook className="w-3.5 h-3.5 text-estonia-blue" />
            {showWebhookBox ? 'Ẩn cấu hình Webhook thời gian thực' : 'Tùy chọn nâng cao: Cấu hình Webhook nhận giao dịch tức thì (khi triển khai có tên miền/ngrok)'}
          </button>

          {showWebhookBox && (
            <div className="mt-3 p-4 rounded-xl bg-boulder-pahkla/70 border border-boulder-hellamaa text-xs space-y-3">
              <p className="text-boulder-majakivi">
                Nếu bạn muốn SePay tự bắn thông báo ngay khi có biến động số dư (mục <strong>Tích hợp WebHooks</strong> trên SePay), hãy cấu hình:
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <span className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">
                    Đường dẫn Webhook (POST JSON)
                  </span>
                  <code className="block px-3 py-2 rounded-lg bg-boulder-ehakivi border border-boulder-hellamaa font-mono text-[11px] text-boulder-mustkivi break-all">
                    {sepayWebhookEndpoint || '/api/v1/webhooks/open-banking/sepay/<user_id>'}
                  </code>
                </div>
                <div>
                  <span className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">
                    Đổi Webhook API Key (khớp mục Chứng thực: API Key trên SePay)
                  </span>
                  <input
                    type="password"
                    value={sepayWebhookSecret}
                    onChange={(e) => setSepayWebhookSecret(e.target.value)}
                    placeholder="Để trống để hệ thống tự tạo khóa bí mật"
                    className="w-full px-3 py-2 text-xs font-mono border border-boulder-hellamaa rounded-lg bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                  />
                </div>
              </div>
              {sepayGeneratedSecret && (
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900">
                  <strong>Khóa Webhook API Key vừa tạo (chỉ hiển thị 1 lần):</strong>{' '}
                  <code className="font-mono select-all">{sepayGeneratedSecret}</code>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Kênh 2 & Kênh 3: Upload Sao kê & OCR Hóa đơn */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-boulder-ehakivi p-6 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-xl bg-estonia-parnu/70 text-estonia-blue flex items-center justify-center">
              <FileSpreadsheet className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-display font-bold text-boulder-mustkivi text-sm">
                2. Tải lên Sao kê Ngân hàng (Excel / CSV / PDF)
              </h3>
              <p className="text-xs text-boulder-kabelikivi">Hỗ trợ Sổ phụ MB Bank (.xlsx), Vietcombank, Techcombank, ACB, MoMo</p>
            </div>
          </div>

          <label className="block border-2 border-dashed border-boulder-hellamaa hover:border-estonia-blue rounded-limestone p-6 text-center cursor-pointer transition-colors bg-boulder-pahkla/60 hover:bg-estonia-parnu/25">
            <UploadCloud className="w-8 h-8 text-estonia-blue mx-auto mb-2" />
            <span className="block text-sm font-semibold text-boulder-mustkivi">
              {busy === 'upload' ? 'Đang bóc tách, khử trùng lặp & nạp DB...' : 'Chọn file .xlsx, .csv hoặc .pdf'}
            </span>
            <span className="block text-xs text-boulder-kabelikivi mt-1">
              Tự động tách tên đối tác, ẩn số TK và chạy 5 luật Data Quality
            </span>
            <input
              type="file"
              accept=".xlsx,.xls,.csv,.pdf"
              onChange={handleStatementUpload}
              disabled={busy === 'upload'}
              className="hidden"
            />
          </label>

          {uploadResult && (
            <div className="mt-4 p-3.5 rounded-xl bg-boulder-pahkla border border-boulder-hellamaa text-xs space-y-1">
              {uploadResult.error ? (
                <p className="text-rose-600 font-medium">{uploadResult.error}</p>
              ) : (
                <>
                  <p className="font-semibold text-emerald-700">✓ Đã xử lý file: {uploadResult.file_name}</p>
                  <p className="tabular-nums-vnd">
                    Tổng đọc: <strong>{uploadResult.etl_summary?.total_input}</strong> • Nạp mới:{' '}
                    <strong className="text-emerald-700">{uploadResult.etl_summary?.inserted}</strong> • Khử trùng lặp:{' '}
                    <strong className="text-amber-700">{uploadResult.etl_summary?.deduplicated}</strong>
                  </p>
                  <p>
                    5 luật Data Quality:{' '}
                    <strong className="text-estonia-blue">
                      {uploadResult.etl_summary?.data_quality_passed ? 'ĐẠT 100%' : 'Cần kiểm tra'}
                    </strong>
                  </p>
                  <div className="pt-2">
                    <Link
                      to={`/cashflow?source=${uploadResult.file_name?.toLowerCase().endsWith('.pdf') ? 'PDF' : 'CSV'}`}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
                    >
                      Xem chi tiết dòng tiền vừa nạp
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </>
              )}
            </div>
          )}
        </div>

        <div className="bg-boulder-ehakivi p-6 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-xl bg-estonia-haapsalu text-boulder-mustkivi flex items-center justify-center">
              <ImageIcon className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-display font-bold text-boulder-mustkivi text-sm">
                3. Quét Ảnh Hóa Đơn / Biên Lai (OCR Tiếng Việt)
              </h3>
              <p className="text-xs text-boulder-kabelikivi">Tesseract OCR tự động đọc số tiền, ngày giờ và tên cửa hàng</p>
            </div>
          </div>

          <label className="block border-2 border-dashed border-boulder-hellamaa hover:border-estonia-blue rounded-limestone p-6 text-center cursor-pointer transition-colors bg-boulder-pahkla/60 hover:bg-estonia-parnu/25">
            <ImageIcon className="w-8 h-8 text-estonia-blue mx-auto mb-2" />
            <span className="block text-sm font-semibold text-boulder-mustkivi">
              {busy === 'ocr' ? 'Đang chạy Tesseract OCR tiếng Việt...' : 'Chọn ảnh chụp hóa đơn (.jpg, .png)'}
            </span>
            <span className="block text-xs text-boulder-kabelikivi mt-1">
              Tự động phân loại danh mục bằng AI NLP sau khi bóc tách
            </span>
            <input
              type="file"
              accept="image/*"
              onChange={handleReceiptUpload}
              disabled={busy === 'ocr'}
              className="hidden"
            />
          </label>

          {ocrResult && (
            <div className="mt-4 p-3.5 rounded-xl bg-boulder-pahkla border border-boulder-hellamaa text-xs space-y-1">
              {ocrResult.error || ocrResult.status === 'failed' ? (
                <p className="text-rose-600 font-medium">{ocrResult.error || ocrResult.message}</p>
              ) : (
                <>
                  <p className="font-semibold text-emerald-700">✓ Đã ghi nhận biên lai OCR!</p>
                  <p className="tabular-nums-vnd">
                    Số tiền: <strong>{Number(ocrResult.extracted?.amount || 0).toLocaleString('vi-VN')} VND</strong> • Đối
                    tác: <strong>{ocrResult.extracted?.merchant || 'Khác'}</strong>
                  </p>
                  <div className="pt-2">
                    <Link
                      to="/cashflow?source=TELEGRAM"
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
                    >
                      Xem chi tiết trong sổ dòng tiền
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Kênh 4 & 5: Cấu hình Email IMAP & Telegram Bot */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleSaveImap}
          className="bg-boulder-ehakivi p-6 rounded-limestone border border-boulder-hellamaa space-y-4"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-estonia-parnu/70 text-estonia-blue flex items-center justify-center">
                <Mail className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-display font-bold text-boulder-mustkivi text-sm">
                  4. Đồng bộ Email Biến động Số dư (IMAP)
                </h3>
                <p className="text-xs text-boulder-kabelikivi">Chỉ đọc (Read-only), mã hóa App Password bằng Fernet</p>
              </div>
            </div>
            <input
              type="checkbox"
              checked={imapEnabled}
              onChange={(e) => setImapEnabled(e.target.checked)}
              className="w-4 h-4 accent-estonia-blue"
            />
          </div>

          <div className="space-y-3">
            <input
              type="email"
              placeholder="Địa chỉ Gmail nhận thông báo ngân hàng"
              value={imapEmail}
              onChange={(e) => setImapEmail(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-boulder-hellamaa rounded-xl focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
            />
            <input
              type="password"
              placeholder="Google App Password (16 ký tự)"
              value={imapPass}
              onChange={(e) => setImapPass(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-boulder-hellamaa rounded-xl focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
            />
          </div>

          <button
            type="submit"
            disabled={busy === 'imap'}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-boulder-mustkivi hover:bg-estonia-blue text-white text-xs font-semibold transition-colors"
          >
            <Save className="w-3.5 h-3.5" />
            Lưu cấu hình Email IMAP
          </button>
        </form>

        <form
          onSubmit={handleSaveTelegram}
          className="bg-boulder-ehakivi p-6 rounded-limestone border border-boulder-hellamaa space-y-4"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-estonia-parnu/70 text-estonia-blue flex items-center justify-center">
                <Send className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-display font-bold text-boulder-mustkivi text-sm">
                  5. Bot Telegram Cá nhân & Cảnh báo Realtime
                </h3>
                <p className="text-xs text-boulder-kabelikivi">
                  Tự động báo giao dịch SePay mới, số dư Realtime, bất thường & vượt 80%/100% ngân sách
                </p>
              </div>
            </div>
            <input
              type="checkbox"
              checked={tgEnabled}
              onChange={(e) => setTgEnabled(e.target.checked)}
              className="w-4 h-4 accent-estonia-blue"
            />
          </div>

          <input
            type="text"
            placeholder="Telegram Chat ID của bạn (VD: 5123456789)"
            value={tgChatId}
            onChange={(e) => setTgChatId(e.target.value)}
            className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
          />

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="submit"
              disabled={busy === 'tg' || busy === 'tg-test'}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-boulder-mustkivi hover:bg-estonia-blue disabled:opacity-60 text-white text-xs font-semibold transition-colors"
            >
              <Save className="w-3.5 h-3.5" />
              Lưu kết nối Telegram
            </button>

            <button
              type="button"
              onClick={handleTestTelegramAlert}
              disabled={busy === 'tg-test' || busy === 'tg'}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-60 text-white text-xs font-semibold transition-colors"
            >
              <BellRing className="w-3.5 h-3.5" />
              {busy === 'tg-test' ? 'Đang gửi test...' : 'Gửi tin nhắn test Telegram'}
            </button>
          </div>

          {tgTestResult && (
            <p
              className={`text-xs font-medium ${
                tgTestResult.ok ? 'text-emerald-700' : 'text-rose-600'
              }`}
            >
              {tgTestResult.ok ? '✓ ' : '✗ '}
              {tgTestResult.text}
            </p>
          )}
        </form>
      </div>
    </div>
  )
}
