'use client'

import { useState } from 'react'
import { PenLine, Sparkles, FileText, CheckCircle2, Award, RotateCcw, FileQuestion, Check, Copy } from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Select, FormField } from '../../components/ui/Select'
import { Textarea } from '../../components/ui/Input'
import { PageHeader } from '../../components/ui/PageHeader'
import { Badge } from '../../components/ui/Badge'
import { EmptyState } from '../../components/ui/EmptyState'
import { Spinner } from '../../components/ui/Spinner'
import { useToast } from '../../components/ui/useToast'
import { studyApi } from '../../services/api'
import { useJobPolling, type JobStatus } from '../../hooks/useJobPolling'

export interface GradingResult {
  score: number
  feedback: string
  comparisons: Array<{ student_point: string; source_match: string; similarity: number; assessment: string }>
}

export const ESSAY_DRAFT_STORAGE_KEY = 'smartedu_essay_draft'

export interface EssayTextStats {
  words: number
  chars: number
  paragraphs: number
  readingTimeMinutes: number
}

export interface EssayDraft {
  selectedDoc: string
  essay: string
  updatedAt: string
}

export function calculateEssayStats(text: string, wordsPerMinute = 200): EssayTextStats {
  const safe = typeof text === 'string' ? text : ''
  const trimmed = safe.trim()
  const words = trimmed ? trimmed.split(/\s+/).length : 0
  const paragraphs = trimmed
    ? trimmed.split(/\n\s*\n+/).filter((p) => p.trim().length > 0).length
    : 0
  const wpm = Number.isFinite(wordsPerMinute) && wordsPerMinute > 0 ? wordsPerMinute : 200
  const readingTimeMinutes = words === 0 ? 0 : Math.max(1, Math.ceil(words / wpm))

  return {
    words,
    chars: safe.length,
    paragraphs,
    readingTimeMinutes,
  }
}

export function readEssayDraft(): EssayDraft | null {
  if (typeof window === 'undefined') return null
  try {
    const raw = window.localStorage.getItem(ESSAY_DRAFT_STORAGE_KEY)
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return null
    }
    const obj = parsed as Partial<EssayDraft>
    const selectedDoc = typeof obj.selectedDoc === 'string' ? obj.selectedDoc : ''
    const essay = typeof obj.essay === 'string' ? obj.essay : ''
    const updatedAt = typeof obj.updatedAt === 'string' ? obj.updatedAt : ''

    if (!essay.trim() && !selectedDoc.trim()) {
      return null
    }

    return { selectedDoc, essay, updatedAt }
  } catch {
    return null
  }
}

export function saveEssayDraft(draft: { selectedDoc?: string; essay: string }): void {
  if (typeof window === 'undefined') return
  try {
    const selectedDoc = typeof draft.selectedDoc === 'string' ? draft.selectedDoc : ''
    const essay = typeof draft.essay === 'string' ? draft.essay : ''
    if (!essay.trim() && !selectedDoc.trim()) {
      window.localStorage.removeItem(ESSAY_DRAFT_STORAGE_KEY)
      return
    }
    const payload: EssayDraft = {
      selectedDoc,
      essay,
      updatedAt: new Date().toISOString(),
    }
    window.localStorage.setItem(ESSAY_DRAFT_STORAGE_KEY, JSON.stringify(payload))
  } catch {
    // ignore storage quota/private mode errors
  }
}

export function clearEssayDraft(): void {
  if (typeof window === 'undefined') return
  try {
    window.localStorage.removeItem(ESSAY_DRAFT_STORAGE_KEY)
  } catch {
    // ignore storage errors
  }
}

export type EssayReadinessLevel = 'empty' | 'too_short' | 'needs_structure' | 'ready'

export interface EssayReadinessResult {
  level: EssayReadinessLevel
  isReady: boolean
  label: string
  badgeVariant: 'default' | 'warning' | 'info' | 'success'
  warnings: string[]
}

