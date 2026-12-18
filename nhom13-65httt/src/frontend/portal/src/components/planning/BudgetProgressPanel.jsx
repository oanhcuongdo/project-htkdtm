import React, { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, Gauge, Loader2, Settings2 } from 'lucide-react'
import api from '../../api/client'

function formatVnd(val) {
  if (val === null || val === undefined) return '0 đ'
  return Math.round(Number(val)).toLocaleString('vi-VN') + ' đ'
}

const STATUS_STYLES = {
  OVER_BUDGET: {
    bar: 'bg-rose-600',
    badge: 'bg-rose-50 text-rose-700 border-rose-200',
    label: 'Vượt ngân sách',
  },
  WARNING: {
    bar: 'bg-amber-500',
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    label: 'Sắp chạm trần',
  },
  SAFE: {
    bar: 'bg-emerald-600',
    badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    label: 'An toàn',
  },
  NO_BUDGET: {
    bar: 'bg-boulder-hellamaa',
    badge: 'bg-boulder-pahkla text-boulder-kabelikivi border-boulder-hellamaa',
    label: 'Chưa đặt hạn mức',
  },
}

export default function BudgetProgressPanel() {
  const [data, setData] = useState(null)
  const [selectedPeriod, setSelectedPeriod] = useState('')
  const [loading, setLoading] = useState(true)

  const loadProgress = useCallback(async (periodStr = '') => {
    setLoading(true)
    try {
      const params = {}
      if (periodStr && periodStr.includes('-')) {
        const [y, m] = periodStr.split('-')
        params.year = Number(y)
        params.month = Number(m)
      }
      const res = await api.get('/planning/budget-progress', { params })
      setData(res.data)
      if (!periodStr && res.data?.period) {
        setSelectedPeriod(res.data.period)
      }
    } catch (err) {
      console.error('Budget progress error:', err)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadProgress('')
  }, [loadProgress])

  const handleMonthChange = (e) => {
    const val = e.target.value
    setSelectedPeriod(val)
    loadProgress(val)
  }

  const summary = data?.summary || {}
  const categories = (data?.categories || []).filter((c) => c.monthly_budget > 0 || c.spent_amount > 0)
  const overallPct = Math.min(100, Number(summary.overall_utilization_pct || 0))
  const overallStyle = STATUS_STYLES[summary.overall_status] || STATUS_STYLES.SAFE

  return (
    <div className="bg-boulder-ehakivi rounded-limestone border border-boulder-hellamaa overflow-hidden">
      <div className="px-5 py-4 bg-boulder-pahkla border-b border-boulder-hellamaa flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-estonia-blue text-white flex items-center justify-center shrink-0">
            <Gauge className="w-4 h-4" />
          </div>
          <div>
            <h3 className="font-display font-bold text-sm text-boulder-mustkivi">
              Giám sát Tiến độ Ngân sách Tháng
            </h3>
            <p className="text-xs text-boulder-kabelikivi">
              Xanh (&lt;75%) • Vàng (75–99%) • Đỏ (≥100% vượt trần) — đối chiếu theo dữ liệu giao dịch thật của bạn
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {Array.isArray(data?.available_months) && data.available_months.length > 0 && (
            <select
              value={selectedPeriod}
              onChange={handleMonthChange}
              className="px-3 py-1.5 text-xs font-mono font-semibold border border-boulder-hellamaa rounded-full bg-boulder-ehakivi text-boulder-mustkivi focus:outline-none focus:border-estonia-blue"
            >
              {data.available_months.map((m) => {
                const key = `${m.year}-${String(m.month).padStart(2, '0')}`
                return (
                  <option key={key} value={key}>
                    Tháng {String(m.month).padStart(2, '0')}/{m.year}
                  </option>
                )
              })}
            </select>
          )}
          <Link
            to="/categories"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-boulder-ehakivi border border-boulder-hellamaa hover:border-estonia-blue text-xs font-semibold text-boulder-mustkivi hover:text-estonia-blue transition-colors"
          >
            <Settings2 className="w-3.5 h-3.5" />
            Sửa hạn mức
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="py-12 flex items-center justify-center gap-2 text-xs text-boulder-kabelikivi">
          <Loader2 className="w-5 h-5 animate-spin text-estonia-blue" />
          Đang tính tiến độ ngân sách tháng...
        </div>
      ) : (
        <div className="p-5 space-y-5">
          {/* Thanh tổng ngân sách tháng */}
          <div className="p-4 rounded-xl bg-boulder-pahkla/70 border border-boulder-hellamaa space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-semibold text-boulder-mustkivi">
                Tổng chi tiêu tháng {data?.period}:{' '}
                <strong className="font-mono text-boulder-mustkivi">{formatVnd(summary.total_spent)}</strong> /{' '}
                <span className="font-mono text-boulder-kabelikivi">{formatVnd(summary.total_monthly_budget)}</span>
              </span>
              <span className={`px-2.5 py-0.5 rounded-full border text-[11px] font-bold tabular-nums-vnd ${overallStyle.badge}`}>
                {summary.overall_utilization_pct || 0}% hạn mức
              </span>
            </div>
            <div className="w-full h-2.5 rounded-full bg-boulder-hellamaa/50 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${overallStyle.bar}`}
                style={{ width: `${overallPct}%` }}
              />
            </div>
            <div className="flex flex-wrap items-center gap-4 text-[11px] text-boulder-majakivi">
              <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                <CheckCircle2 className="w-3.5 h-3.5" />
                An toàn: {summary.safe_count || 0}
              </span>
              <span className="inline-flex items-center gap-1 text-amber-700 font-semibold">
                <AlertTriangle className="w-3.5 h-3.5" />
                Sắp chạm trần: {summary.warning_count || 0}
              </span>
              <span className="inline-flex items-center gap-1 text-rose-700 font-semibold">
                <AlertTriangle className="w-3.5 h-3.5" />
                Vượt ngân sách: {summary.over_budget_count || 0}
              </span>
            </div>
          </div>

          {/* Tiến độ từng danh mục */}
          {categories.length === 0 ? (
            <p className="text-xs text-center text-boulder-kabelikivi py-4">
              Chưa có chi tiêu hoặc hạn mức ngân sách cho tháng này.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              {categories.map((cat) => {
                const st = STATUS_STYLES[cat.status] || STATUS_STYLES.SAFE
                const barWidth = Math.min(100, Number(cat.utilization_pct || 0))
                return (
                  <div
                    key={cat.category_id}
                    className="p-4 rounded-xl bg-boulder-ehakivi border border-boulder-hellamaa space-y-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h4 className="text-xs font-bold text-boulder-mustkivi">{cat.category_name}</h4>
                        <p className="text-[11px] text-boulder-kabelikivi">
                          {cat.parent_category} • {cat.tx_count} giao dịch
                        </p>
                      </div>
                      <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold shrink-0 ${st.badge}`}>
                        {cat.monthly_budget > 0 ? `${cat.utilization_pct}%` : st.label}
                      </span>
                    </div>

                    <div className="w-full h-2 rounded-full bg-boulder-pahkla overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${st.bar}`}
                        style={{ width: `${cat.monthly_budget > 0 ? barWidth : 0}%` }}
                      />
                    </div>

                    <div className="flex items-center justify-between text-[11px] font-mono tabular-nums-vnd">
                      <span className="font-semibold text-boulder-mustkivi">
                        Đã chi: {formatVnd(cat.spent_amount)}
                      </span>
                      <span className="text-boulder-kabelikivi">
                        {cat.monthly_budget > 0 ? `Hạn mức: ${formatVnd(cat.monthly_budget)}` : 'Chưa đặt hạn mức'}
                      </span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
