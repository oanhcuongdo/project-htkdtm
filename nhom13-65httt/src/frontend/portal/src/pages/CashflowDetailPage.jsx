import React, { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowLeftRight,
  ArrowRight,
  ArrowUpRight,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Database,
  Download,
  Filter,
  Loader2,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  Tags,
  Wallet,
  X,
} from 'lucide-react'
import api from '../api/client'
import BrokenLine from '../components/brand/BrokenLine'

const SOURCE_LABELS = {
  OPEN_BANKING: 'API Ngân hàng (SePay)',
  CSV: 'Sao kê CSV/Excel',
  PDF: 'Sao kê PDF',
  TELEGRAM: 'OCR Biên lai / Telegram',
  EMAIL: 'Email IMAP',
  MANUAL: 'Nhập thủ công',
}

const DIRECTION_TABS = [
  { value: '', label: 'Tất cả chiều' },
  { value: 'INCOME', label: 'Tiền vào (+)' },
  { value: 'EXPENSE', label: 'Tiền ra (-)' },
  { value: 'TRANSFER', label: 'Chuyển nội bộ' },
]

function formatVnd(val, showSign = false) {
  if (val === null || val === undefined) return '0 đ'
  const num = Number(val)
  const prefix = showSign && num > 0 ? '+' : ''
  return prefix + num.toLocaleString('vi-VN') + ' đ'
}

function formatDateVN(isoDate) {
  if (!isoDate) return '—'
  const parts = String(isoDate).split('-')
  if (parts.length !== 3) return isoDate
  return `${parts[2]}/${parts[1]}/${parts[0]}`
}