export function evaluateEssayReadiness(text: string, minWords = 50): EssayReadinessResult {
  const stats = calculateEssayStats(text)
  const threshold = Number.isFinite(minWords) && minWords > 0 ? minWords : 50

  if (stats.words === 0) {
    return {
      level: 'empty',
      isReady: false,
      label: 'Chưa có nội dung',
      badgeVariant: 'default',
      warnings: ['Vui lòng nhập nội dung bài luận trước khi nộp chấm.'],
    }
  }

  if (stats.words < threshold) {
    return {
      level: 'too_short',
      isReady: false,
      label: 'Bài viết còn ngắn',
      badgeVariant: 'warning',
      warnings: [
        `Bài luận hiện có ${stats.words} từ, nên đạt tối thiểu ${threshold} từ để AI đánh giá chính xác.`,
      ],
    }
  }

  if (stats.paragraphs < 2) {
    return {
      level: 'needs_structure',
      isReady: true,
      label: 'Nên tách đoạn rõ hơn',
      badgeVariant: 'info',
      warnings: [
        'Gợi ý tách bài luận thành ít nhất 2 đoạn để lập luận mạch lạc hơn.',
      ],
    }
  }

  return {
    level: 'ready',
    isReady: true,
    label: 'Sẵn sàng nộp chấm',
    badgeVariant: 'success',
    warnings: [],
  }
}

export function formatGradingReportText(
  result: GradingResult | null,
  documentName?: string
): string {
  if (!result) {
    return 'Chưa có kết quả chấm điểm bài luận.'
  }

  const lines: string[] = [
    'BÁO CÁO CHẤM BÀI LUẬN AI · SMARTEDU',
    ...(documentName?.trim() ? [`Tài liệu đối chiếu: ${documentName.trim()}`] : []),
    `Điểm số: ${result.score}/10`,
    '',
    'Nhận xét & Góp ý:',
    result.feedback?.trim() || 'Không có nhận xét chi tiết.',
  ]

  if (Array.isArray(result.comparisons) && result.comparisons.length > 0) {
    lines.push('', 'Đối chiếu với nguồn tài liệu:')
    result.comparisons.forEach((c, idx) => {
      const simPct = Math.round((c.similarity ?? 0) * 100)
      lines.push(`${idx + 1}. [${c.assessment} · ${simPct}%] ${c.student_point}`)
      if (c.source_match) {
        lines.push(`   Nguồn đối chiếu: ${c.source_match}`)
      }
    })
  }

  return lines.join('\n')
}

