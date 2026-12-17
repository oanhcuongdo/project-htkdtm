'use client'

/* eslint-disable react-hooks/set-state-in-effect */
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  Clock,
  Download,
  Eye,
  Layers,
  RefreshCw,
  Search,
  ShieldCheck,
  UserCheck,
  X,
  XCircle,
} from 'lucide-react'
import api from '../../services/api'
import { useAppStore } from '../../stores/appStore'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Modal } from '../../components/ui/Modal'
import { Skeleton } from '../../components/ui/Skeleton'
import { Textarea } from '../../components/ui/Textarea'
import { cn } from '../../utils/cn'
import {
  readCourseSmartEduMeta,
  type SmartEduCourseMetadata,
} from '../lecturer/EditCourseDetailsModal'

type ApprovalStatus = 'draft' | 'pending_review' | 'published' | 'rejected'

interface ApprovalCourseItem {
  id: string
  title: string
  description?: string | null
  lecturer_name: string
  price: number
  level: string
  status: ApprovalStatus
  skills?: string[]
  sections_count?: number
  lessons_count?: number
  reviewed_by: string | null
  reviewed_at: string | null
  rejection_reason: string | null
  submitted_at: string | null
}

const MIN_REJECT_REASON_LENGTH = 10

function escapeCsvCell(value: string): string {
  return `"${value.replace(/"/g, '""')}"`
}

function getStatusLabel(status: ApprovalStatus): string {
  switch (status) {
    case 'published':
      return 'Đã duyệt mở bán'
    case 'pending_review':
      return 'Chờ duyệt'
    case 'rejected':
      return 'Đã từ chối'
    default:
      return 'Chưa gửi duyệt'
  }
}