export default function CashflowDetailPage() {
  const [searchParams, setSearchParams] = useSearchParams()

  // Bộ lọc (hỗ trợ mở sẵn từ ?source=CSV sau khi upload sao kê)
  const [sourceType, setSourceType] = useState(searchParams.get('source') || '')
  const [direction, setDirection] = useState(searchParams.get('direction') || '')
  const [accountId, setAccountId] = useState(searchParams.get('account_id') || '')
  const [categoryId, setCategoryId] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [appliedSearch, setAppliedSearch] = useState('')
  const [onlyAnomalies, setOnlyAnomalies] = useState(false)
  const [includeInternal, setIncludeInternal] = useState(true)
  const [sortBy, setSortBy] = useState('date_desc')
  const [page, setPage] = useState(1)
  const pageSize = 20

  // Dữ liệu
  const [items, setItems] = useState([])
  const [summary, setSummary] = useState({
    current_balance: null,
    current_balance_as_of: null,
    current_balance_account: null,
    current_balance_bank: null,
    account_balances: [],
    total_income: 0,
    total_expense: 0,
    net_cashflow: 0,
    internal_transfer_total: 0,
    anomaly_count: 0,
    transaction_count: 0,
  })
  const [pagination, setPagination] = useState({ page: 1, page_size: 20, total_items: 0, total_pages: 1 })
  const [categories, setCategories] = useState([])
  const [sourceStats, setSourceStats] = useState([])
  const [accounts, setAccounts] = useState([])
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState(false)

  // Ngăn xem chi tiết giao dịch & sửa danh mục (Human-in-the-Loop)
  const [selectedTx, setSelectedTx] = useState(null)
  const [editCategoryId, setEditCategoryId] = useState('')
  const [rememberRule, setRememberRule] = useState(false)
  const [ruleField, setRuleField] = useState('COUNTERPARTY')
  const [rulePattern, setRulePattern] = useState('')
  const [applyToExisting, setApplyToExisting] = useState(true)
  const [savingCategory, setSavingCategory] = useState(false)
  const [saveNotice, setSaveNotice] = useState('')

  // Chốt mốc số dư thật cho tài khoản (hữu ích với TK chỉ kết nối SePay chưa upload CSV)
  const [calibratingAcc, setCalibratingAcc] = useState(null)
  const [calibrateInput, setCalibrateInput] = useState('')
  const [savingCalibration, setSavingCalibration] = useState(false)
  const [calibrateMsg, setCalibrateMsg] = useState('')

  useEffect(() => {
    const srcFromUrl = searchParams.get('source') || ''
    if (srcFromUrl && srcFromUrl !== sourceType) {
      setSourceType(srcFromUrl)
      setPage(1)
    }
  }, [searchParams])

  // Tải metadata danh mục, tài khoản ngân hàng & thống kê nguồn
  useEffect(() => {
    api
      .get('/transactions/categories')
      .then((res) => {
        setCategories(res.data.categories || [])
        setSourceStats(res.data.sources || [])
        setAccounts(res.data.accounts || [])
      })
      .catch((err) => console.error(err))
  }, [])

  const buildQueryParams = useCallback(
    (includePaging = true) => {
      const params = {
        sort_by: sortBy,
        only_anomalies: onlyAnomalies,
        include_internal: includeInternal,
      }
      if (includePaging) {
        params.page = page
        params.page_size = pageSize
      }
      if (sourceType) params.source_type = sourceType
      if (direction) params.direction = direction
      if (accountId) params.account_id = accountId
      if (categoryId) params.category_id = categoryId
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo
      if (appliedSearch) params.search = appliedSearch
      return params
    },
    [
      sourceType,
      direction,
      accountId,
      categoryId,
      dateFrom,
      dateTo,
      appliedSearch,
      onlyAnomalies,
      includeInternal,
      sortBy,
      page,
    ]
  )

  const fetchTransactions = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/transactions', { params: buildQueryParams(true) })
      setItems(res.data.items || [])
      setSummary(res.data.summary || {})
      setPagination(res.data.pagination || { page: 1, page_size: pageSize, total_items: 0, total_pages: 1 })
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }, [buildQueryParams])

  useEffect(() => {
    fetchTransactions()
  }, [fetchTransactions])

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    setPage(1)
    setAppliedSearch(searchInput.trim())
  }

  const handleResetFilters = () => {
    setSourceType('')
    setDirection('')
    setAccountId('')
    setCategoryId('')
    setDateFrom('')
    setDateTo('')
    setSearchInput('')
    setAppliedSearch('')
    setOnlyAnomalies(false)
    setIncludeInternal(true)
    setSortBy('date_desc')
    setPage(1)
    setSearchParams({})
  }

  const handleExportCsv = async () => {
    setExporting(true)
    try {
      const res = await api.get('/transactions/export', {
        params: buildQueryParams(false),
        responseType: 'blob',
      })
      const blobUrl = window.URL.createObjectURL(new Blob([res.data], { type: 'text/csv;charset=utf-8;' }))
      const a = document.createElement('a')
      a.href = blobUrl
      a.download = `chi_tiet_dong_tien${sourceType ? '_' + sourceType.toLowerCase() : ''}.csv`
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(blobUrl)
    } catch (err) {
      console.error('Export CSV error:', err)
    } finally {
      setExporting(false)
    }
  }

  const openDetail = (tx) => {
    setSelectedTx(tx)
    setEditCategoryId(String(tx.category_id))
    const hasCounterparty =
      tx.counterparty_name && tx.counterparty_name.trim() && tx.counterparty_name.trim() !== 'Khác / Cá nhân'
    setRuleField(hasCounterparty ? 'COUNTERPARTY' : 'DESCRIPTION')
    setRulePattern(
      hasCounterparty
        ? tx.counterparty_name.trim()
        : (tx.clean_description || tx.raw_description || '').trim().slice(0, 60)
    )
    setRememberRule(false)
    setApplyToExisting(true)
    setSaveNotice('')
  }

  const handleSaveCategory = async () => {
    if (!selectedTx || !editCategoryId) return
    setSavingCategory(true)
    setSaveNotice('')
    try {
      const payload = {
        category_id: Number(editCategoryId),
        remember_rule: rememberRule,
      }
      if (rememberRule) {
        payload.match_field = ruleField
        payload.match_pattern = rulePattern.trim() || undefined
        payload.match_direction = selectedTx.direction
        payload.apply_to_existing = applyToExisting
      }
      const res = await api.patch(`/transactions/${selectedTx.transaction_id}/category`, payload)
      const updatedCatName = res.data.category_name
      const updatedParent = res.data.parent_category
      setSelectedTx((prev) =>
        prev
          ? {
              ...prev,
              category_id: Number(editCategoryId),
              category_name: updatedCatName,
              parent_category: updatedParent,
            }
          : null
      )
      setItems((prev) =>
        prev.map((row) =>
          row.transaction_id === selectedTx.transaction_id
            ? {
                ...row,
                category_id: Number(editCategoryId),
                category_name: updatedCatName,
                parent_category: updatedParent,
              }
            : row
        )
      )
      const retroCount = Number(res.data.retroactive_updated_count || 0)
      if (res.data.rule_saved) {
        setSaveNotice(
          retroCount > 0
            ? `Đã lưu danh mục, ghi nhớ quy tắc cho AI và tự động cập nhật thêm ${retroCount} giao dịch cũ!`
            : `Đã lưu danh mục và dạy AI ghi nhớ quy tắc "${res.data.rule?.match_pattern}" cho các lần sau!`
        )
        if (retroCount > 0) {
          fetchTransactions()
        }
      } else {
        setSaveNotice('Đã cập nhật danh mục thành công!')
      }
    } catch (err) {
      setSaveNotice(err.response?.data?.detail || 'Không thể cập nhật danh mục.')
    } finally {
      setSavingCategory(false)
    }
  }

  const openCalibrateAccount = (acc, balInfo, e) => {
    e.stopPropagation()
    setCalibratingAcc(acc)
    setCalibrateInput(balInfo?.balance !== undefined && balInfo?.balance !== null ? String(Math.round(balInfo.balance)) : '')
    setCalibrateMsg('')
  }

  const handleSaveCalibration = async (e) => {
    e.preventDefault()
    if (!calibratingAcc) return
    const cleaned = calibrateInput.replace(/[^\d]/g, '')
    if (!cleaned) {
      setCalibrateMsg('Vui lòng nhập số dư hiện tại hợp lệ (VND).')
      return
    }
    setSavingCalibration(true)
    setCalibrateMsg('')
    try {
      const res = await api.post(`/transactions/accounts/${calibratingAcc.account_id}/calibrate-balance`, {
        current_balance: Number(cleaned),
      })
      setCalibrateMsg(res.data.message || 'Đã chốt mốc số dư thành công!')
      setCalibratingAcc(null)
      fetchTransactions()
    } catch (err) {
      setCalibrateMsg(err.response?.data?.detail || 'Không thể chốt mốc số dư.')
    } finally {
      setSavingCalibration(false)
    }
  }

  const hasActiveFilters = Boolean(
    sourceType ||
      direction ||
      accountId ||
      categoryId ||
      dateFrom ||
      dateTo ||
      appliedSearch ||
      onlyAnomalies ||
      !includeInternal
  )
  const accountBalances = summary.account_balances || []
  const isMultiAccountView = !accountId && accounts.length > 1

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="text-left">
          <p className="text-xs font-semibold uppercase tracking-widest text-estonia-blue mb-1">
            Sổ chi tiết dòng tiền & Đối soát sao kê
          </p>
          <h2 className="font-display font-bold text-2xl sm:text-3xl tracking-tight text-boulder-mustkivi">
            Chi tiết Dòng tiền
          </h2>
          <div className="mt-2 mb-2">
            <BrokenLine color="#0030DE" className="w-32 h-2.5" strokeWidth={2.5} />
          </div>
          <p className="text-xs text-boulder-kabelikivi">
            Kiểm chứng từng giao dịch tiền vào / tiền ra từ Open Banking API (SePay), sao kê CSV, Excel, PDF, Email và OCR Biên lai của riêng tài khoản bạn.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/categories"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-boulder-ehakivi border border-boulder-hellamaa hover:border-estonia-blue hover:text-estonia-blue text-xs font-semibold text-boulder-mustkivi transition-colors"
          >
            <Tags className="w-3.5 h-3.5" />
            Quản lý danh mục
          </Link>
          <button
            type="button"
            onClick={handleExportCsv}
            disabled={exporting || pagination.total_items === 0}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-boulder-ehakivi border border-boulder-hellamaa hover:border-estonia-blue hover:text-estonia-blue disabled:opacity-50 text-xs font-semibold text-boulder-mustkivi transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            {exporting ? 'Đang xuất CSV...' : 'Xuất CSV sạch'}
          </button>
          <button
            type="button"
            onClick={fetchTransactions}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Làm mới
          </button>
        </div>
      </div>

      {/* 5 Thẻ tổng hợp: Tổng số dư hiện tại (Hero Estonian Blue) + 4 chỉ số dòng tiền theo bộ lọc */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-estonia-blue text-white p-5 rounded-limestone border border-estonia-blue">
          <div className="flex items-center justify-between text-xs font-semibold text-estonia-parnu mb-2">
            <span>{accountId ? 'SỐ DƯ TÀI KHOẢN' : accountBalances.length > 1 ? 'TỔNG SỐ DƯ HIỆN TẠI' : 'SỐ DƯ HIỆN TẠI'}</span>
            <Wallet className="w-4 h-4 text-estonia-narva" />
          </div>
          <div className="font-display text-2xl font-bold text-white tabular-nums-vnd">
            {summary.current_balance !== null && summary.current_balance !== undefined
              ? formatVnd(summary.current_balance)
              : 'Chưa có'}
          </div>
          <p className="text-xs text-estonia-parnu mt-1.5 font-mono truncate">
            {summary.current_balance_as_of
              ? `${formatDateVN(summary.current_balance_as_of)} • ${summary.current_balance_bank || 'Ngân hàng'}${
                  summary.current_balance_is_estimated ? ' • Realtime' : ''
                }`
              : 'Từ sao kê hoặc chốt mốc SePay'}
          </p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center justify-between text-xs font-semibold text-boulder-kabelikivi mb-2">
            <span>TỔNG TIỀN VÀO (+)</span>
            <ArrowUpRight className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="font-display text-xl font-bold text-emerald-700 tabular-nums-vnd">
            {formatVnd(summary.total_income, true)}
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1.5">Không tính chuyển nội bộ</p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center justify-between text-xs font-semibold text-boulder-kabelikivi mb-2">
            <span>TỔNG TIỀN RA (-)</span>
            <ArrowDownRight className="w-4 h-4 text-rose-600" />
          </div>
          <div className="font-display text-xl font-bold text-rose-700 tabular-nums-vnd">
            {summary.total_expense > 0 ? `-${formatVnd(summary.total_expense)}` : '0 đ'}
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1.5">Tổng chi thực theo bộ lọc</p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center justify-between text-xs font-semibold text-boulder-kabelikivi mb-2">
            <span>DÒNG TIỀN RÒNG</span>
            <ArrowLeftRight className="w-4 h-4 text-estonia-blue" />
          </div>
          <div
            className={`font-display text-xl font-bold tabular-nums-vnd ${
              Number(summary.net_cashflow || 0) >= 0 ? 'text-estonia-blue' : 'text-rose-700'
            }`}
          >
            {formatVnd(summary.net_cashflow, true)}
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1.5 tabular-nums-vnd">
            Nội bộ: {formatVnd(summary.internal_transfer_total)}
          </p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center justify-between text-xs font-semibold text-boulder-kabelikivi mb-2">
            <span>SỐ GIAO DỊCH</span>
            <Database className="w-4 h-4 text-boulder-mustkivi" />
          </div>
          <div className="font-display text-xl font-bold text-boulder-mustkivi tabular-nums-vnd">
            {Number(summary.transaction_count || 0).toLocaleString('vi-VN')}
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1.5">
            {summary.anomaly_count || 0} giao dịch bất thường AI
          </p>
        </div>
      </div>

      {/* Dải số dư chi tiết từng Tài khoản Ngân hàng (nhấp để lọc nhanh theo tài khoản) */}
      {accounts.length > 0 && (
        <div className="bg-boulder-ehakivi p-4 rounded-limestone border border-boulder-hellamaa">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-boulder-mustkivi">
              <Building2 className="w-4 h-4 text-estonia-blue" />
              Số dư theo từng tài khoản ngân hàng ({accounts.length})
            </span>
            {accountId && (
              <button
                type="button"
                onClick={() => {
                  setAccountId('')
                  setPage(1)
                }}
                className="text-xs font-semibold text-estonia-blue hover:text-estonia-paldiski"
              >
                Xem gộp tất cả tài khoản
              </button>
            )}
          </div>
          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={() => {
                setAccountId('')
                setPage(1)
              }}
              className={`px-4 py-2.5 rounded-xl border text-left transition-colors ${
                !accountId
                  ? 'bg-estonia-parnu/60 border-estonia-blue text-boulder-mustkivi'
                  : 'bg-boulder-pahkla/60 border-boulder-hellamaa text-boulder-majakivi hover:border-estonia-blue'
              }`}
            >
              <div className="text-[11px] font-semibold uppercase tracking-wider text-estonia-blue">Tất cả tài khoản</div>
              <div className="font-display font-bold text-sm text-boulder-mustkivi tabular-nums-vnd mt-0.5">
                {accounts.reduce((acc, a) => acc + Number(a.tx_count || 0), 0).toLocaleString('vi-VN')} giao dịch
              </div>
            </button>

            {accounts.map((acc) => {
              const balInfo = accountBalances.find((b) => b.account_id === acc.account_id)
              const selected = String(acc.account_id) === String(accountId)
              return (
                <div
                  key={acc.account_id}
                  onClick={() => {
                    setAccountId(selected ? '' : String(acc.account_id))
                    setPage(1)
                  }}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      setAccountId(selected ? '' : String(acc.account_id))
                      setPage(1)
                    }
                  }}
                  className={`px-4 py-2.5 rounded-xl border text-left transition-colors cursor-pointer ${
                    selected
                      ? 'bg-estonia-blue border-estonia-blue text-white'
                      : 'bg-boulder-ehakivi border-boulder-hellamaa text-boulder-mustkivi hover:border-estonia-blue'
                  }`}
                >
                  <div className="flex items-center justify-between gap-3 text-xs font-semibold">
                    <div className="flex items-center gap-2">
                      <span>{acc.bank_name}</span>
                      {acc.account_number_mask && acc.account_number_mask !== 'N/A' && (
                        <span
                          className={`font-mono text-[11px] ${
                            selected ? 'text-estonia-parnu' : 'text-boulder-kabelikivi'
                          }`}
                        >
                          {acc.account_number_mask}
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={(e) => openCalibrateAccount(acc, balInfo, e)}
                      className={`text-[10px] font-semibold underline-offset-2 hover:underline ${
                        selected ? 'text-estonia-narva' : 'text-estonia-blue'
                      }`}
                    >
                      Chốt số dư
                    </button>
                  </div>
                  <div
                    className={`font-display font-bold text-sm tabular-nums-vnd mt-0.5 ${
                      selected ? 'text-white' : 'text-estonia-blue'
                    }`}
                  >
                    {balInfo ? formatVnd(balInfo.balance) : 'Chưa chốt mốc'}
                  </div>
                  <div className={`text-[10px] font-mono ${selected ? 'text-estonia-parnu' : 'text-boulder-kabelikivi'}`}>
                    {balInfo?.balance_as_of ? `Đến ${formatDateVN(balInfo.balance_as_of)} • ` : ''}
                    {balInfo?.is_estimated ? 'Realtime • ' : ''}
                    {acc.tx_count} GD
                  </div>
                </div>
              )
            })}
          </div>

          {calibratingAcc && (
            <form
              onSubmit={handleSaveCalibration}
              className="mt-3 pt-3 border-t border-boulder-pahkla flex flex-wrap items-center gap-2.5 text-xs"
            >
              <span className="font-semibold text-boulder-mustkivi">
                Chốt số dư hiện tại cho {calibratingAcc.bank_name} ({calibratingAcc.account_number_mask}):
              </span>
              <input
                type="text"
                inputMode="numeric"
                value={calibrateInput}
                onChange={(e) => setCalibrateInput(e.target.value)}
                placeholder="VD: 500000"
                className="w-44 px-3 py-1.5 font-mono text-xs border border-boulder-hellamaa rounded-lg bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
              />
              <button
                type="submit"
                disabled={savingCalibration}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-60 text-white font-semibold transition-colors"
              >
                <Save className="w-3.5 h-3.5" />
                {savingCalibration ? 'Đang lưu...' : 'Lưu mốc số dư'}
              </button>
              <button
                type="button"
                onClick={() => setCalibratingAcc(null)}
                className="px-3 py-1.5 rounded-full bg-boulder-pahkla text-boulder-majakivi hover:text-boulder-mustkivi font-semibold"
              >
                Hủy
              </button>
            </form>
          )}

          {calibrateMsg && (
            <p className="mt-2 text-xs font-medium text-emerald-700 flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
              {calibrateMsg}
            </p>
          )}
        </div>
      )}

      {/* Thanh bộ lọc đa chiều */}
      <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa space-y-4">
        {/* Hàng 1: Tìm kiếm + Chiều dòng tiền */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <form onSubmit={handleSearchSubmit} className="flex-1 min-w-[260px] flex gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-boulder-kabelikivi absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Tìm tên đối tác, STK (****6868), ngân hàng, mã FT hoặc nội dung..."
                className="w-full pl-10 pr-4 py-2.5 text-sm border border-boulder-hellamaa rounded-full bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
              />
            </div>
            <button
              type="submit"
              className="px-5 py-2.5 rounded-full bg-boulder-mustkivi hover:bg-estonia-blue text-white text-xs font-semibold transition-colors"
            >
              Tìm kiếm
            </button>
          </form>

          <div className="flex flex-wrap gap-1.5">
            {DIRECTION_TABS.map((t) => (
              <button
                key={t.value || 'all'}
                type="button"
                onClick={() => {
                  setDirection(t.value)
                  setPage(1)
                }}
                className={`px-3.5 py-2 rounded-full text-xs font-semibold transition-colors ${
                  direction === t.value
                    ? 'bg-estonia-blue text-white'
                    : 'bg-boulder-pahkla text-boulder-majakivi hover:bg-estonia-parnu/70 hover:text-estonia-blue'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        {/* Hàng 2: Tài khoản ngân hàng, Nguồn nạp, Danh mục, Khoảng ngày, Sắp xếp */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 pt-3 border-t border-boulder-pahkla">
          <div>
            <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">Tài khoản ngân hàng</label>
            <select
              value={accountId}
              onChange={(e) => {
                setAccountId(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 text-xs font-medium border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
            >
              <option value="">Tất cả tài khoản</option>
              {accounts.map((a) => (
                <option key={a.account_id} value={a.account_id}>
                  {a.bank_name}
                  {a.account_number_mask && a.account_number_mask !== 'N/A' ? ` (${a.account_number_mask})` : ''} • {a.tx_count} GD
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">Nguồn dữ liệu</label>
            <select
              value={sourceType}
              onChange={(e) => {
                setSourceType(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 text-xs font-medium border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
            >
              <option value="">Tất cả nguồn</option>
              {Object.entries(SOURCE_LABELS).map(([key, label]) => {
                const st = sourceStats.find((s) => s.source_type === key)
                return (
                  <option key={key} value={key}>
                    {label} {st ? `(${st.tx_count})` : ''}
                  </option>
                )
              })}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">Danh mục</label>
            <select
              value={categoryId}
              onChange={(e) => {
                setCategoryId(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 text-xs font-medium border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
            >
              <option value="">Tất cả danh mục</option>
              {categories.map((c) => (
                <option key={c.category_id} value={c.category_id}>
                  {c.category_name} ({c.parent_category})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">Từ ngày</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 text-xs font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">Đến ngày</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 text-xs font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">Sắp xếp theo</label>
            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value)
                setPage(1)
              }}
              className="w-full px-3 py-2 text-xs font-medium border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
            >
              <option value="date_desc">Ngày mới nhất</option>
              <option value="date_asc">Ngày cũ nhất</option>
              <option value="amount_desc">Số tiền lớn nhất</option>
              <option value="amount_asc">Số tiền nhỏ nhất</option>
            </select>
          </div>
        </div>

        {/* Hàng 3: Checkbox toggles & Reset */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <div className="flex flex-wrap items-center gap-5 text-xs font-medium text-boulder-majakivi">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={onlyAnomalies}
                onChange={(e) => {
                  setOnlyAnomalies(e.target.checked)
                  setPage(1)
                }}
                className="w-4 h-4 accent-estonia-blue"
              />
              <span className="inline-flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                Chỉ xem giao dịch bất thường AI
              </span>
            </label>

            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeInternal}
                onChange={(e) => {
                  setIncludeInternal(e.target.checked)
                  setPage(1)
                }}
                className="w-4 h-4 accent-estonia-blue"
              />
              <span>Hiển thị cả chuyển khoản nội bộ</span>
            </label>
          </div>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={handleResetFilters}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-estonia-blue hover:text-estonia-paldiski"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Xóa toàn bộ bộ lọc
            </button>
          )}
        </div>
      </div>

      {/* Bảng chi tiết dòng tiền */}
      <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa overflow-hidden">
        <div className="px-5 py-3.5 bg-boulder-pahkla border-b border-boulder-hellamaa flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-boulder-mustkivi">
            <Filter className="w-3.5 h-3.5 text-estonia-blue" />
            <span>
              Danh sách giao dịch chi tiết{' '}
              {sourceType ? `• Đang lọc: ${SOURCE_LABELS[sourceType] || sourceType}` : ''}
            </span>
          </div>
          <span className="text-xs text-boulder-kabelikivi">
            Nhấp vào bất kỳ dòng nào để xem đối soát chi tiết & sửa danh mục AI
          </span>
        </div>

        {loading ? (
          <div className="py-16 flex flex-col items-center justify-center gap-3 text-boulder-kabelikivi">
            <Loader2 className="w-6 h-6 animate-spin text-estonia-blue" />
            <span className="text-xs font-medium">Đang tải chi tiết dòng tiền từ PostgreSQL...</span>
          </div>
        ) : items.length === 0 ? (
          <div className="py-16 px-6 text-center max-w-md mx-auto space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-estonia-parnu/60 text-estonia-blue flex items-center justify-center mx-auto">
              <Database className="w-6 h-6" />
            </div>
            <h3 className="font-display font-bold text-base text-boulder-mustkivi">
              {hasActiveFilters ? 'Không tìm thấy giao dịch khớp bộ lọc' : 'Chưa có dữ liệu dòng tiền'}
            </h3>
            <p className="text-xs text-boulder-kabelikivi leading-relaxed">
              {hasActiveFilters
                ? 'Thử bỏ bớt điều kiện lọc hoặc mở rộng khoảng thời gian tìm kiếm.'
                : 'Hãy tải lên sao kê CSV/Excel/PDF hoặc quét biên lai tại mục Nguồn Dữ liệu để xem chi tiết từng dòng giao dịch.'}
            </p>
            <div className="pt-2">
              {hasActiveFilters ? (
                <button
                  type="button"
                  onClick={handleResetFilters}
                  className="px-5 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
                >
                  Đặt lại bộ lọc
                </button>
              ) : (
                <Link
                  to="/data-sources"
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
                >
                  Đi tới Nguồn Dữ liệu để upload CSV
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              )}
            </div>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="min-w-full text-xs">
                <thead className="bg-boulder-pahkla/70 text-boulder-majakivi border-b border-boulder-hellamaa">
                  <tr>
                    <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Ngày giờ</th>
                    <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Chiều</th>
                    <th className="px-4 py-3 text-right font-semibold whitespace-nowrap">Số tiền (VND)</th>
                    <th className="px-4 py-3 text-right font-semibold whitespace-nowrap">Số dư sau GD</th>
                    <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Đối tác & Ngân hàng</th>
                    <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Danh mục AI</th>
                    <th className="px-4 py-3 text-left font-semibold min-w-[220px]">Nội dung giao dịch</th>
                    <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">Nguồn</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-boulder-pahkla">
                  {items.map((tx) => {
                    const isIncome = tx.direction === 'INCOME'
                    const isTransfer = tx.direction === 'TRANSFER' || tx.is_internal_transfer
                    return (
                      <tr
                        key={tx.transaction_id}
                        onClick={() => openDetail(tx)}
                        className="hover:bg-estonia-parnu/25 cursor-pointer transition-colors"
                      >
                        <td className="px-4 py-3 whitespace-nowrap font-mono text-boulder-mustkivi">
                          <div>{formatDateVN(tx.full_date)}</div>
                          <div className="text-[11px] text-boulder-kabelikivi">
                            {String(tx.hour).padStart(2, '0')}:00 • {tx.day_name}
                          </div>
                        </td>

                        <td className="px-4 py-3 whitespace-nowrap">
                          {isTransfer ? (
                            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-boulder-pahkla text-boulder-majakivi text-[11px] font-semibold">
                              Nội bộ
                            </span>
                          ) : isIncome ? (
                            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-semibold">
                              <ArrowUpRight className="w-3 h-3" />
                              Thu
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-[11px] font-semibold">
                              <ArrowDownRight className="w-3 h-3" />
                              Chi
                            </span>
                          )}
                        </td>

                        <td
                          className={`px-4 py-3 text-right whitespace-nowrap font-display font-bold tabular-nums-vnd ${
                            isTransfer
                              ? 'text-boulder-majakivi'
                              : isIncome
                              ? 'text-emerald-700'
                              : 'text-rose-700'
                          }`}
                        >
                          {formatVnd(tx.amount, true)}
                        </td>

                        <td className="px-4 py-3 text-right whitespace-nowrap font-mono font-semibold text-boulder-mustkivi tabular-nums-vnd">
                          <div>
                            {tx.balance_after !== null && tx.balance_after !== undefined
                              ? formatVnd(tx.balance_after)
                              : '—'}
                          </div>
                          {tx.balance_is_estimated && tx.balance_after !== null && (
                            <div className="text-[10px] font-sans font-semibold text-estonia-blue">Realtime</div>
                          )}
                          {isMultiAccountView && (
                            <div className="text-[10px] font-normal text-boulder-kabelikivi">
                              {tx.bank_name}
                              {tx.account_number_mask && tx.account_number_mask !== 'N/A'
                                ? ` ${tx.account_number_mask}`
                                : ''}
                            </div>
                          )}
                        </td>

                        <td className="px-4 py-3 whitespace-nowrap">
                          <div className="font-semibold text-boulder-mustkivi max-w-[200px] truncate">
                            {tx.counterparty_name}
                          </div>
                          <div className="text-[11px] font-mono text-boulder-kabelikivi">
                            {tx.counterparty_account_mask !== 'N/A' ? tx.counterparty_account_mask : tx.account_name}
                            {tx.counterparty_bank ? ` • ${tx.counterparty_bank}` : ''}
                          </div>
                        </td>

                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className="inline-flex items-center px-2.5 py-1 rounded-lg bg-estonia-parnu/60 text-estonia-blue font-semibold text-[11px]">
                            {tx.category_name}
                          </span>
                        </td>

                        <td className="px-4 py-3 text-boulder-majakivi max-w-[300px]">
                          <div className="truncate">{tx.clean_description}</div>
                          {tx.reference_code && (
                            <div className="text-[10px] font-mono text-boulder-kabelikivi truncate">
                              Ref: {tx.reference_code}
                            </div>
                          )}
                        </td>

                        <td className="px-4 py-3 whitespace-nowrap">
                          <div className="flex items-center gap-1.5">
                            <span className="px-2 py-0.5 rounded-md bg-boulder-pahkla border border-boulder-hellamaa font-mono text-[10px] font-semibold text-boulder-mustkivi">
                              {tx.source_type}
                            </span>
                            {tx.is_anomaly && (
                              <span
                                title={`AI phát hiện bất thường (điểm ${tx.anomaly_score})`}
                                className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-md bg-estonia-haapsalu text-boulder-mustkivi border border-[#E5CFA0] text-[10px] font-bold"
                              >
                                <AlertTriangle className="w-3 h-3 text-amber-700" />
                                AI
                              </span>
                            )}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {/* Phân trang */}
            <div className="px-5 py-3.5 bg-boulder-pahkla/60 border-t border-boulder-hellamaa flex flex-wrap items-center justify-between gap-3 text-xs">
              <span className="text-boulder-majakivi tabular-nums-vnd">
                Hiển thị{' '}
                <strong>
                  {(pagination.page - 1) * pagination.page_size + 1}–
                  {Math.min(pagination.page * pagination.page_size, pagination.total_items)}
                </strong>{' '}
                trên tổng <strong>{pagination.total_items.toLocaleString('vi-VN')}</strong> giao dịch
              </span>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={pagination.page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full bg-boulder-ehakivi border border-boulder-hellamaa hover:border-estonia-blue disabled:opacity-40 font-semibold text-boulder-mustkivi transition-colors"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                  Trước
                </button>
                <span className="font-mono font-semibold text-boulder-mustkivi px-2">
                  {pagination.page} / {pagination.total_pages}
                </span>
                <button
                  type="button"
                  disabled={pagination.page >= pagination.total_pages}
                  onClick={() => setPage((p) => Math.min(pagination.total_pages, p + 1))}
                  className="inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full bg-boulder-ehakivi border border-boulder-hellamaa hover:border-estonia-blue disabled:opacity-40 font-semibold text-boulder-mustkivi transition-colors"
                >
                  Sau
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Ngăn trượt xem chi tiết giao dịch & sửa danh mục (Detail Drawer) */}
      {selectedTx && (
        <div
          className="fixed inset-0 z-50 bg-boulder-mustkivi/40 backdrop-blur-[1px] flex justify-end"
          onClick={() => setSelectedTx(null)}
        >
          <div
            className="w-full max-w-lg bg-boulder-ehakivi h-full shadow-2xl border-l border-boulder-hellamaa flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Drawer Header */}
            <div className="px-6 py-5 border-b border-boulder-hellamaa flex items-center justify-between bg-boulder-pahkla">
              <div>
                <p className="font-mono text-[11px] font-semibold text-estonia-blue">
                  GIAO DỊCH #{selectedTx.transaction_id} • {selectedTx.source_type}
                </p>
                <h3 className="font-display font-bold text-lg text-boulder-mustkivi mt-0.5">
                  Chi tiết Đối soát Dòng tiền
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedTx(null)}
                className="p-2 rounded-full hover:bg-boulder-hellamaa/50 text-boulder-majakivi transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Drawer Body */}
            <div className="flex-1 overflow-y-auto p-6 space-y-5 text-sm">
              {/* Số tiền & trạng thái */}
              <div className="p-5 rounded-limestone bg-boulder-pahkla border border-boulder-hellamaa">
                <p className="text-xs font-semibold text-boulder-kabelikivi uppercase tracking-wider">Số tiền giao dịch</p>
                <div
                  className={`font-display text-3xl font-bold mt-1 tabular-nums-vnd ${
                    selectedTx.direction === 'INCOME' ? 'text-emerald-700' : 'text-rose-700'
                  }`}
                >
                  {formatVnd(selectedTx.amount, true)}
                </div>
                <p className="text-xs text-boulder-majakivi mt-2 font-mono">
                  {formatDateVN(selectedTx.full_date)} lúc {String(selectedTx.hour).padStart(2, '0')}:00 ({selectedTx.day_name})
                </p>
                {selectedTx.balance_after !== null && selectedTx.balance_after !== undefined && (
                  <div className="mt-3 pt-3 border-t border-boulder-hellamaa/80 flex items-center justify-between text-xs">
                    <span className="text-boulder-kabelikivi font-semibold">Số dư sau giao dịch</span>
                    <span className="font-mono font-bold text-estonia-blue tabular-nums-vnd">
                      {formatVnd(selectedTx.balance_after)}
                    </span>
                  </div>
                )}
              </div>

              {selectedTx.is_anomaly && (
                <div className="p-4 rounded-xl bg-estonia-haapsalu border border-[#E5CFA0] text-xs text-boulder-mustkivi flex items-start gap-2.5">
                  <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold">AI đánh dấu giao dịch bất thường (Điểm: {selectedTx.anomaly_score})</p>
                    <p className="mt-0.5 text-boulder-majakivi">
                      Số tiền lệch đáng kể so với lịch sử chi tiêu cùng danh mục của bạn — hãy kiểm tra đối soát bên dưới.
                    </p>
                  </div>
                </div>
              )}

              {/* Thông tin đối tác & tài khoản */}
              <div className="space-y-2.5 text-xs">
                <h4 className="font-display font-bold text-boulder-mustkivi uppercase tracking-wider text-[11px]">
                  Thông tin Đối tác & Tài khoản
                </h4>
                <div className="rounded-xl border border-boulder-hellamaa divide-y divide-boulder-pahkla">
                  <div className="px-4 py-2.5 flex justify-between gap-4">
                    <span className="text-boulder-kabelikivi">Đối tác</span>
                    <span className="font-semibold text-boulder-mustkivi text-right">{selectedTx.counterparty_name}</span>
                  </div>
                  <div className="px-4 py-2.5 flex justify-between gap-4">
                    <span className="text-boulder-kabelikivi">STK đối tác (đã che)</span>
                    <span className="font-mono font-semibold text-boulder-mustkivi">{selectedTx.counterparty_account_mask}</span>
                  </div>
                  {selectedTx.counterparty_bank && (
                    <div className="px-4 py-2.5 flex justify-between gap-4">
                      <span className="text-boulder-kabelikivi">Ngân hàng đối tác</span>
                      <span className="font-semibold text-boulder-mustkivi">{selectedTx.counterparty_bank}</span>
                    </div>
                  )}
                  <div className="px-4 py-2.5 flex justify-between gap-4">
                    <span className="text-boulder-kabelikivi">Tài khoản nguồn</span>
                    <span className="font-semibold text-boulder-mustkivi">
                      {selectedTx.account_name} ({selectedTx.bank_name})
                    </span>
                  </div>
                  {selectedTx.reference_code && (
                    <div className="px-4 py-2.5 flex justify-between gap-4">
                      <span className="text-boulder-kabelikivi">Mã tham chiếu</span>
                      <span className="font-mono text-boulder-mustkivi">{selectedTx.reference_code}</span>
                    </div>
                  )}
                  {selectedTx.sender_bank_name && (
                    <div className="px-4 py-2.5 flex justify-between gap-4">
                      <span className="text-boulder-kabelikivi">Ngân hàng gửi (OCR)</span>
                      <span className="font-semibold text-boulder-mustkivi">
                        {selectedTx.sender_bank_name} {selectedTx.sender_account_number ? `• ${selectedTx.sender_account_number}` : ''}
                      </span>
                    </div>
                  )}
                  {selectedTx.receiver_bank_name && (
                    <div className="px-4 py-2.5 flex justify-between gap-4">
                      <span className="text-boulder-kabelikivi">Ngân hàng nhận (OCR)</span>
                      <span className="font-semibold text-boulder-mustkivi">
                        {selectedTx.receiver_bank_name} {selectedTx.receiver_account_number ? `• ${selectedTx.receiver_account_number}` : ''}
                      </span>
                    </div>
                  )}
                  {selectedTx.transaction_status && (
                    <div className="px-4 py-2.5 flex justify-between gap-4">
                      <span className="text-boulder-kabelikivi">Trạng thái biên lai</span>
                      <span className="font-semibold text-emerald-700">{selectedTx.transaction_status}</span>
                    </div>
                  )}
                </div>
              </div>

              {/* Nội dung chuẩn hóa & Nội dung gốc */}
              <div className="space-y-2 text-xs">
                <h4 className="font-display font-bold text-boulder-mustkivi uppercase tracking-wider text-[11px]">
                  Nội dung sao kê gốc
                </h4>
                <div className="p-3.5 rounded-xl bg-boulder-pahkla border border-boulder-hellamaa font-mono text-[11px] text-boulder-majakivi whitespace-pre-wrap break-words">
                  {selectedTx.raw_description}
                </div>
              </div>

              {/* Sửa nhanh Danh mục AI & Dạy AI học (Human-in-the-Loop) */}
              <div className="p-4 rounded-limestone border border-estonia-blue/30 bg-estonia-parnu/25 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="font-display font-bold text-xs text-estonia-blue uppercase tracking-wider">
                    Điều chỉnh Danh mục & Dạy AI học
                  </h4>
                  <Link to="/categories" className="text-[11px] font-semibold text-estonia-blue hover:underline">
                    Xem quy tắc AI →
                  </Link>
                </div>
                <p className="text-xs text-boulder-majakivi">
                  Sửa danh mục cho giao dịch này và tùy chọn dạy AI ghi nhớ quy tắc riêng cho các giao dịch SePay/CSV/OCR sau này:
                </p>
                <div className="flex gap-2">
                  <select
                    value={editCategoryId}
                    onChange={(e) => setEditCategoryId(e.target.value)}
                    className="flex-1 px-3 py-2 text-xs font-medium border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                  >
                    {categories.map((c) => (
                      <option key={c.category_id} value={c.category_id}>
                        {c.category_name} ({c.parent_category})
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={handleSaveCategory}
                    disabled={savingCategory || (!rememberRule && Number(editCategoryId) === selectedTx.category_id)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-50 text-white text-xs font-semibold transition-colors"
                  >
                    <Save className="w-3.5 h-3.5" />
                    {savingCategory ? 'Đang lưu...' : 'Lưu'}
                  </button>
                </div>

                <label className="flex items-center gap-2 text-xs font-semibold text-boulder-mustkivi cursor-pointer pt-1">
                  <input
                    type="checkbox"
                    checked={rememberRule}
                    onChange={(e) => setRememberRule(e.target.checked)}
                    className="w-4 h-4 accent-estonia-blue"
                  />
                  <span>Ghi nhớ quy tắc này cho AI các lần sau (Human-in-the-Loop)</span>
                </label>

                {rememberRule && (
                  <div className="p-3 rounded-xl bg-boulder-ehakivi border border-boulder-hellamaa space-y-2.5 text-xs">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <div>
                        <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">
                          Khớp theo trường
                        </label>
                        <select
                          value={ruleField}
                          onChange={(e) => {
                            const nextField = e.target.value
                            setRuleField(nextField)
                            if (
                              nextField === 'COUNTERPARTY' &&
                              selectedTx.counterparty_name &&
                              selectedTx.counterparty_name !== 'Khác / Cá nhân'
                            ) {
                              setRulePattern(selectedTx.counterparty_name)
                            } else if (nextField === 'DESCRIPTION') {
                              setRulePattern((selectedTx.clean_description || selectedTx.raw_description || '').slice(0, 60))
                            }
                          }}
                          className="w-full px-2.5 py-1.5 text-xs font-medium border border-boulder-hellamaa rounded-lg bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                        >
                          <option value="COUNTERPARTY">Tên đối tác</option>
                          <option value="DESCRIPTION">Nội dung giao dịch</option>
                          <option value="ANY">Cả đối tác & nội dung</option>
                        </select>
                      </div>
                      <div>
                        <label className="block text-[11px] font-semibold text-boulder-kabelikivi mb-1">
                          Từ khóa nhận diện (không phân biệt dấu)
                        </label>
                        <input
                          type="text"
                          value={rulePattern}
                          onChange={(e) => setRulePattern(e.target.value)}
                          placeholder="VD: HA KIEU LIEN, tien tro..."
                          className="w-full px-2.5 py-1.5 text-xs font-mono border border-boulder-hellamaa rounded-lg bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                        />
                      </div>
                    </div>

                    <label className="flex items-center gap-2 text-xs text-boulder-majakivi cursor-pointer">
                      <input
                        type="checkbox"
                        checked={applyToExisting}
                        onChange={(e) => setApplyToExisting(e.target.checked)}
                        className="w-3.5 h-3.5 accent-estonia-blue"
                      />
                      <span>Áp dụng ngay cho tất cả giao dịch cũ khớp quy tắc này</span>
                    </label>
                  </div>
                )}

                {saveNotice && (
                  <p className="text-xs font-semibold text-emerald-700 inline-flex items-center gap-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    <span>{saveNotice}</span>
                  </p>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