export function EssayGrading() {
  const docs = useAppStore((s) => s.documents.items)
  const toast = useToast()
  const readyDocs = docs.filter((d) => d.status === 'ready')

  const [selectedDoc, setSelectedDoc] = useState(() => readEssayDraft()?.selectedDoc ?? '')
  const [essay, setEssay] = useState(() => readEssayDraft()?.essay ?? '')
  const [restoredDraft, setRestoredDraft] = useState(() =>
    Boolean(readEssayDraft()?.essay?.trim())
  )
  const [result, setResult] = useState<GradingResult | null>(null)
  const [jobId, setJobId] = useState<string | null>(null)
  const [copiedReport, setCopiedReport] = useState(false)

  const { loading, progress, start, stop, setProgress } = useJobPolling<GradingResult>({
    poll: async (): Promise<{ status: JobStatus; data?: GradingResult; error?: string }> => {
      if (!jobId) return { status: 'pending' }
      try {
        const res = await studyApi.getEssayJob(jobId)
        const data = res.data as
          | { status?: string; job_id?: string; score?: number; feedback?: string; comparisons?: GradingResult['comparisons'] }
          | GradingResult
        if ('score' in data && typeof data.score === 'number') {
          return { status: 'ready', data: data as GradingResult }
        }
        if ((data as { status?: string }).status === 'failed') {
          return { status: 'failed', error: 'Mô hình AI không thể chấm bài luận này.' }
        }
        return { status: 'processing' }
      } catch {
        return { status: 'processing' }
      }
    },
    onReady: (graded) => {
      setResult(graded)
      toast({ type: 'success', title: 'Đã hoàn tất chấm điểm', message: `Điểm số: ${graded.score}/10` })
    },
    onError: () => {
      toast({ type: 'error', title: 'Chấm điểm bài luận thất bại' })
    },
    errorTitle: 'Chấm điểm bài luận thất bại',
    timeoutTitle: 'Quá thời gian chấm bài luận',
  })

  const handleSelectDoc = (docId: string) => {
    setSelectedDoc(docId)
    saveEssayDraft({ selectedDoc: docId, essay })
  }

  const handleEssayChange = (value: string) => {
    setEssay(value)
    saveEssayDraft({ selectedDoc, essay: value })
    if (!value.trim()) {
      setRestoredDraft(false)
    }
  }

  const handleClearDraft = () => {
    clearEssayDraft()
    setEssay('')
    setRestoredDraft(false)
  }

  const handleGrade = async () => {
    if (!essay.trim()) {
      toast({ type: 'warning', title: 'Vui lòng viết bài luận trước' })
      return
    }
    if (!selectedDoc) {
      toast({ type: 'warning', title: 'Vui lòng chọn tài liệu tham chiếu' })
      return
    }
    try {
      const res = await studyApi.submitEssay({
        document_id: selectedDoc,
        essay_text: essay,
      })
      clearEssayDraft()
      setRestoredDraft(false)
      setResult(null)
      setJobId(res.data.job_id)
      setProgress(0)
      setTimeout(() => start(), 0)
    } catch {
      toast({ type: 'error', title: 'Chấm điểm bài luận thất bại' })
    }
  }

  const handleReset = () => {
    stop()
    clearEssayDraft()
    setRestoredDraft(false)
    setResult(null)
    setJobId(null)
    setEssay('')
  }

  const stats = calculateEssayStats(essay)
  const readiness = evaluateEssayReadiness(essay)
  const selectedDocName = readyDocs.find((d) => d.id === selectedDoc)?.name

  const handleCopyReport = async () => {
    const text = formatGradingReportText(result, selectedDocName)
    try {
      if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text)
      }
      setCopiedReport(true)
      toast({ type: 'success', title: 'Đã sao chép nhận xét chấm bài' })
      window.setTimeout(() => setCopiedReport(false), 2000)
    } catch {
      toast({ type: 'error', title: 'Không thể sao chép nhận xét lúc này' })
    }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        subtitle="Công cụ học tập"
        title="Chấm bài luận AI"
        description="Nhận đánh giá và nhận xét từ AI cho bài luận của bạn, so sánh đối chiếu với tài liệu gốc."
        icon={<PenLine />}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          {readyDocs.length === 0 ? (
            <EmptyState
              icon={<FileQuestion />}
              title="Chưa có tài liệu sẵn sàng"
              description="Vui lòng tải lên tài liệu trước để làm cơ sở đối chiếu và chấm bài luận."
            />
          ) : (
            <div className="space-y-4">
              <FormField label="Tài liệu tham chiếu" required>
                <Select
                  value={selectedDoc}
                  onChange={handleSelectDoc}
                  placeholder="Chọn tài liệu đối chiếu..."
                  options={readyDocs.map((d) => ({ value: d.id, label: d.name }))}
                />
              </FormField>

              {(restoredDraft || essay.trim().length > 0) && (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  {restoredDraft ? (
                    <Badge variant="info" label="Đã khôi phục bản nháp" />
                  ) : (
                    <span className="text-xs text-muted-foreground">Đang tự động lưu bản nháp</span>
                  )}
                  <button
                    type="button"
                    onClick={handleClearDraft}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-muted-foreground hover:text-destructive transition-colors"
                  >
                    <RotateCcw className="h-3 w-3" />
                    <span>Xóa nháp</span>
                  </button>
                </div>
              )}

              <FormField label="Nội dung bài luận của bạn" required>
                <Textarea
                  value={essay}
                  onChange={(e) => handleEssayChange(e.target.value)}
                  placeholder="Viết hoặc dán nội dung bài luận của bạn vào đây..."
                  rows={14}
                />
              </FormField>

              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs text-muted-foreground tabular-nums">
                    {stats.words} từ · {stats.chars} ký tự · {stats.paragraphs} đoạn · ~{stats.readingTimeMinutes} phút đọc
                  </p>
                  <Badge variant={readiness.badgeVariant} label={readiness.label} dot />
                </div>

                {essay.trim().length > 0 && readiness.warnings.length > 0 && (
                  <p className="text-xs text-amber-700 dark:text-amber-300 bg-amber-500/10 border border-amber-500/20 rounded-lg px-2.5 py-1.5">
                    {readiness.warnings[0]}
                  </p>
                )}

                <div className="flex justify-end gap-2 pt-1">
                  <Button onClick={handleReset} variant="ghost" size="sm" icon={<RotateCcw className="h-3.5 w-3.5" />}>
                    Xóa làm lại
                  </Button>
                  <Button
                    onClick={handleGrade}
                    loading={loading}
                    size="sm"
                    icon={<Sparkles className="h-3.5 w-3.5" />}
                  >
                    Chấm điểm bài luận
                  </Button>
                </div>
              </div>
            </div>
          )}
        </Card>

        <div>
          {loading ? (
            <Card className="p-12">
              <div className="flex flex-col items-center text-center">
                <Spinner size="lg" />
                <p className="mt-4 text-sm font-semibold text-foreground">Đang phân tích bài luận của bạn</p>
                <p className="mt-1 text-xs text-muted-foreground">Đang đối chiếu nội dung với tài liệu tham chiếu... {progress}%</p>
              </div>
            </Card>
          ) : result ? (
            <Card className="p-5 animate-slide-in-from-bottom">
              <div className="flex items-center gap-4 pb-4 border-b border-border">
                <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-accent text-primary-foreground shadow-glow">
                  <div className="text-center">
                    <div className="font-display text-2xl font-bold tabular-nums">{result.score}</div>
                    <div className="text-2xs opacity-80 -mt-1">/10</div>
                  </div>
                </div>
                <div>
                  <p className="text-sm font-semibold text-foreground">Điểm tổng quan</p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {result.score >= 8 ? 'Bài viết rất xuất sắc!' : result.score >= 6 ? 'Tốt, còn một số điểm cần cải thiện' : 'Cần đào sâu nội dung hơn'}
                  </p>
                </div>
                <div className="ml-auto flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => void handleCopyReport()}
                    icon={
                      copiedReport ? (
                        <Check className="h-3.5 w-3.5 text-emerald-500" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )
                    }
                  >
                    {copiedReport ? 'Đã sao chép' : 'Sao chép nhận xét'}
                  </Button>
                  <Award className="h-5 w-5 text-accent shrink-0" />
                </div>
              </div>

              <div className="mt-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                  Nhận xét & Góp ý
                </p>
                <div className="rounded-lg border border-border bg-muted/30 p-3">
                  <p className="text-sm text-foreground/90 leading-relaxed">{result.feedback}</p>
                </div>
              </div>

              {result.comparisons && result.comparisons.length > 0 && (
                <div className="mt-4">
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                    Đối chiếu với nguồn tài liệu
                  </p>
                  <div className="space-y-2">
                    {result.comparisons.map((c, i) => {
                      const simPct = Math.round(c.similarity * 100)
                      return (
                        <div
                          key={i}
                          className="rounded-lg border border-border bg-surface-elevated p-3 space-y-1.5"
                        >
                          <div className="flex items-start gap-2">
                            <CheckCircle2 className="h-3.5 w-3.5 text-primary mt-0.5 shrink-0" />
                            <p className="text-sm text-foreground">{c.student_point}</p>
                          </div>
                          <div className="flex items-start gap-2 pl-5">
                            <FileText className="h-3 w-3 text-muted-foreground mt-1 shrink-0" />
                            <p className="text-xs text-muted-foreground">{c.source_match}</p>
                          </div>
                          <div className="flex items-center gap-2 pl-5 pt-1">
                            <Badge
                              variant={simPct >= 80 ? 'success' : simPct >= 50 ? 'warning' : 'error'}
                              label={c.assessment}
                            />
                            <span className="text-2xs text-muted-foreground tabular-nums">{simPct}% độ trùng khớp</span>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}
            </Card>
          ) : (
            <EmptyState
              icon={<Sparkles />}
              title="Sẵn sàng chấm điểm"
              description="Nhập hoặc dán bài luận ở khung bên trái, sau đó bấm Chấm điểm bài luận để AI phân tích và đối chiếu tài liệu."
              className="h-full"
            />
          )}
        </div>
      </div>
    </div>
  )
}