export function AdminCourseApprovals() {
  const toasts = useAppStore((s) => s.toasts)
  const [items, setItems] = useState<ApprovalCourseItem[]>([])
  const [filter, setFilter] = useState<'all' | ApprovalStatus>('pending_review')
  const [searchQuery, setSearchQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [processingId, setProcessingId] = useState<string | null>(null)

  // Preview & Reject modal state
  const [previewTarget, setPreviewTarget] = useState<ApprovalCourseItem | null>(null)
  const [rejectTarget, setRejectTarget] = useState<ApprovalCourseItem | null>(null)
  const [rejectReason, setRejectReason] = useState('')
  const [rejectError, setRejectError] = useState<string | null>(null)

  const loadApprovals = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.get('/admin/courses/approvals')
      const list = Array.isArray(res.data?.items)
        ? (res.data.items as ApprovalCourseItem[])
        : Array.isArray(res.data)
          ? (res.data as ApprovalCourseItem[])
          : []
      setItems(list)
    } catch (error) {
      const apiError = error as { response?: { data?: { detail?: string } } }
      setItems([])
      toasts.add({
        type: 'error',
        title: apiError.response?.data?.detail || 'Không thể tải trạng thái duyệt từ máy chủ.',
      })
    } finally {
      setLoading(false)
    }
  }, [toasts])

  useEffect(() => {
    loadApprovals()
  }, [loadApprovals])

  const filteredItems = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    return items.filter((item) => {
      if (filter !== 'all' && item.status !== filter) return false
      if (!query) return true
      return (
        item.title.toLowerCase().includes(query) ||
        item.lecturer_name.toLowerCase().includes(query)
      )
    })
  }, [items, filter, searchQuery])

  const counts = useMemo(
    () => ({
      all: items.length,
      draft: items.filter((i) => i.status === 'draft').length,
      pending_review: items.filter((i) => i.status === 'pending_review').length,
      published: items.filter((i) => i.status === 'published').length,
      rejected: items.filter((i) => i.status === 'rejected').length,
    }),
    [items]
  )

  const previewMeta: SmartEduCourseMetadata | null = useMemo(
    () => (previewTarget ? readCourseSmartEduMeta(previewTarget.id) : null),
    [previewTarget]
  )

  const handleApprove = async (item: ApprovalCourseItem) => {
    if (item.status !== 'pending_review') return
    setProcessingId(item.id)
    try {
      await api.post(`/admin/courses/${item.id}/approve`)
      await loadApprovals()
      if (previewTarget?.id === item.id) {
        setPreviewTarget(null)
      }
      toasts.add({ type: 'success', title: `Đã duyệt mở bán khóa "${item.title}"` })
    } catch (error) {
      const apiError = error as { response?: { data?: { detail?: string } } }
      toasts.add({
        type: 'error',
        title: apiError.response?.data?.detail || 'Không thể lưu kết quả duyệt lên máy chủ.',
      })
    } finally {
      setProcessingId(null)
    }
  }

  const openRejectModal = (item: ApprovalCourseItem) => {
    setRejectTarget(item)
    setRejectReason('')
    setRejectError(null)
  }

  const closeRejectModal = () => {
    setRejectTarget(null)
    setRejectReason('')
    setRejectError(null)
  }

  const handleConfirmReject = async () => {
    if (!rejectTarget) return
    if (rejectTarget.status !== 'pending_review') return
    const reason = rejectReason.trim()
    if (!reason) {
      const message = `Vui lòng nhập lý do từ chối duyệt khóa học (tối thiểu ${MIN_REJECT_REASON_LENGTH} ký tự).`
      setRejectError(message)
      toasts.add({ type: 'error', title: message })
      return
    }
    if (reason.length < MIN_REJECT_REASON_LENGTH) {
      const message = `Lý do từ chối quá ngắn (${reason.length}/${MIN_REJECT_REASON_LENGTH} ký tự). Vui lòng nhập tối thiểu ${MIN_REJECT_REASON_LENGTH} ký tự.`
      setRejectError(message)
      toasts.add({ type: 'error', title: message })
      return
    }

    setRejectError(null)
    setProcessingId(rejectTarget.id)
    try {
      await api.post(`/admin/courses/${rejectTarget.id}/reject`, { reason })
      const rejectedTitle = rejectTarget.title
      await loadApprovals()
      toasts.add({ type: 'info', title: `Đã từ chối khóa "${rejectedTitle}"` })
      closeRejectModal()
    } catch (error) {
      const apiError = error as { response?: { data?: { detail?: string } } }
      toasts.add({
        type: 'error',
        title: apiError.response?.data?.detail || 'Không thể lưu kết quả từ chối lên máy chủ.',
      })
    } finally {
      setProcessingId(null)
    }
  }

  const formatPrice = (price: number) =>
    price === 0 ? 'Miễn phí' : `${new Intl.NumberFormat('vi-VN').format(price)}đ`

  const formatTime = (iso: string | null) =>
    iso ? new Date(iso).toLocaleString('vi-VN') : '—'

  const handleExportCsv = () => {
    if (filteredItems.length === 0) return

    const headers = [
      'course_id',
      'title',
      'lecturer_name',
      'level',
      'price_vnd',
      'status',
      'reviewed_by',
      'reviewed_or_submitted_at',
      'rejection_reason',
    ]

    const rows = filteredItems.map((item) => [
      item.id,
      item.title,
      item.lecturer_name,
      item.level,
      String(item.price),
      getStatusLabel(item.status),
      item.reviewed_by || 'Chưa duyệt',
      formatTime(item.reviewed_at || item.submitted_at),
      item.rejection_reason || '',
    ])

    const csvContent =
      '\uFEFF' +
      [headers, ...rows]
        .map((row) => row.map((cell) => escapeCsvCell(String(cell))).join(','))
        .join('\r\n')

    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `course-approvals-${filter}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)

    toasts.add({
      type: 'success',
      title: `Đã xuất lịch sử duyệt (${filteredItems.length} khóa học) ra file CSV`,
    })
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/10 px-3 py-1 text-xs font-semibold text-primary">
            <ShieldCheck className="h-3.5 w-3.5" />
            <span>Kiểm duyệt khóa học nội bộ SmartEdu</span>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-foreground">Duyệt Khóa Nội Bộ Mở Bán</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Kiểm tra metadata chuẩn SmartEdu trước khi mở bán. Ghi nhận đầy đủ trạng thái, người duyệt, thời điểm và lý do từ chối.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button
            variant="outline"
            size="sm"
            onClick={handleExportCsv}
            disabled={loading || filteredItems.length === 0}
            icon={<Download className="h-4 w-4" />}
          >
            Xuất lịch sử CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={loadApprovals}
            disabled={loading}
            icon={<RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />}
          >
            Làm mới
          </Button>
        </div>
      </div>

      {/* Quick Status Stats Bar */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {[
          {
            status: 'pending_review' as const,
            label: 'Chờ duyệt',
            count: counts.pending_review,
            icon: Clock,
            iconBoxClass: 'bg-amber-500/15 text-amber-600 dark:text-amber-400',
            countClass: 'text-amber-600 dark:text-amber-400',
            activeRing: 'border-amber-500/50 ring-1 ring-amber-500/30 bg-amber-500/5',
          },
          {
            status: 'published' as const,
            label: 'Đã duyệt',
            count: counts.published,
            icon: CheckCircle2,
            iconBoxClass: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400',
            countClass: 'text-emerald-600 dark:text-emerald-400',
            activeRing: 'border-emerald-500/50 ring-1 ring-emerald-500/30 bg-emerald-500/5',
          },
          {
            status: 'rejected' as const,
            label: 'Đã từ chối',
            count: counts.rejected,
            icon: XCircle,
            iconBoxClass: 'bg-destructive/15 text-destructive',
            countClass: 'text-destructive',
            activeRing: 'border-destructive/50 ring-1 ring-destructive/30 bg-destructive/5',
          },
        ].map((stat) => {
          const Icon = stat.icon
          const isActive = filter === stat.status
          return (
            <Card
              key={stat.status}
              padding="md"
              interactive
              onClick={() => setFilter(stat.status)}
              className={cn(
                'flex items-center justify-between gap-3',
                isActive && stat.activeRing
              )}
            >
              <div>
                <p className="text-xs font-medium text-muted-foreground">{stat.label}</p>
                <p className={cn('mt-1 text-2xl font-bold tabular-nums', stat.countClass)}>
                  {stat.count}
                </p>
              </div>
              <div className={cn('flex h-10 w-10 items-center justify-center rounded-xl', stat.iconBoxClass)}>
                <Icon className="h-5 w-5" />
              </div>
            </Card>
          )
        })}
      </div>

      {/* Filter Tabs & Search */}
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap gap-2">
          {[
            { id: 'draft', label: 'Chưa gửi duyệt', count: counts.draft },
            { id: 'pending_review', label: 'Chờ duyệt', count: counts.pending_review },
            { id: 'published', label: 'Đã duyệt mở bán', count: counts.published },
            { id: 'rejected', label: 'Đã từ chối', count: counts.rejected },
            { id: 'all', label: 'Tất cả', count: counts.all },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilter(tab.id as 'all' | ApprovalStatus)}
              className={cn(
                'inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition-all',
                filter === tab.id
                  ? 'border-primary bg-primary text-primary-foreground shadow-xs'
                  : 'border-border bg-surface-elevated text-muted-foreground hover:text-foreground'
              )}
            >
              <span>{tab.label}</span>
              <span className="rounded-full bg-background/20 px-1.5 py-0.5 text-[11px] tabular-nums">
                {tab.count}
              </span>
            </button>
          ))}
        </div>

        <div className="flex items-center gap-3 w-full lg:w-auto">
          <div className="relative flex-1 lg:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm theo tên khóa học hoặc giảng viên..."
              aria-label="Tìm kiếm khóa học hoặc giảng viên"
              className="h-9 w-full rounded-xl border border-border bg-surface-elevated pl-9 pr-8 text-xs text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                aria-label="Xóa từ khóa tìm kiếm"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted-foreground hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
          <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
            Hiển thị <strong className="text-foreground">{filteredItems.length}</strong> khóa học
          </span>
        </div>
      </div>

      {/* Course Approval List */}
      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <Card key={i} padding="responsive" className="space-y-3">
              <Skeleton className="h-5 w-1/3" />
              <Skeleton className="h-4 w-2/3" />
            </Card>
          ))}
        </div>
      ) : filteredItems.length === 0 ? (
        <Card padding="responsive" className="py-12 text-center text-sm text-muted-foreground">
          Không có khóa học nào trong mục này.
        </Card>
      ) : (
        <div className="space-y-3">
          {filteredItems.map((item) => (
            <Card key={item.id} padding="responsive" className="space-y-3">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-bold text-foreground">{item.title}</h2>
                    {item.status === 'published' && <Badge variant="success" label="Đã duyệt mở bán" />}
                    {item.status === 'pending_review' && <Badge variant="warning" label="Chờ duyệt" />}
                    {item.status === 'draft' && <Badge variant="default" label="Chưa gửi duyệt" />}
                    {item.status === 'rejected' && <Badge variant="error" label="Đã từ chối" />}
                  </div>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                    <span>Giảng viên: <strong className="text-foreground">{item.lecturer_name}</strong></span>
                    <span>Học phí: <strong className="text-primary">{formatPrice(item.price)}</strong></span>
                    <span>Cấp độ: <strong className="capitalize text-foreground">{item.level}</strong></span>
                  </div>

                  {/* Audit Metadata */}
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1">
                      <UserCheck className="h-3.5 w-3.5 text-primary" />
                      Người duyệt: <strong className="text-foreground">{item.reviewed_by || 'Chưa duyệt'}</strong>
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5 text-primary" />
                      Thời điểm: <strong className="text-foreground">{formatTime(item.reviewed_at || item.submitted_at)}</strong>
                    </span>
                  </div>

                  {item.rejection_reason && (
                    <div className="mt-2 rounded-xl border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
                      <strong>Lý do từ chối:</strong> {item.rejection_reason}
                    </div>
                  )}
                </div>

                {/* Approve / Reject Actions */}
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <Button
                    size="sm"
                    variant="outline"
                    icon={<Eye className="h-4 w-4" />}
                    onClick={() => setPreviewTarget(item)}
                  >
                    Xem chi tiết
                  </Button>
                  {item.status === 'pending_review' && (
                    <Button
                      size="sm"
                      variant="primary"
                      loading={processingId === item.id}
                      icon={<CheckCircle2 className="h-4 w-4" />}
                      onClick={() => handleApprove(item)}
                    >
                      Duyệt mở bán
                    </Button>
                  )}
                  {item.status === 'pending_review' && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={processingId === item.id}
                      icon={<XCircle className="h-4 w-4 text-destructive" />}
                      onClick={() => openRejectModal(item)}
                    >
                      Từ chối
                    </Button>
                  )}
                  {item.status === 'draft' && (
                    <p className="max-w-56 text-xs text-muted-foreground">
                      Giảng viên chưa gửi khóa học để duyệt.
                    </p>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Course Detail Preview Modal */}
      <Modal
        open={Boolean(previewTarget)}
        onClose={() => setPreviewTarget(null)}
        size="xl"
        title={previewTarget?.title || 'Chi tiết khóa học'}
        description="Xem trước đầy đủ thông tin khóa học và metadata SmartEdu trước khi duyệt"
        footer={
          <>
            <Button variant="ghost" onClick={() => setPreviewTarget(null)}>
              Đóng
            </Button>
            {previewTarget?.status === 'pending_review' && (
              <>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={processingId === previewTarget.id}
                  icon={<XCircle className="h-4 w-4 text-destructive" />}
                  onClick={() => {
                    const target = previewTarget
                    setPreviewTarget(null)
                    openRejectModal(target)
                  }}
                >
                  Từ chối
                </Button>
                <Button
                  size="sm"
                  variant="primary"
                  loading={processingId === previewTarget.id}
                  icon={<CheckCircle2 className="h-4 w-4" />}
                  onClick={() => handleApprove(previewTarget)}
                >
                  Duyệt mở bán
                </Button>
              </>
            )}
          </>
        }
      >
        {previewTarget && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              {previewTarget.status === 'published' && <Badge variant="success" label="Đã duyệt mở bán" />}
              {previewTarget.status === 'pending_review' && <Badge variant="warning" label="Chờ duyệt" />}
              {previewTarget.status === 'draft' && <Badge variant="default" label="Chưa gửi duyệt" />}
              {previewTarget.status === 'rejected' && <Badge variant="error" label="Đã từ chối" />}
              <span className="text-muted-foreground">
                Người duyệt: <strong className="text-foreground">{previewTarget.reviewed_by || 'Chưa duyệt'}</strong>
              </span>
              <span className="text-muted-foreground">
                Thời điểm: <strong className="text-foreground">{formatTime(previewTarget.reviewed_at || previewTarget.submitted_at)}</strong>
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-border bg-muted/30 p-3">
                <p className="text-[11px] text-muted-foreground">Giảng viên</p>
                <p className="mt-1 font-semibold text-foreground">{previewTarget.lecturer_name}</p>
              </div>
              <div className="rounded-xl border border-border bg-muted/30 p-3">
                <p className="text-[11px] text-muted-foreground">Học phí</p>
                <p className="mt-1 font-semibold text-primary">{formatPrice(previewTarget.price)}</p>
              </div>
              <div className="rounded-xl border border-border bg-muted/30 p-3">
                <p className="text-[11px] text-muted-foreground">Cấp độ</p>
                <p className="mt-1 font-semibold capitalize text-foreground">
                  {previewMeta?.level || previewTarget.level}
                </p>
              </div>
              <div className="rounded-xl border border-border bg-muted/30 p-3">
                <p className="text-[11px] text-muted-foreground">Số bài học</p>
                <p className="mt-1 font-semibold text-foreground">
                  {previewTarget.lessons_count ?? 0} bài học
                  {previewTarget.sections_count != null ? ` (${previewTarget.sections_count} chương)` : ''}
                </p>
              </div>
            </div>

            <div className="space-y-1.5">
              <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-muted-foreground">
                <BookOpen className="h-3.5 w-3.5 text-primary" />
                Mô tả khóa học
              </h3>
              <p className="rounded-xl border border-border bg-background p-3 text-sm leading-relaxed text-foreground">
                {previewTarget.description?.trim() || 'Chưa có mô tả chi tiết cho khóa học này.'}
              </p>
            </div>

            <div className="rounded-xl border border-border bg-muted/30 p-3.5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  <Layers className="h-3.5 w-3.5 text-primary" />
                  Metadata kỹ năng SmartEdu
                </h3>
                {previewMeta && (
                  <span className="text-[11px] text-muted-foreground">
                    Thời lượng dự kiến: <strong className="text-foreground">{previewMeta.estimated_hours} giờ</strong>
                  </span>
                )}
              </div>

              {previewMeta ? (
                <div className="space-y-2.5">
                  <div>
                    <p className="mb-1 text-[11px] font-medium text-muted-foreground">Kỹ năng đầu vào</p>
                    {previewMeta.input_skills.length > 0 ? (
                      <div className="flex flex-wrap gap-1.5">
                        {previewMeta.input_skills.map((skill) => (
                          <Badge key={skill} variant="outline" label={skill} />
                        ))}
                      </div>
                    ) : (
                      <span className="text-muted-foreground">Chưa khai báo</span>
                    )}
                  </div>
                  <div>
                    <p className="mb-1 text-[11px] font-medium text-muted-foreground">Kỹ năng đầu ra</p>
                    {previewMeta.output_skills.length > 0 ? (
                      <div className="flex flex-wrap gap-1.5">
                        {previewMeta.output_skills.map((skill) => (
                          <Badge key={skill} variant="primary" label={skill} />
                        ))}
                      </div>
                    ) : (
                      <span className="text-muted-foreground">Chưa khai báo</span>
                    )}
                  </div>
                  {previewMeta.prerequisites && (
                    <div>
                      <p className="mb-0.5 text-[11px] font-medium text-muted-foreground">Kiến thức tiên quyết</p>
                      <p className="text-foreground">{previewMeta.prerequisites}</p>
                    </div>
                  )}
                </div>
              ) : previewTarget.skills && previewTarget.skills.length > 0 ? (
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-1.5">
                    {previewTarget.skills.map((skill) => (
                      <Badge key={skill} variant="primary" label={skill} />
                    ))}
                  </div>
                  <p className="text-[11px] text-muted-foreground">
                    Chưa cấu hình metadata kỹ năng SmartEdu mở rộng (đầu vào/đầu ra, thời lượng).
                  </p>
                </div>
              ) : (
                <p className="text-muted-foreground">
                  Chưa có metadata kỹ năng SmartEdu cho khóa học này.
                </p>
              )}
            </div>

            {previewTarget.rejection_reason && (
              <div className="rounded-xl border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
                <strong>Lý do từ chối:</strong> {previewTarget.rejection_reason}
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Reject Reason Modal */}
      <Modal
        open={Boolean(rejectTarget)}
        onClose={closeRejectModal}
        title="Từ chối duyệt khóa học nội bộ"
        description={
          rejectTarget
            ? `Nhập lý do từ chối cho khóa "${rejectTarget.title}" để giảng viên chỉnh sửa và gửi lại.`
            : undefined
        }
        footer={
          <>
            <Button variant="ghost" onClick={closeRejectModal}>
              Hủy
            </Button>
            <Button
              variant="primary"
              loading={Boolean(rejectTarget && processingId === rejectTarget.id)}
              onClick={handleConfirmReject}
            >
              Xác nhận từ chối
            </Button>
          </>
        }
      >
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <label className="text-sm font-medium text-foreground">Lý do từ chối *</label>
            <span
              className={cn(
                'text-xs tabular-nums',
                rejectReason.trim().length >= MIN_REJECT_REASON_LENGTH
                  ? 'text-emerald-600 dark:text-emerald-400'
                  : 'text-muted-foreground'
              )}
            >
              Tối thiểu {MIN_REJECT_REASON_LENGTH} ký tự ({rejectReason.trim().length}/{MIN_REJECT_REASON_LENGTH})
            </span>
          </div>
          <Textarea
            value={rejectReason}
            onChange={(e) => {
              setRejectReason(e.target.value)
              if (rejectError) setRejectError(null)
            }}
            placeholder="VD: Thiếu kỹ năng đầu ra theo taxonomy hoặc chưa đủ bài kiểm tra cuối khóa..."
            className="min-h-28"
          />
          {rejectError && (
            <p role="alert" className="flex items-start gap-1.5 text-xs font-medium text-destructive">
              <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>{rejectError}</span>
            </p>
          )}
        </div>
      </Modal>
    </div>
  )
}
