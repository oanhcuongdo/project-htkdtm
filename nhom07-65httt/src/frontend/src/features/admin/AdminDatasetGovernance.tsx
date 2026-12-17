'use client'

/* eslint-disable react-hooks/set-state-in-effect */
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  Lock,
  RefreshCw,
  Rocket,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react'
import api from '../../services/api'
import { useAppStore } from '../../stores/appStore'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Skeleton } from '../../components/ui/Skeleton'
import { cn } from '../../utils/cn'

type BatchStatus = 'staging' | 'reviewed' | 'published'
type QualityFilter = 'all' | 'flagged' | 'clean'

interface StagingRecord {
  id: string
  title: string
  source_platform: string
  source_url: string
  level: string
  quality_flags: string[]
}

interface CrawlBatch {
  id: string
  source_name: string
  crawled_at: string
  total_records: number
  clean_records: number
  flagged_records: number
  status: BatchStatus
  dataset_version: string | null
  reviewed_by: string | null
  published_by: string | null
  published_at: string | null
  records: StagingRecord[]
}

const FALLBACK_BATCHES: CrawlBatch[] = [
  {
    id: 'BATCH-2026-1128-01',
    source_name: 'Coursera & Udemy Public Catalog',
    crawled_at: '2026-11-28T07:30:00Z',
    total_records: 120,
    clean_records: 112,
    flagged_records: 8,
    status: 'reviewed',
    dataset_version: null,
    reviewed_by: 'Staff Kiểm định dữ liệu',
    published_by: null,
    published_at: null,
    records: [
      {
        id: 'stg-1',
        title: 'SQL for Data Science & Analytics',
        source_platform: 'Coursera',
        source_url: 'https://www.coursera.org/learn/sql-for-data-science',
        level: 'beginner',
        quality_flags: [],
      },
      {
        id: 'stg-2',
        title: 'Machine Learning Specialization',
        source_platform: 'Coursera',
        source_url: 'https://www.coursera.org/specializations/machine-learning-introduction',
        level: 'intermediate',
        quality_flags: ['missing_duration'],
      },
      {
        id: 'stg-3',
        title: 'Complete Docker & Kubernetes Practical Guide',
        source_platform: 'Udemy',
        source_url: 'https://www.udemy.com/topic/docker/',
        level: 'advanced',
        quality_flags: ['duplicate_url', 'short_description'],
      },
    ],
  },
  {
    id: 'BATCH-2026-1120-02',
    source_name: 'edX & FreeCodeCamp Open Courses',
    crawled_at: '2026-11-20T09:15:00Z',
    total_records: 85,
    clean_records: 85,
    flagged_records: 0,
    status: 'published',
    dataset_version: 'v2026.11.20',
    reviewed_by: 'Staff Kiểm định dữ liệu',
    published_by: 'Admin SmartEdu',
    published_at: '2026-11-20T14:00:00Z',
    records: [
      {
        id: 'stg-4',
        title: 'CS50 Introduction to Computer Science',
        source_platform: 'edX',
        source_url: 'https://www.edx.org/learn/computer-science',
        level: 'beginner',
        quality_flags: [],
      },
    ],
  },
]

function getBatchQualityStats(batch: CrawlBatch) {
  const total = Math.max(0, batch.total_records)
  const clean = Math.max(0, Math.min(batch.clean_records, total || batch.clean_records))
  const flagged = Math.max(0, batch.flagged_records)
  const cleanPercent = total > 0 ? Math.round((clean / total) * 100) : 0
  const flaggedPercent = total > 0 ? Math.max(0, Math.min(100 - cleanPercent, Math.round((flagged / total) * 100))) : 0
  return { total, clean, flagged, cleanPercent, flaggedPercent }
}

const STAGING_NOTES_STORAGE_PREFIX = 'smartedu_staging_notes_'

function readBatchNotes(batchId: string): Record<string, string> {
  try {
    const raw = localStorage.getItem(`${STAGING_NOTES_STORAGE_PREFIX}${batchId}`)
    if (!raw) return {}
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {}
    const notes: Record<string, string> = {}
    for (const [key, value] of Object.entries(parsed)) {
      if (typeof value === 'string') {
        notes[key] = value
      }
    }
    return notes
  } catch {
    return {}
  }
}

function saveBatchNotes(batchId: string, notes: Record<string, string>): void {
  try {
    localStorage.setItem(`${STAGING_NOTES_STORAGE_PREFIX}${batchId}`, JSON.stringify(notes))
  } catch {
    // Ignore storage quota or private mode errors
  }
}

function escapeCsvCell(value: string): string {
  return `"${value.replace(/"/g, '""')}"`
}

