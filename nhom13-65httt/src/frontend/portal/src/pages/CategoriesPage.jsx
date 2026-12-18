import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Pencil,
  Play,
  Plus,
  RotateCcw,
  Save,
  Tags,
  Trash2,
  X,
} from 'lucide-react'
import api from '../api/client'
import BrokenLine from '../components/brand/BrokenLine'

const PARENT_OPTIONS = {
  EXPENSE: ['Thiết yếu', 'Linh hoạt', 'Tiết kiệm / Đầu tư', 'Khác'],
  INCOME: ['Thu nhập', 'Khác'],
}

function formatVnd(val) {
  if (val === null || val === undefined) return '0 đ'
  return Number(val).toLocaleString('vi-VN') + ' đ'
}

export default function CategoriesPage() {
  const [items, setItems] = useState([])
  const [summary, setSummary] = useState({
    total_active: 0,
    expense_count: 0,
    income_count: 0,
    custom_count: 0,
    total_monthly_budget: 0,
  })
  const [loading, setLoading] = useState(true)
  const [includeInactive, setIncludeInactive] = useState(false)
  const [filterTab, setFilterTab] = useState('ALL')
  const [notice, setNotice] = useState(null)

  // Modal Thêm / Sửa
  const [formOpen, setFormOpen] = useState(false)
  const [editingCat, setEditingCat] = useState(null)
  const [catName, setCatName] = useState('')
  const [catType, setCatType] = useState('EXPENSE')
  const [parentCat, setParentCat] = useState('Linh hoạt')
  const [monthlyBudget, setMonthlyBudget] = useState('')
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  // Modal Xóa an toàn
  const [deletingCat, setDeletingCat] = useState(null)
  const [replacementId, setReplacementId] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  // Quy tắc AI học từ người dùng (Human-in-the-Loop)
  const [rules, setRules] = useState([])
  const [rulesHits, setRulesHits] = useState(0)
  const [ruleModalOpen, setRuleModalOpen] = useState(false)
  const [newRuleField, setNewRuleField] = useState('COUNTERPARTY')
  const [newRulePattern, setNewRulePattern] = useState('')
  const [newRuleDirection, setNewRuleDirection] = useState('EXPENSE')
  const [newRuleCatId, setNewRuleCatId] = useState('')
  const [newRuleApplyExisting, setNewRuleApplyExisting] = useState(true)
  const [savingRule, setSavingRule] = useState(false)
  const [ruleError, setRuleError] = useState('')
  const [applyingRuleId, setApplyingRuleId] = useState(null)

  const loadRules = useCallback(async () => {
    try {
      const res = await api.get('/categories/rules')
      setRules(res.data.items || [])
      setRulesHits(Number(res.data.total_hits || 0))
    } catch (err) {
      console.error(err)
    }
  }, [])

  const loadCategories = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/categories', {
        params: { include_inactive: includeInactive },
      })
      setItems(res.data.items || [])
      setSummary(res.data.summary || {})
    } catch (err) {
      setNotice({ type: 'error', text: err.response?.data?.detail || 'Không thể tải danh sách danh mục.' })
    } finally {
      setLoading(false)
    }
  }, [includeInactive])

  useEffect(() => {
    loadCategories()
    loadRules()
  }, [loadCategories, loadRules])

  const openCreateRuleModal = () => {
    setNewRuleField('COUNTERPARTY')
    setNewRulePattern('')
    setNewRuleDirection('EXPENSE')
    const firstActive = items.find((c) => c.is_active)
    setNewRuleCatId(firstActive ? String(firstActive.category_id) : '')
    setNewRuleApplyExisting(true)
    setRuleError('')
    setRuleModalOpen(true)
  }

  const handleSaveRule = async (e) => {
    e.preventDefault()
    if (newRulePattern.trim().length < 2) {
      setRuleError('Từ khóa quy tắc cần ít nhất 2 ký tự.')
      return
    }
    if (!newRuleCatId) {
      setRuleError('Vui lòng chọn danh mục đích.')
      return
    }
    setSavingRule(true)
    setRuleError('')
    try {
      const res = await api.post('/categories/rules', {
        match_field: newRuleField,
        match_pattern: newRulePattern.trim(),
        category_id: Number(newRuleCatId),
        direction: newRuleDirection === 'ALL' ? null : newRuleDirection,
        apply_to_existing: newRuleApplyExisting,
      })
      setNotice({ type: 'success', text: res.data.message || 'Đã lưu quy tắc AI cá nhân!' })
      setRuleModalOpen(false)
      loadRules()
      loadCategories()
    } catch (err) {
      setRuleError(err.response?.data?.detail || 'Không thể lưu quy tắc AI.')
    } finally {
      setSavingRule(false)
    }
  }

  const handleApplyRule = async (ruleId) => {
    setApplyingRuleId(ruleId)
    try {
      const res = await api.post(`/categories/rules/${ruleId}/apply`)
      setNotice({ type: 'success', text: res.data.message })
      loadRules()
      loadCategories()
    } catch (err) {
      setNotice({ type: 'error', text: err.response?.data?.detail || 'Không thể áp dụng quy tắc.' })
    } finally {
      setApplyingRuleId(null)
    }
  }

  const handleDeleteRule = async (ruleId) => {
    try {
      const res = await api.delete(`/categories/rules/${ruleId}`)
      setNotice({ type: 'success', text: res.data.message || 'Đã xóa quy tắc AI.' })
      loadRules()
    } catch (err) {
      setNotice({ type: 'error', text: err.response?.data?.detail || 'Không thể xóa quy tắc.' })
    }
  }

  const openCreateModal = () => {
    setEditingCat(null)
    setCatName('')
    setCatType('EXPENSE')
    setParentCat('Linh hoạt')
    setMonthlyBudget('')
    setFormError('')
    setFormOpen(true)
  }

  const openEditModal = (cat) => {
    setEditingCat(cat)
    setCatName(cat.category_name || '')
    setCatType(cat.category_type || 'EXPENSE')
    setParentCat(cat.parent_category || (cat.category_type === 'INCOME' ? 'Thu nhập' : 'Linh hoạt'))
    setMonthlyBudget(cat.monthly_budget ? String(Math.round(cat.monthly_budget)) : '')
    setFormError('')
    setFormOpen(true)
  }

  const handleTypeChange = (nextType) => {
    setCatType(nextType)
    const allowed = PARENT_OPTIONS[nextType] || PARENT_OPTIONS.EXPENSE
    if (!allowed.includes(parentCat)) {
      setParentCat(allowed[0])
    }
    if (nextType === 'INCOME') {
      setMonthlyBudget('0')
    }
  }

  const handleSaveForm = async (e) => {
    e.preventDefault()
    if (!catName.trim()) {
      setFormError('Vui lòng nhập tên danh mục.')
      return
    }
    const cleanBudget = Number((monthlyBudget || '0').replace(/[^\d]/g, '') || 0)

    setSaving(true)
    setFormError('')
    try {
      const body = {
        category_name: catName.trim(),
        parent_category: parentCat.trim() || 'Linh hoạt',
        category_type: catType,
        monthly_budget: catType === 'INCOME' ? 0 : cleanBudget,
      }
      const res = editingCat
        ? await api.put(`/categories/${editingCat.category_id}`, body)
        : await api.post('/categories', body)
      setNotice({ type: 'success', text: res.data.message || 'Đã lưu danh mục thành công!' })
      setFormOpen(false)
      loadCategories()
    } catch (err) {
      setFormError(err.response?.data?.detail || 'Không thể lưu danh mục.')
    } finally {
      setSaving(false)
    }
  }

  const openDeleteModal = (cat) => {
    setDeletingCat(cat)
    setDeleteError('')
    const fallback = items.find(
      (c) => c.is_active && c.category_id !== cat.category_id && c.category_type === cat.category_type
    ) || items.find((c) => c.is_active && c.category_id !== cat.category_id)
    setReplacementId(fallback ? String(fallback.category_id) : '')
  }

  const handleConfirmDelete = async () => {
    if (!deletingCat) return
    setDeleting(true)
    setDeleteError('')
    try {
      const params = {}
      if (deletingCat.tx_count > 0 && replacementId) {
        params.replacement_category_id = Number(replacementId)
      }
      const res = await api.delete(`/categories/${deletingCat.category_id}`, { params })
      setNotice({ type: 'success', text: res.data.message || 'Đã xóa danh mục.' })
      setDeletingCat(null)
      loadCategories()
    } catch (err) {
      setDeleteError(err.response?.data?.detail || 'Không thể xóa danh mục.')
    } finally {
      setDeleting(false)
    }
  }

  const handleRestore = async (cat) => {
    try {
      const res = await api.post(`/categories/${cat.category_id}/restore`)
      setNotice({ type: 'success', text: res.data.message || 'Đã khôi phục danh mục.' })
      loadCategories()
    } catch (err) {
      setNotice({ type: 'error', text: err.response?.data?.detail || 'Không thể khôi phục danh mục.' })
    }
  }

  const filteredItems = items.filter((c) => {
    if (filterTab === 'EXPENSE') return c.category_type === 'EXPENSE'
    if (filterTab === 'INCOME') return c.category_type === 'INCOME'
    if (filterTab === 'CUSTOM') return !c.is_system
    return true
  })

  const replacementChoices = deletingCat
    ? items.filter((c) => c.is_active && c.category_id !== deletingCat.category_id)
    : []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="text-left">
          <p className="text-xs font-semibold uppercase tracking-widest text-estonia-blue mb-1">
            Tùy chỉnh phân loại & hạn mức cá nhân
          </p>
          <h2 className="font-display font-bold text-2xl sm:text-3xl tracking-tight text-boulder-mustkivi">
            Quản lý Danh mục & Ngân sách
          </h2>
          <div className="mt-2 mb-2">
            <BrokenLine color="#0030DE" className="w-32 h-2.5" strokeWidth={2.5} />
          </div>
          <p className="text-xs text-boulder-kabelikivi">
            Thêm danh mục riêng, chỉnh sửa tên & hạn mức ngân sách tháng hoặc ẩn/xóa danh mục không dùng. Thay đổi đồng bộ ngay với Sổ Dòng tiền & Superset BI.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setIncludeInactive((prev) => !prev)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-boulder-ehakivi border border-boulder-hellamaa hover:border-estonia-blue text-xs font-semibold text-boulder-mustkivi transition-colors"
          >
            {includeInactive ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            {includeInactive ? 'Ẩn danh mục đã xóa' : 'Xem danh mục đã ẩn'}
          </button>

          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
          >
            <Plus className="w-4 h-4" />
            Thêm danh mục mới
          </button>
        </div>
      </div>

      {notice && (
        <div
          className={`p-3.5 rounded-limestone border text-xs font-medium flex items-center justify-between gap-3 ${
            notice.type === 'error'
              ? 'bg-rose-50 border-rose-200 text-rose-800'
              : 'bg-emerald-50 border-emerald-200 text-emerald-900'
          }`}
        >
          <div className="flex items-center gap-2">
            {notice.type === 'error' ? (
              <AlertTriangle className="w-4 h-4 shrink-0" />
            ) : (
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            )}
            <span>{notice.text}</span>
          </div>
          <button type="button" onClick={() => setNotice(null)} className="opacity-70 hover:opacity-100">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* 4 Thẻ tổng quan */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-estonia-blue text-white p-5 rounded-limestone border border-estonia-blue">
          <div className="flex items-center justify-between text-xs font-semibold text-estonia-parnu mb-2">
            <span>DANH MỤC ĐANG DÙNG</span>
            <Tags className="w-4 h-4 text-estonia-narva" />
          </div>
          <div className="font-display text-2xl font-bold tabular-nums-vnd">{summary.total_active || 0}</div>
          <p className="text-xs text-estonia-parnu mt-1">
            Gồm <strong>{summary.custom_count || 0}</strong> danh mục do bạn tự tạo
          </p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="text-xs font-semibold text-boulder-kabelikivi mb-2">DANH MỤC CHI TIÊU</div>
          <div className="font-display text-2xl font-bold text-rose-700 tabular-nums-vnd">{summary.expense_count || 0}</div>
          <p className="text-xs text-boulder-kabelikivi mt-1">Thiết yếu, Linh hoạt & Tiết kiệm</p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="text-xs font-semibold text-boulder-kabelikivi mb-2">DANH MỤC THU NHẬP</div>
          <div className="font-display text-2xl font-bold text-emerald-700 tabular-nums-vnd">{summary.income_count || 0}</div>
          <p className="text-xs text-boulder-kabelikivi mt-1">Lương, Thưởng, Cổ tức & Tự tạo</p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="text-xs font-semibold text-boulder-kabelikivi mb-2">TỔNG NGÂN SÁCH THÁNG</div>
          <div className="font-display text-xl font-bold text-estonia-blue tabular-nums-vnd">
            {formatVnd(summary.total_monthly_budget || 0)}
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1">Tổng hạn mức các nhóm Chi tiêu</p>
        </div>
      </div>

      {/* Bộ lọc tab */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { key: 'ALL', label: `Tất cả (${items.length})` },
          { key: 'EXPENSE', label: 'Chi tiêu' },
          { key: 'INCOME', label: 'Thu nhập' },
          { key: 'CUSTOM', label: 'Danh mục tự tạo' },
        ].map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => setFilterTab(tab.key)}
            className={`px-4 py-2 rounded-full text-xs font-semibold transition-colors ${
              filterTab === tab.key
                ? 'bg-estonia-blue text-white'
                : 'bg-boulder-ehakivi border border-boulder-hellamaa text-boulder-majakivi hover:border-estonia-blue hover:text-estonia-blue'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Bảng danh mục */}
      <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa overflow-hidden">
        {loading ? (
          <div className="py-16 flex flex-col items-center justify-center gap-3 text-boulder-kabelikivi">
            <Loader2 className="w-6 h-6 animate-spin text-estonia-blue" />
            <span className="text-xs font-medium">Đang tải danh mục phân loại...</span>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="py-14 text-center text-xs text-boulder-kabelikivi space-y-3">
            <p>Chưa có danh mục nào trong nhóm lọc này.</p>
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-estonia-blue text-white font-semibold"
            >
              <Plus className="w-3.5 h-3.5" />
              Thêm danh mục mới
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead className="bg-boulder-pahkla text-boulder-majakivi border-b border-boulder-hellamaa">
                <tr>
                  <th className="px-4 py-3 text-left font-semibold">Tên danh mục</th>
                  <th className="px-4 py-3 text-left font-semibold">Nhóm cha</th>
                  <th className="px-4 py-3 text-left font-semibold">Loại</th>
                  <th className="px-4 py-3 text-right font-semibold">Hạn mức tháng</th>
                  <th className="px-4 py-3 text-right font-semibold">Giao dịch của bạn</th>
                  <th className="px-4 py-3 text-right font-semibold">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-boulder-pahkla">
                {filteredItems.map((cat) => (
                  <tr key={cat.category_id} className={!cat.is_active ? 'opacity-55 bg-boulder-pahkla/40' : 'hover:bg-estonia-parnu/20'}>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-semibold text-boulder-mustkivi">{cat.category_name}</span>
                        {cat.is_system ? (
                          <span className="px-2 py-0.5 rounded-full bg-boulder-pahkla text-boulder-kabelikivi text-[10px] font-semibold">
                            Mặc định
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 rounded-full bg-estonia-parnu text-estonia-blue text-[10px] font-semibold">
                            Tự tạo
                          </span>
                        )}
                        {!cat.is_active && (
                          <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[10px] font-semibold">
                            Đã ẩn
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="px-4 py-3.5 text-boulder-majakivi font-medium">{cat.parent_category}</td>

                    <td className="px-4 py-3.5">
                      {cat.category_type === 'INCOME' ? (
                        <span className="px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-semibold">
                          Thu nhập
                        </span>
                      ) : (
                        <span className="px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-[11px] font-semibold">
                          Chi tiêu
                        </span>
                      )}
                    </td>

                    <td className="px-4 py-3.5 text-right font-mono font-semibold text-boulder-mustkivi tabular-nums-vnd">
                      {cat.category_type === 'INCOME' ? '—' : formatVnd(cat.monthly_budget)}
                    </td>

                    <td className="px-4 py-3.5 text-right tabular-nums-vnd">
                      <div className="font-semibold text-boulder-mustkivi">{cat.tx_count} GD</div>
                      {cat.total_amount > 0 && (
                        <div className="text-[11px] font-mono text-boulder-kabelikivi">{formatVnd(cat.total_amount)}</div>
                      )}
                    </td>

                    <td className="px-4 py-3.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        {cat.is_active ? (
                          <>
                            <button
                              type="button"
                              onClick={() => openEditModal(cat)}
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-boulder-pahkla hover:bg-estonia-parnu text-boulder-mustkivi hover:text-estonia-blue font-semibold transition-colors"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                              Sửa
                            </button>
                            {cat.can_delete && (
                              <button
                                type="button"
                                onClick={() => openDeleteModal(cat)}
                                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold transition-colors"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                                Xóa
                              </button>
                            )}
                          </>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleRestore(cat)}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-estonia-parnu hover:bg-estonia-blue text-estonia-blue hover:text-white font-semibold transition-colors"
                          >
                            <RotateCcw className="w-3.5 h-3.5" />
                            Khôi phục
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Khu vực Quy tắc AI học từ người dùng (Human-in-the-Loop) */}
      <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa overflow-hidden">
        <div className="px-5 py-4 bg-boulder-pahkla border-b border-boulder-hellamaa flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-estonia-blue text-white flex items-center justify-center shrink-0">
              <Brain className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-display font-bold text-sm text-boulder-mustkivi">
                Quy tắc AI đã học từ bạn (Human-in-the-Loop)
              </h3>
              <p className="text-xs text-boulder-kabelikivi">
                Ưu tiên cao nhất (Tầng 0) cho mọi giao dịch SePay, CSV, Email & OCR mới • Đã học{' '}
                <strong>{rules.length}</strong> quy tắc ({rulesHits} lượt phân loại tự động)
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={openCreateRuleModal}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-boulder-mustkivi hover:bg-estonia-blue text-white text-xs font-semibold transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            Thêm quy tắc AI
          </button>
        </div>

        {rules.length === 0 ? (
          <div className="py-10 px-6 text-center text-xs text-boulder-kabelikivi space-y-2">
            <p>
              Chưa có quy tắc cá nhân nào. Khi bạn sửa danh mục 1 giao dịch trong <strong>Chi tiết Dòng tiền</strong> và tích{' '}
              <em>“Ghi nhớ quy tắc cho AI”</em>, quy tắc sẽ xuất hiện tại đây!
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead className="bg-boulder-pahkla/60 text-boulder-majakivi border-b border-boulder-hellamaa">
                <tr>
                  <th className="px-4 py-3 text-left font-semibold">Từ khóa nhận diện</th>
                  <th className="px-4 py-3 text-left font-semibold">Phạm vi khớp</th>
                  <th className="px-4 py-3 text-left font-semibold">Chiều</th>
                  <th className="px-4 py-3 text-left font-semibold">Tự gán Danh mục</th>
                  <th className="px-4 py-3 text-right font-semibold">Số lần khớp</th>
                  <th className="px-4 py-3 text-right font-semibold">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-boulder-pahkla">
                {rules.map((r) => (
                  <tr key={r.rule_id} className="hover:bg-estonia-parnu/20">
                    <td className="px-4 py-3 font-mono font-semibold text-boulder-mustkivi">{r.match_pattern}</td>
                    <td className="px-4 py-3 text-boulder-majakivi">
                      {r.match_field === 'COUNTERPARTY'
                        ? 'Tên đối tác'
                        : r.match_field === 'DESCRIPTION'
                        ? 'Nội dung GD'
                        : 'Cả hai'}
                    </td>
                    <td className="px-4 py-3">
                      {r.direction === 'INCOME'
                        ? 'Tiền vào (+)'
                        : r.direction === 'EXPENSE'
                        ? 'Tiền ra (-)'
                        : r.direction === 'TRANSFER'
                        ? 'Nội bộ'
                        : 'Mọi chiều'}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-lg bg-estonia-parnu/70 text-estonia-blue font-semibold">
                        {r.category_name}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono font-semibold text-boulder-mustkivi tabular-nums-vnd">
                      {r.hit_count} lần
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleApplyRule(r.rule_id)}
                          disabled={applyingRuleId === r.rule_id}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-estonia-parnu/70 hover:bg-estonia-blue text-estonia-blue hover:text-white font-semibold transition-colors"
                        >
                          <Play className="w-3 h-3" />
                          {applyingRuleId === r.rule_id ? 'Đang áp dụng...' : 'Áp dụng GD cũ'}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteRule(r.rule_id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold transition-colors"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal Thêm Quy tắc AI thủ công */}
      {ruleModalOpen && (
        <div className="fixed inset-0 z-50 bg-boulder-mustkivi/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa w-full max-w-md p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-lg text-boulder-mustkivi">Dạy AI Quy tắc Phân loại Mới</h3>
              <button
                type="button"
                onClick={() => setRuleModalOpen(false)}
                className="p-1.5 rounded-lg hover:bg-boulder-pahkla text-boulder-kabelikivi"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveRule} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">
                  Từ khóa đối tác hoặc nội dung *
                </label>
                <input
                  type="text"
                  value={newRulePattern}
                  onChange={(e) => setNewRulePattern(e.target.value)}
                  placeholder="VD: HA KIEU LIEN, tiền trọ, cafe..."
                  className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Phạm vi khớp</label>
                  <select
                    value={newRuleField}
                    onChange={(e) => setNewRuleField(e.target.value)}
                    className="w-full px-3 py-2.5 text-xs font-semibold border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                  >
                    <option value="COUNTERPARTY">Tên đối tác</option>
                    <option value="DESCRIPTION">Nội dung giao dịch</option>
                    <option value="ANY">Cả hai</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Chiều giao dịch</label>
                  <select
                    value={newRuleDirection}
                    onChange={(e) => setNewRuleDirection(e.target.value)}
                    className="w-full px-3 py-2.5 text-xs font-semibold border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                  >
                    <option value="EXPENSE">Chỉ tiền ra (-)</option>
                    <option value="INCOME">Chỉ tiền vào (+)</option>
                    <option value="ALL">Mọi chiều</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Tự động gán vào danh mục *</label>
                <select
                  value={newRuleCatId}
                  onChange={(e) => setNewRuleCatId(e.target.value)}
                  className="w-full px-3 py-2.5 text-xs font-semibold border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                >
                  {items
                    .filter((c) => c.is_active)
                    .map((c) => (
                      <option key={c.category_id} value={c.category_id}>
                        {c.category_name} ({c.parent_category})
                      </option>
                    ))}
                </select>
              </div>

              <label className="flex items-center gap-2 text-xs text-boulder-majakivi cursor-pointer">
                <input
                  type="checkbox"
                  checked={newRuleApplyExisting}
                  onChange={(e) => setNewRuleApplyExisting(e.target.checked)}
                  className="w-4 h-4 accent-estonia-blue"
                />
                <span>Áp dụng ngay cho tất cả giao dịch cũ khớp quy tắc này</span>
              </label>

              {ruleError && <p className="text-xs font-medium text-rose-600">{ruleError}</p>}

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setRuleModalOpen(false)}
                  className="px-4 py-2 rounded-full bg-boulder-pahkla text-boulder-majakivi text-xs font-semibold"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={savingRule}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-60 text-white text-xs font-semibold transition-colors"
                >
                  <Save className="w-3.5 h-3.5" />
                  {savingRule ? 'Đang lưu...' : 'Lưu quy tắc AI'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Thêm / Sửa Danh mục */}
      {formOpen && (
        <div className="fixed inset-0 z-50 bg-boulder-mustkivi/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa w-full max-w-md p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-lg text-boulder-mustkivi">
                {editingCat ? 'Chỉnh sửa danh mục' : 'Thêm danh mục mới'}
              </h3>
              <button
                type="button"
                onClick={() => setFormOpen(false)}
                className="p-1.5 rounded-lg hover:bg-boulder-pahkla text-boulder-kabelikivi"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveForm} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Tên danh mục *</label>
                <input
                  type="text"
                  value={catName}
                  onChange={(e) => setCatName(e.target.value)}
                  placeholder="VD: Thú cưng, Học phí, Quà biếu gia đình..."
                  className="w-full px-3.5 py-2.5 text-sm border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Loại danh mục</label>
                  <select
                    value={catType}
                    onChange={(e) => handleTypeChange(e.target.value)}
                    disabled={editingCat && !editingCat.can_delete}
                    className="w-full px-3 py-2.5 text-xs font-semibold border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                  >
                    <option value="EXPENSE">Chi tiêu (EXPENSE)</option>
                    <option value="INCOME">Thu nhập (INCOME)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Nhóm cha</label>
                  <select
                    value={parentCat}
                    onChange={(e) => setParentCat(e.target.value)}
                    className="w-full px-3 py-2.5 text-xs font-semibold border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                  >
                    {(PARENT_OPTIONS[catType] || PARENT_OPTIONS.EXPENSE).map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {catType === 'EXPENSE' && (
                <div>
                  <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">
                    Hạn mức ngân sách tháng (VND)
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={monthlyBudget}
                    onChange={(e) => setMonthlyBudget(e.target.value)}
                    placeholder="VD: 1500000"
                    className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue focus:ring-2 focus:ring-estonia-parnu"
                  />
                </div>
              )}

              {formError && <p className="text-xs font-medium text-rose-600">{formError}</p>}

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setFormOpen(false)}
                  className="px-4 py-2 rounded-full bg-boulder-pahkla text-boulder-majakivi text-xs font-semibold"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-60 text-white text-xs font-semibold transition-colors"
                >
                  <Save className="w-3.5 h-3.5" />
                  {saving ? 'Đang lưu...' : editingCat ? 'Lưu thay đổi' : 'Tạo danh mục'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Xóa an toàn */}
      {deletingCat && (
        <div className="fixed inset-0 z-50 bg-boulder-mustkivi/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa w-full max-w-md p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-lg text-boulder-mustkivi">
                Xóa danh mục “{deletingCat.category_name}”
              </h3>
              <button
                type="button"
                onClick={() => setDeletingCat(null)}
                className="p-1.5 rounded-lg hover:bg-boulder-pahkla text-boulder-kabelikivi"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {deletingCat.tx_count > 0 ? (
              <div className="space-y-3 text-xs text-boulder-majakivi">
                <p className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900">
                  Danh mục này đang chứa <strong>{deletingCat.tx_count} giao dịch</strong> của bạn. Hãy chọn danh mục thay thế để chuyển toàn bộ giao dịch sang trước khi xóa:
                </p>
                <select
                  value={replacementId}
                  onChange={(e) => setReplacementId(e.target.value)}
                  className="w-full px-3 py-2.5 text-xs font-semibold border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                >
                  {replacementChoices.map((c) => (
                    <option key={c.category_id} value={c.category_id}>
                      {c.category_name} ({c.parent_category})
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <p className="text-xs text-boulder-majakivi">
                {deletingCat.is_system
                  ? 'Đây là danh mục mặc định hệ thống — thao tác này sẽ ẩn danh mục khỏi danh sách và bạn có thể khôi phục bất kỳ lúc nào.'
                  : 'Danh mục tự tạo này chưa có giao dịch nào và sẽ được xóa vĩnh viễn.'}
              </p>
            )}

            {deleteError && <p className="text-xs font-medium text-rose-600">{deleteError}</p>}

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setDeletingCat(null)}
                className="px-4 py-2 rounded-full bg-boulder-pahkla text-boulder-majakivi text-xs font-semibold"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deleting || (deletingCat.tx_count > 0 && !replacementId)}
                className="inline-flex items-center gap-1.5 px-5 py-2 rounded-full bg-rose-600 hover:bg-rose-700 disabled:opacity-60 text-white text-xs font-semibold transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
                {deleting ? 'Đang xử lý...' : 'Xác nhận xóa'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
