import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowDownCircle,
  ArrowUpCircle,
  Calendar,
  CheckCircle2,
  Loader2,
  Pencil,
  PiggyBank,
  Plus,
  Save,
  Target,
  Trash2,
  TrendingUp,
  X,
} from 'lucide-react'
import api from '../api/client'
import BrokenLine from '../components/brand/BrokenLine'
import BudgetProgressPanel from '../components/planning/BudgetProgressPanel'

function formatVnd(val) {
  if (val === null || val === undefined) return '0 đ'
  return Math.round(Number(val)).toLocaleString('vi-VN') + ' đ'
}

function formatDateVN(isoDate) {
  if (!isoDate) return 'Không giới hạn'
  const parts = String(isoDate).slice(0, 10).split('-')
  if (parts.length !== 3) return isoDate
  return `${parts[2]}/${parts[1]}/${parts[0]}`
}

export default function SavingsGoalsPage() {
  const [goals, setGoals] = useState([])
  const [summary, setSummary] = useState({
    total_goals: 0,
    active_goals: 0,
    completed_goals: 0,
    total_target_amount: 0,
    total_saved_amount: 0,
    overall_progress_pct: 0,
  })
  const [pace, setPace] = useState({ avg_monthly_net_savings: 0, months_analyzed: 0 })
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState(null)

  // Modal Tạo / Sửa mục tiêu
  const [goalModalOpen, setGoalModalOpen] = useState(false)
  const [editingGoal, setEditingGoal] = useState(null)
  const [goalName, setGoalName] = useState('')
  const [targetAmount, setTargetAmount] = useState('')
  const [currentAmount, setCurrentAmount] = useState('')
  const [targetDate, setTargetDate] = useState('')
  const [notes, setNotes] = useState('')
  const [savingGoal, setSavingGoal] = useState(false)
  const [goalError, setGoalError] = useState('')

  // Modal Nạp / Rút quỹ
  const [contribGoal, setContribGoal] = useState(null)
  const [contribType, setContribType] = useState('DEPOSIT') // DEPOSIT | WITHDRAW
  const [contribAmount, setContribAmount] = useState('')
  const [contribNote, setContribNote] = useState('')
  const [savingContrib, setSavingContrib] = useState(false)
  const [contribError, setContribError] = useState('')

  const loadGoals = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/planning/goals')
      setGoals(res.data.items || [])
      setSummary(res.data.summary || {})
      setPace(res.data.savings_pace || { avg_monthly_net_savings: 0, months_analyzed: 0 })
    } catch (err) {
      setNotice({ type: 'error', text: err.response?.data?.detail || 'Không thể tải danh sách mục tiêu tiết kiệm.' })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadGoals()
  }, [loadGoals])

  const openCreateModal = () => {
    setEditingGoal(null)
    setGoalName('')
    setTargetAmount('')
    setCurrentAmount('')
    setTargetDate('')
    setNotes('')
    setGoalError('')
    setGoalModalOpen(true)
  }

  const openEditModal = (g) => {
    setEditingGoal(g)
    setGoalName(g.goal_name || '')
    setTargetAmount(String(Math.round(g.target_amount || 0)))
    setCurrentAmount(String(Math.round(g.current_amount || 0)))
    setTargetDate(g.target_date ? String(g.target_date).slice(0, 10) : '')
    setNotes(g.notes || '')
    setGoalError('')
    setGoalModalOpen(true)
  }

  const handleSaveGoal = async (e) => {
    e.preventDefault()
    const cleanTarget = Number((targetAmount || '').replace(/[^\d]/g, '') || 0)
    const cleanCurrent = Number((currentAmount || '0').replace(/[^\d]/g, '') || 0)
    if (!goalName.trim() || cleanTarget <= 0) {
      setGoalError('Vui lòng nhập tên mục tiêu và số tiền mục tiêu > 0 VND.')
      return
    }

    setSavingGoal(true)
    setGoalError('')
    try {
      const res = editingGoal
        ? await api.put(`/planning/goals/${editingGoal.goal_id}`, {
            goal_name: goalName.trim(),
            target_amount: cleanTarget,
            target_date: targetDate || '',
            notes: notes.trim(),
          })
        : await api.post('/planning/goals', {
            goal_name: goalName.trim(),
            target_amount: cleanTarget,
            current_amount: cleanCurrent,
            target_date: targetDate || null,
            notes: notes.trim() || null,
          })
      setNotice({ type: 'success', text: res.data.message || 'Đã lưu mục tiêu tiết kiệm!' })
      setGoalModalOpen(false)
      loadGoals()
    } catch (err) {
      setGoalError(err.response?.data?.detail || 'Không thể lưu mục tiêu tiết kiệm.')
    } finally {
      setSavingGoal(false)
    }
  }

  const openContribModal = (g, type = 'DEPOSIT') => {
    setContribGoal(g)
    setContribType(type)
    setContribAmount('')
    setContribNote('')
    setContribError('')
  }

  const handleSaveContrib = async (e) => {
    e.preventDefault()
    if (!contribGoal) return
    const rawVal = Number((contribAmount || '').replace(/[^\d]/g, '') || 0)
    if (rawVal <= 0) {
      setContribError('Vui lòng nhập số tiền lớn hơn 0 VND.')
      return
    }
    const signedAmt = contribType === 'WITHDRAW' ? -rawVal : rawVal
    setSavingContrib(true)
    setContribError('')
    try {
      const res = await api.post(`/planning/goals/${contribGoal.goal_id}/contribute`, {
        amount: signedAmt,
        note: contribNote.trim() || null,
      })
      setNotice({ type: 'success', text: res.data.message })
      setContribGoal(null)
      loadGoals()
    } catch (err) {
      setContribError(err.response?.data?.detail || 'Không thể cập nhật số tiền mục tiêu.')
    } finally {
      setSavingContrib(false)
    }
  }

  const handleDeleteGoal = async (g) => {
    if (!window.confirm(`Bạn có chắc muốn xóa mục tiêu "${g.goal_name}"?`)) return
    try {
      const res = await api.delete(`/planning/goals/${g.goal_id}`)
      setNotice({ type: 'success', text: res.data.message })
      loadGoals()
    } catch (err) {
      setNotice({ type: 'error', text: err.response?.data?.detail || 'Không thể xóa mục tiêu.' })
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="text-left">
          <p className="text-xs font-semibold uppercase tracking-widest text-estonia-blue mb-1">
            Hoạch định tài chính & dự báo cán đích AI
          </p>
          <h2 className="font-display font-bold text-2xl sm:text-3xl tracking-tight text-boulder-mustkivi">
            Mục tiêu Tiết kiệm & Tiến độ Ngân sách
          </h2>
          <div className="mt-2 mb-2">
            <BrokenLine color="#0030DE" className="w-32 h-2.5" strokeWidth={2.5} />
          </div>
          <p className="text-xs text-boulder-kabelikivi">
            Đặt mục tiêu tích lũy cá nhân, ghi nhận các đợt nạp/rút quỹ và giám sát hạn mức ngân sách tháng trực quan theo dữ liệu thật.
          </p>
        </div>

        <button
          type="button"
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
        >
          <Plus className="w-4 h-4" />
          Tạo mục tiêu tiết kiệm
        </button>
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

      {/* 4 Thẻ KPI tổng quan */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-estonia-blue text-white p-5 rounded-limestone border border-estonia-blue">
          <div className="flex items-center justify-between text-xs font-semibold text-estonia-parnu mb-2">
            <span>TỔNG ĐÃ TÍCH LŨY</span>
            <PiggyBank className="w-4 h-4 text-estonia-narva" />
          </div>
          <div className="font-display text-2xl font-bold tabular-nums-vnd">
            {formatVnd(summary.total_saved_amount || 0)}
          </div>
          <p className="text-xs text-estonia-parnu mt-1 font-mono">
            {summary.overall_progress_pct || 0}% / {formatVnd(summary.total_target_amount || 0)}
          </p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center justify-between text-xs font-semibold text-boulder-kabelikivi mb-2">
            <span>MỤC TIÊU ĐANG CHẠY</span>
            <Target className="w-4 h-4 text-estonia-blue" />
          </div>
          <div className="font-display text-2xl font-bold text-boulder-mustkivi tabular-nums-vnd">
            {summary.active_goals || 0}
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1">
            Đã hoàn thành: <strong className="text-emerald-700">{summary.completed_goals || 0}</strong> mục tiêu
          </p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="flex items-center justify-between text-xs font-semibold text-boulder-kabelikivi mb-2">
            <span>TỐC ĐỘ TIẾT KIỆM TB</span>
            <TrendingUp className="w-4 h-4 text-emerald-600" />
          </div>
          <div
            className={`font-display text-xl font-bold tabular-nums-vnd ${
              Number(pace.avg_monthly_net_savings || 0) >= 0 ? 'text-emerald-700' : 'text-rose-700'
            }`}
          >
            {formatVnd(pace.avg_monthly_net_savings || 0)}/tháng
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1">
            Tính từ {pace.months_analyzed || 0} tháng giao dịch thật gần nhất
          </p>
        </div>

        <div className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa">
          <div className="text-xs font-semibold text-boulder-kabelikivi mb-2">CÒN CẦN TÍCH LŨY</div>
          <div className="font-display text-xl font-bold text-estonia-blue tabular-nums-vnd">
            {formatVnd(Math.max(0, Number(summary.total_target_amount || 0) - Number(summary.total_saved_amount || 0)))}
          </div>
          <p className="text-xs text-boulder-kabelikivi mt-1">Tổng phần còn lại của mọi mục tiêu</p>
        </div>
      </div>

      {/* Danh sách Mục tiêu Tiết kiệm */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-display font-bold text-base text-boulder-mustkivi flex items-center gap-2">
            <Target className="w-4 h-4 text-estonia-blue" />
            Danh sách Mục tiêu Tiết kiệm ({goals.length})
          </h3>
        </div>

        {loading ? (
          <div className="bg-boulder-ehakivi p-12 rounded-limestone border border-boulder-hellamaa flex items-center justify-center gap-2 text-xs text-boulder-kabelikivi">
            <Loader2 className="w-5 h-5 animate-spin text-estonia-blue" />
            Đang tải mục tiêu tiết kiệm...
          </div>
        ) : goals.length === 0 ? (
          <div className="bg-boulder-ehakivi p-10 rounded-limestone border border-dashed border-boulder-hellamaa text-center space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-estonia-parnu/70 text-estonia-blue flex items-center justify-center mx-auto">
              <PiggyBank className="w-6 h-6" />
            </div>
            <h4 className="font-display font-bold text-sm text-boulder-mustkivi">Bạn chưa tạo mục tiêu tiết kiệm nào</h4>
            <p className="text-xs text-boulder-kabelikivi max-w-md mx-auto">
              Hãy tạo mục tiêu đầu tiên (ví dụ: Quỹ dự phòng 20.000.000 đ, Mua laptop 18.000.000 đ) để AI dự báo thời gian cán đích theo tốc độ tiết kiệm thực tế của bạn!
            </p>
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
            >
              <Plus className="w-4 h-4" />
              Tạo mục tiêu đầu tiên
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {goals.map((g) => {
              const isCompleted = g.status === 'COMPLETED' || g.progress_pct >= 100
              return (
                <div
                  key={g.goal_id}
                  className="bg-boulder-ehakivi p-5 rounded-limestone border border-boulder-hellamaa flex flex-col justify-between gap-4"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <h4 className="font-display font-bold text-base text-boulder-mustkivi">{g.goal_name}</h4>
                          {isCompleted ? (
                            <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[11px] font-bold">
                              ✓ Hoàn thành
                            </span>
                          ) : g.on_track ? (
                            <span className="px-2.5 py-0.5 rounded-full bg-estonia-parnu text-estonia-blue text-[11px] font-semibold">
                              Đúng tiến độ
                            </span>
                          ) : (
                            <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[11px] font-semibold">
                              Cần tăng tốc
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-boulder-kabelikivi mt-1 inline-flex items-center gap-1.5">
                          <Calendar className="w-3.5 h-3.5" />
                          Hạn đích: <strong className="font-mono">{formatDateVN(g.target_date)}</strong>
                          {g.days_left !== null && g.days_left !== undefined && !isCompleted && (
                            <span>({g.days_left >= 0 ? `còn ${g.days_left} ngày` : `quá hạn ${Math.abs(g.days_left)} ngày`})</span>
                          )}
                        </p>
                      </div>

                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => openEditModal(g)}
                          className="p-1.5 rounded-lg hover:bg-boulder-pahkla text-boulder-majakivi hover:text-estonia-blue"
                          title="Chỉnh sửa"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteGoal(g)}
                          className="p-1.5 rounded-lg hover:bg-rose-50 text-boulder-majakivi hover:text-rose-700"
                          title="Xóa mục tiêu"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* Thanh tiến độ */}
                    <div className="space-y-1.5">
                      <div className="flex items-baseline justify-between text-xs font-mono tabular-nums-vnd">
                        <span className="font-bold text-estonia-blue text-sm">{formatVnd(g.current_amount)}</span>
                        <span className="text-boulder-kabelikivi">
                          Mục tiêu: <strong className="text-boulder-mustkivi">{formatVnd(g.target_amount)}</strong> ({g.progress_pct}%)
                        </span>
                      </div>
                      <div className="w-full h-3 rounded-full bg-boulder-pahkla overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${
                            isCompleted ? 'bg-emerald-600' : 'bg-estonia-blue'
                          }`}
                          style={{ width: `${Math.min(100, Number(g.progress_pct || 0))}%` }}
                        />
                      </div>
                    </div>

                    {/* Dự báo AI */}
                    <div className="p-3 rounded-xl bg-boulder-pahkla/70 border border-boulder-hellamaa text-xs text-boulder-majakivi space-y-1">
                      {isCompleted ? (
                        <p className="text-emerald-700 font-semibold">🎉 Chúc mừng! Bạn đã hoàn thành 100% mục tiêu này.</p>
                      ) : (
                        <>
                          <p className="tabular-nums-vnd">
                            Còn thiếu: <strong className="font-mono text-boulder-mustkivi">{formatVnd(g.remaining_amount)}</strong>
                            {g.required_monthly_saving ? (
                              <>
                                {' '}
                                • Cần trích <strong className="font-mono text-estonia-blue">{formatVnd(g.required_monthly_saving)}/tháng</strong>
                              </>
                            ) : null}
                          </p>
                          <p>
                            Dự báo theo tốc độ tiết kiệm thực tế:{' '}
                            {g.estimated_months_to_goal !== null && g.estimated_months_to_goal !== undefined ? (
                              <strong className="text-estonia-blue">khoảng {g.estimated_months_to_goal} tháng nữa cán đích</strong>
                            ) : (
                              <span className="text-amber-700 font-medium">
                                Dòng tiền tiết kiệm ròng đang âm hoặc chưa đủ — cần cắt giảm chi tiêu linh hoạt
                              </span>
                            )}
                          </p>
                        </>
                      )}
                    </div>

                    {/* Lịch sử nạp gần nhất */}
                    {Array.isArray(g.recent_contributions) && g.recent_contributions.length > 0 && (
                      <div className="text-[11px] text-boulder-kabelikivi space-y-1">
                        <p className="font-semibold text-boulder-majakivi">Lịch sử nạp/rút gần nhất:</p>
                        {g.recent_contributions.slice(0, 3).map((c) => (
                          <div key={c.contribution_id} className="flex items-center justify-between font-mono">
                            <span className="truncate max-w-[240px] font-sans">{c.note || 'Cập nhật quỹ'}</span>
                            <span className={Number(c.amount) >= 0 ? 'text-emerald-700 font-semibold' : 'text-rose-700 font-semibold'}>
                              {Number(c.amount) >= 0 ? `+${formatVnd(c.amount)}` : formatVnd(c.amount)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Nút hành động Nạp / Rút */}
                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-boulder-pahkla">
                    <button
                      type="button"
                      onClick={() => openContribModal(g, 'DEPOSIT')}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski text-white text-xs font-semibold transition-colors"
                    >
                      <ArrowUpCircle className="w-3.5 h-3.5" />
                      Nạp thêm tiền
                    </button>
                    <button
                      type="button"
                      onClick={() => openContribModal(g, 'WITHDRAW')}
                      disabled={Number(g.current_amount || 0) <= 0}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-boulder-pahkla hover:bg-rose-50 text-boulder-majakivi hover:text-rose-700 disabled:opacity-40 text-xs font-semibold transition-colors"
                    >
                      <ArrowDownCircle className="w-3.5 h-3.5" />
                      Rút bớt
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Khu vực Tiến độ Ngân sách Tháng (Xanh / Vàng / Đỏ) */}
      <BudgetProgressPanel />

      {/* Modal Tạo / Sửa mục tiêu */}
      {goalModalOpen && (
        <div className="fixed inset-0 z-50 bg-boulder-mustkivi/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa w-full max-w-md p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-lg text-boulder-mustkivi">
                {editingGoal ? 'Chỉnh sửa mục tiêu tiết kiệm' : 'Tạo mục tiêu tiết kiệm mới'}
              </h3>
              <button
                type="button"
                onClick={() => setGoalModalOpen(false)}
                className="p-1.5 rounded-lg hover:bg-boulder-pahkla text-boulder-kabelikivi"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveGoal} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Tên mục tiêu *</label>
                <input
                  type="text"
                  value={goalName}
                  onChange={(e) => setGoalName(e.target.value)}
                  placeholder="VD: Quỹ dự phòng 6 tháng, Mua laptop mới..."
                  className="w-full px-3.5 py-2.5 text-sm border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Số tiền mục tiêu (VND) *</label>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={targetAmount}
                    onChange={(e) => setTargetAmount(e.target.value)}
                    placeholder="VD: 20000000"
                    className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                  />
                </div>
                {!editingGoal && (
                  <div>
                    <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Số tiền đã có sẵn (VND)</label>
                    <input
                      type="text"
                      inputMode="numeric"
                      value={currentAmount}
                      onChange={(e) => setCurrentAmount(e.target.value)}
                      placeholder="VD: 2000000"
                      className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                    />
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Ngày dự kiến hoàn thành</label>
                <input
                  type="date"
                  value={targetDate}
                  onChange={(e) => setTargetDate(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Ghi chú (tùy chọn)</label>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="VD: Trích 2 triệu từ lương hàng tháng"
                  className="w-full px-3.5 py-2.5 text-sm border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                />
              </div>

              {goalError && <p className="text-xs font-medium text-rose-600">{goalError}</p>}

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setGoalModalOpen(false)}
                  className="px-4 py-2 rounded-full bg-boulder-pahkla text-boulder-majakivi text-xs font-semibold"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={savingGoal}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-full bg-estonia-blue hover:bg-estonia-paldiski disabled:opacity-60 text-white text-xs font-semibold"
                >
                  <Save className="w-3.5 h-3.5" />
                  {savingGoal ? 'Đang lưu...' : editingGoal ? 'Lưu thay đổi' : 'Tạo mục tiêu'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Nạp / Rút tiền */}
      {contribGoal && (
        <div className="fixed inset-0 z-50 bg-boulder-mustkivi/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa w-full max-w-md p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-lg text-boulder-mustkivi">
                {contribType === 'WITHDRAW' ? 'Rút tiền khỏi mục tiêu' : 'Nạp thêm vào mục tiêu'}
              </h3>
              <button
                type="button"
                onClick={() => setContribGoal(null)}
                className="p-1.5 rounded-lg hover:bg-boulder-pahkla text-boulder-kabelikivi"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-boulder-majakivi">
              Mục tiêu: <strong>{contribGoal.goal_name}</strong> (hiện có{' '}
              <strong className="font-mono text-estonia-blue">{formatVnd(contribGoal.current_amount)}</strong>)
            </p>
            <form onSubmit={handleSaveContrib} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Số tiền (VND) *</label>
                <input
                  type="text"
                  inputMode="numeric"
                  value={contribAmount}
                  onChange={(e) => setContribAmount(e.target.value)}
                  placeholder="VD: 1000000"
                  className="w-full px-3.5 py-2.5 text-sm font-mono border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-boulder-mustkivi mb-1">Ghi chú</label>
                <input
                  type="text"
                  value={contribNote}
                  onChange={(e) => setContribNote(e.target.value)}
                  placeholder={contribType === 'WITHDRAW' ? 'VD: Chi việc đột xuất' : 'VD: Trích tiết kiệm tháng 12'}
                  className="w-full px-3.5 py-2.5 text-sm border border-boulder-hellamaa rounded-xl bg-boulder-ehakivi focus:outline-none focus:border-estonia-blue"
                />
              </div>
              {contribError && <p className="text-xs font-medium text-rose-600">{contribError}</p>}
              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setContribGoal(null)}
                  className="px-4 py-2 rounded-full bg-boulder-pahkla text-boulder-majakivi text-xs font-semibold"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={savingContrib}
                  className={`inline-flex items-center gap-1.5 px-5 py-2 rounded-full text-white text-xs font-semibold ${
                    contribType === 'WITHDRAW' ? 'bg-rose-600 hover:bg-rose-700' : 'bg-estonia-blue hover:bg-estonia-paldiski'
                  }`}
                >
                  <Save className="w-3.5 h-3.5" />
                  {savingContrib ? 'Đang cập nhật...' : contribType === 'WITHDRAW' ? 'Xác nhận rút' : 'Xác nhận nạp'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