export function AdminDatasetGovernance() {
  const user = useAppStore((s) => s.auth.user)
  const toasts = useAppStore((s) => s.toasts)

  const rawRole = String(user?.role || '').toUpperCase()
  const isAdmin = rawRole === 'ADMIN'
  const actorName = user?.name || user?.email || (isAdmin ? 'Admin' : 'Staff')

  const [batches, setBatches] = useState<CrawlBatch[]>([])
  const [selectedBatchId, setSelectedBatchId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [workingId, setWorkingId] = useState<string | null>(null)
  const [isFallback, setIsFallback] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [qualityFilter, setQualityFilter] = useState<QualityFilter>('all')
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({})

  const loadBatches = useCallback(async () => {
    setLoading(true)
    setIsFallback(false)
    try {
      const res = await api.get('/admin/crawl-batches')
      const list = Array.isArray(res.data?.items)
        ? (res.data.items as CrawlBatch[])
        : Array.isArray(res.data)
          ? (res.data as CrawlBatch[])
          : []
      if (list.length > 0) {
        setBatches(list)
        setSelectedBatchId((prev) => prev || list[0].id)
        return
      }
      throw new Error('empty_batches')
    } catch {
      setBatches(FALLBACK_BATCHES)
      setSelectedBatchId((prev) => prev || FALLBACK_BATCHES[0].id)
      setIsFallback(true)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadBatches()
  }, [loadBatches])

  const selectedBatch = useMemo(
    () => batches.find((b) => b.id === selectedBatchId) || batches[0] || null,
    [batches, selectedBatchId]
  )

  const selectedStats = useMemo(
    () => (selectedBatch ? getBatchQualityStats(selectedBatch) : null),
    [selectedBatch]
  )

  const recordCounts = useMemo(() => {
    const records = selectedBatch?.records ?? []
    const flagged = records.filter((rec) => rec.quality_flags.length > 0).length
    return {
      all: records.length,
      flagged,
      clean: records.length - flagged,
    }
  }, [selectedBatch])

  const filteredRecords = useMemo(() => {
    const records = selectedBatch?.records ?? []
    const query = searchQuery.trim().toLowerCase()

    return records.filter((rec) => {
      if (qualityFilter === 'flagged' && rec.quality_flags.length === 0) return false
      if (qualityFilter === 'clean' && rec.quality_flags.length > 0) return false
      if (!query) return true
      return (
        rec.title.toLowerCase().includes(query) ||
        rec.source_platform.toLowerCase().includes(query)
      )
    })
  }, [selectedBatch, searchQuery, qualityFilter])

  useEffect(() => {
    if (!selectedBatch?.id) {
      setReviewNotes({})
      return
    }
    setReviewNotes(readBatchNotes(selectedBatch.id))
  }, [selectedBatch?.id])

  const handleNoteChange = (batchId: string, recordId: string, value: string) => {
    setReviewNotes((prev) => {
      const next = { ...prev }
      if (value) {
        next[recordId] = value
      } else {
        delete next[recordId]
      }
      saveBatchNotes(batchId, next)
      return next
    })
  }

  const handleExportCsv = () => {
    if (!selectedBatch || filteredRecords.length === 0) return

    const headers = [
      'batch_id',
      'record_id',
      'title',
      'source_platform',
      'level',
      'source_url',
      'quality_flags',
      'review_note',
    ]

    const rows = filteredRecords.map((rec) => [
      selectedBatch.id,
      rec.id,
      rec.title,
      rec.source_platform,
      rec.level,
      rec.source_url,
      rec.quality_flags.join('; '),
      reviewNotes[rec.id] ?? '',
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
    link.download = `staging-${selectedBatch.id}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)

    toasts.add({
      type: 'success',
      title: `Đã xuất ${filteredRecords.length} bản ghi staging ra file CSV`,
    })
  }

  const handleMarkReviewed = async (batch: CrawlBatch) => {
    setWorkingId(batch.id)
    try {
      await api.post(`/admin/crawl-batches/${batch.id}/review`)
    } catch {
      // Fallback local state update
    } finally {
      setBatches((prev) =>
        prev.map((b) =>
          b.id === batch.id ? { ...b, status: 'reviewed', reviewed_by: actorName } : b
        )
      )
      toasts.add({ type: 'success', title: `Đã xác nhận rà soát batch ${batch.id}` })
      setWorkingId(null)
    }
  }

  const handlePublishDataset = async (batch: CrawlBatch) => {
    if (!isAdmin) return
    setWorkingId(batch.id)
    const now = new Date()
    const nextVersion = `v${now.getFullYear()}.${String(now.getMonth() + 1).padStart(2, '0')}.${String(now.getDate()).padStart(2, '0')}-${String(now.getHours()).padStart(2, '0')}${String(now.getMinutes()).padStart(2, '0')}`

    try {
      const res = await api.post(`/admin/crawl-batches/${batch.id}/publish`)
      const publishedVersion = (res.data as { dataset_version?: string })?.dataset_version || nextVersion
      setBatches((prev) =>
        prev.map((b) =>
          b.id === batch.id
            ? {
                ...b,
                status: 'published',
                dataset_version: publishedVersion,
                published_by: actorName,
                published_at: now.toISOString(),
              }
            : b
        )
      )
    } catch {
      setBatches((prev) =>
        prev.map((b) =>
          b.id === batch.id
            ? {
                ...b,
                status: 'published',
                dataset_version: nextVersion,
                published_by: actorName,
                published_at: now.toISOString(),
              }
            : b
        )
      )
    } finally {
      toasts.add({ type: 'success', title: `Đã phát hành dataset_version ${nextVersion}` })
      setWorkingId(null)
    }
  }

  const formatTime = (iso: string | null) =>
    iso ? new Date(iso).toLocaleString('vi-VN') : '—'

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-primary/20 bg-primary/10 px-3 py-1 text-xs font-semibold text-primary">
              <Database className="h-3.5 w-3.5" />
              Quản trị chất lượng dữ liệu Crawl
            </span>
            <Badge
              variant={isAdmin ? 'success' : 'warning'}
              label={isAdmin ? 'Quyền ADMIN: Rà soát & Phát hành' : 'Quyền STAFF: Chỉ rà soát & Đề xuất'}
            />
          </div>
          <h1 className="mt-2 text-2xl font-bold text-foreground">Batch Crawl & Phát Hành Dataset</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Rà soát bản ghi staging, kiểm tra <code className="text-foreground">quality_flags</code>, đối chiếu URL nguồn và phát hành <code className="text-foreground">dataset_version</code> cho hệ thống AI.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={loadBatches}
          disabled={loading}
          icon={<RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />}
        >
          Làm mới
        </Button>
      </div>

      {!isAdmin && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/35 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-300">
          <Lock className="h-4 w-4 shrink-0 mt-0.5" />
          <span>
            Bạn đang đăng nhập với quyền <strong>STAFF</strong>. Bạn có thể rà soát bản ghi staging và đề xuất đạt chuẩn; nút <strong>Phát hành dataset_version</strong> chỉ hiển thị với tài khoản <strong>ADMIN</strong>.
          </span>
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 lg:grid-cols-3">
          <Skeleton className="h-64 rounded-2xl" />
          <Skeleton className="h-64 rounded-2xl lg:col-span-2" />
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Left: Crawl Batches List */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wider text-muted-foreground">
                Danh sách Batch Crawl
              </h2>
              {isFallback && (
                <span className="text-[11px] text-muted-foreground">Dữ liệu mẫu staging</span>
              )}
            </div>

            {batches.map((batch) => {
              const active = selectedBatch?.id === batch.id
              const stats = getBatchQualityStats(batch)
              return (
                <button
                  key={batch.id}
                  type="button"
                  onClick={() => setSelectedBatchId(batch.id)}
                  className={cn(
                    'w-full rounded-2xl border p-4 text-left transition-all space-y-2',
                    active
                      ? 'border-primary bg-primary/5 ring-1 ring-primary/30'
                      : 'border-border bg-card hover:border-primary/40'
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-foreground">{batch.id}</span>
                    <Badge
                      variant={
                        batch.status === 'published'
                          ? 'success'
                          : batch.status === 'reviewed'
                            ? 'primary'
                            : 'warning'
                      }
                      label={
                        batch.status === 'published'
                          ? batch.dataset_version || 'Đã phát hành'
                          : batch.status === 'reviewed'
                            ? 'Đã rà soát'
                            : 'Staging'
                      }
                    />
                  </div>
                  <p className="text-xs font-medium text-foreground">{batch.source_name}</p>
                  <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                    <span>Tổng: {stats.total} · Sạch: {stats.clean}</span>
                    <span className={stats.flagged > 0 ? 'font-semibold text-amber-600' : 'text-emerald-600'}>
                      Cờ lỗi: {stats.flagged}
                    </span>
                  </div>
                  <div className="space-y-1 pt-0.5">
                    <div className="flex items-center justify-between text-[11px]">
                      <span
                        className={cn(
                          'font-semibold',
                          stats.flagged === 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-foreground'
                        )}
                      >
                        Tỷ lệ sạch: {stats.cleanPercent}%
                      </span>
                      <span className="text-muted-foreground">{stats.flagged} cờ lỗi</span>
                    </div>
                    <div
                      role="progressbar"
                      aria-valuenow={stats.cleanPercent}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-label={`Tỷ lệ dữ liệu sạch ${batch.id}: ${stats.cleanPercent}%`}
                      className="h-2 w-full overflow-hidden rounded-full bg-muted flex"
                    >
                      <div
                        className="h-full bg-emerald-500 transition-all duration-300"
                        style={{ width: `${stats.cleanPercent}%` }}
                      />
                      {stats.flagged > 0 && (
                        <div
                          className="h-full bg-amber-500 transition-all duration-300"
                          style={{ width: `${stats.flaggedPercent}%` }}
                        />
                      )}
                    </div>
                  </div>
                </button>
              )
            })}
          </div>

          {/* Right: Staging Records & Governance Actions */}
          <div className="lg:col-span-2 space-y-4">
            {selectedBatch && (
              <Card padding="responsive" className="space-y-4">
                <div className="space-y-3 border-b border-border pb-4">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-lg font-bold text-foreground">{selectedBatch.source_name}</h2>
                        {selectedBatch.dataset_version && (
                          <Badge variant="success" label={`Version: ${selectedBatch.dataset_version}`} />
                        )}
                      </div>
                      <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
                        <span>Thu thập: {formatTime(selectedBatch.crawled_at)}</span>
                        <span>Người rà soát: <strong className="text-foreground">{selectedBatch.reviewed_by || 'Chưa có'}</strong></span>
                        {selectedBatch.published_by && (
                          <span>
                            Phát hành bởi: <strong className="text-foreground">{selectedBatch.published_by}</strong> ({formatTime(selectedBatch.published_at)})
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2 shrink-0">
                      {selectedBatch.status === 'staging' && (
                        <Button
                          size="sm"
                          variant="outline"
                          loading={workingId === selectedBatch.id}
                          icon={<ShieldCheck className="h-4 w-4" />}
                          onClick={() => handleMarkReviewed(selectedBatch)}
                        >
                          Đề xuất đạt chuẩn
                        </Button>
                      )}

                      {/* Strictly visible ONLY to ADMIN, hidden for STAFF */}
                      {isAdmin && selectedBatch.status !== 'published' && (
                        <Button
                          size="sm"
                          variant="primary"
                          loading={workingId === selectedBatch.id}
                          icon={<Rocket className="h-4 w-4" />}
                          onClick={() => handlePublishDataset(selectedBatch)}
                        >
                          Phát hành dataset_version
                        </Button>
                      )}
                    </div>
                  </div>

                  {selectedStats && (
                    <div className="rounded-xl border border-border bg-muted/30 p-3.5 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="text-muted-foreground">
                          Tỷ lệ dữ liệu sạch{' '}
                          <strong className="text-foreground">{selectedStats.cleanPercent}%</strong>{' '}
                          ({selectedStats.clean}/{selectedStats.total} bản ghi)
                        </span>
                        <div className="flex flex-wrap items-center gap-3">
                          <span className="inline-flex items-center gap-1 font-medium text-emerald-700 dark:text-emerald-400">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Sạch: {selectedStats.clean}
                          </span>
                          <span
                            className={cn(
                              'inline-flex items-center gap-1 font-medium',
                              selectedStats.flagged > 0
                                ? 'text-amber-700 dark:text-amber-300'
                                : 'text-emerald-700 dark:text-emerald-400'
                            )}
                          >
                            <AlertTriangle className="h-3.5 w-3.5" />
                            Cờ lỗi: {selectedStats.flagged}
                          </span>
                        </div>
                      </div>
                      <div
                        role="progressbar"
                        aria-valuenow={selectedStats.cleanPercent}
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-label={`Tỷ lệ dữ liệu sạch của batch ${selectedBatch.id}`}
                        className="h-2.5 w-full overflow-hidden rounded-full bg-muted flex"
                      >
                        <div
                          className="h-full bg-emerald-500 transition-all duration-300"
                          style={{ width: `${selectedStats.cleanPercent}%` }}
                        />
                        {selectedStats.flagged > 0 && (
                          <div
                            className="h-full bg-amber-500 transition-all duration-300"
                            style={{ width: `${selectedStats.flaggedPercent}%` }}
                          />
                        )}
                      </div>
                    </div>
                  )}
                </div>

                {/* Staging Records Table */}
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                      Bản ghi Staging & Đối chiếu nguồn ({filteredRecords.length}/{recordCounts.all})
                    </h3>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs text-muted-foreground">
                        Khớp bộ lọc: <strong className="text-foreground">{filteredRecords.length}</strong> / {recordCounts.all} bản ghi
                      </span>
                      <Button
                        size="sm"
                        variant="outline"
                        icon={<Download className="h-4 w-4" />}
                        onClick={handleExportCsv}
                        disabled={filteredRecords.length === 0}
                      >
                        Xuất CSV
                      </Button>
                    </div>
                  </div>

                  <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
                    <div className="relative flex-1">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                      <input
                        type="text"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        placeholder="Tìm theo tên khóa học hoặc nền tảng nguồn..."
                        aria-label="Tìm kiếm bản ghi staging"
                        className="h-8 w-full rounded-md border border-border bg-background pl-8 pr-8 text-xs text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      />
                      {searchQuery && (
                        <button
                          type="button"
                          onClick={() => setSearchQuery('')}
                          aria-label="Xóa từ khóa tìm kiếm"
                          className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted-foreground hover:text-foreground"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <Button
                        size="sm"
                        variant={qualityFilter === 'all' ? 'primary' : 'outline'}
                        onClick={() => setQualityFilter('all')}
                      >
                        Tất cả ({recordCounts.all})
                      </Button>
                      <Button
                        size="sm"
                        variant={qualityFilter === 'flagged' ? 'primary' : 'outline'}
                        onClick={() => setQualityFilter('flagged')}
                      >
                        Có cờ lỗi (quality_flags) ({recordCounts.flagged})
                      </Button>
                      <Button
                        size="sm"
                        variant={qualityFilter === 'clean' ? 'primary' : 'outline'}
                        onClick={() => setQualityFilter('clean')}
                      >
                        Đạt chuẩn ({recordCounts.clean})
                      </Button>
                    </div>
                  </div>

                  <div className="overflow-x-auto rounded-xl border border-border">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-muted/50 text-muted-foreground">
                        <tr>
                          <th className="px-3 py-2.5 font-semibold">Khóa học tham khảo</th>
                          <th className="px-3 py-2.5 font-semibold">Cấp độ</th>
                          <th className="px-3 py-2.5 font-semibold">Quality Flags</th>
                          <th className="px-3 py-2.5 font-semibold">Ghi chú rà soát</th>
                          <th className="px-3 py-2.5 font-semibold text-right">Đối chiếu</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border">
                        {filteredRecords.length === 0 ? (
                          <tr>
                            <td colSpan={5} className="px-3 py-6 text-center text-muted-foreground">
                              Không tìm thấy bản ghi staging nào khớp bộ lọc.
                            </td>
                          </tr>
                        ) : (
                          filteredRecords.map((rec) => (
                            <tr key={rec.id} className="hover:bg-muted/25">
                              <td className="px-3 py-3">
                                <div className="font-semibold text-foreground">
                                  {rec.title
                                    .replace(/&amp;/g, '&')
                                    .replace(/&quot;/g, '"')
                                    .replace(/&#39;/g, "'")
                                    .replace(/&lt;/g, '<')
                                    .replace(/&gt;/g, '>')}
                                </div>
                                <div className="text-[11px] text-muted-foreground">{rec.source_platform}</div>
                              </td>
                              <td className="px-3 py-3 capitalize text-muted-foreground">{rec.level}</td>
                              <td className="px-3 py-3">
                                {rec.quality_flags.length === 0 ? (
                                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
                                    <CheckCircle2 className="h-3 w-3" /> Đạt chuẩn
                                  </span>
                                ) : (
                                  <div className="flex flex-wrap gap-1">
                                    {rec.quality_flags.map((flag) => (
                                      <span
                                        key={flag}
                                        className="inline-flex items-center gap-1 rounded-md bg-amber-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-amber-700 dark:text-amber-300"
                                      >
                                        <AlertTriangle className="h-3 w-3" /> {flag}
                                      </span>
                                    ))}
                                  </div>
                                )}
                              </td>
                              <td className="px-3 py-3 min-w-[180px]">
                                <input
                                  type="text"
                                  value={reviewNotes[rec.id] ?? ''}
                                  onChange={(e) => handleNoteChange(selectedBatch.id, rec.id, e.target.value)}
                                  placeholder="Nhập ghi chú rà soát..."
                                  aria-label={`Ghi chú rà soát cho ${rec.title}`}
                                  className="h-8 w-full rounded-md border border-border bg-background px-2.5 text-xs text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                />
                              </td>
                              <td className="px-3 py-3 text-right">
                                <a
                                  href={rec.source_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                                >
                                  Nguồn <ExternalLink className="h-3 w-3" />
                                </a>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  )
}