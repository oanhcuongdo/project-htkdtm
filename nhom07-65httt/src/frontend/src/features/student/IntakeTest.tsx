'use client'

import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Award,
  CheckCircle2,
  ClipboardCheck,
  FastForward,
  RotateCcw,
  Save,
  Sparkles,
  Target,
} from 'lucide-react'
import api from '../../services/api'
import { useAppStore } from '../../stores/appStore'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Progress } from '../../components/ui/Progress'
import { useToast } from '../../components/ui/useToast'
import { cn } from '../../utils/cn'

export interface IntakeTestResult {
  score: number
  total: number
  percentage: number
  level: 'Cơ bản' | 'Trung cấp' | 'Nâng cao'
  completedAt: string
  recommendedTrack: string
}

interface Question {
  id: string | number
  topic: string
  question: string
  options: string[]
  correctIndex?: number
}

const INTAKE_QUESTIONS: Question[] = [
  {
    id: 1,
    topic: 'Tư duy lập trình',
    question: 'Độ phức tạp thời gian trung bình của thuật toán tìm kiếm nhị phân (Binary Search) trên mảng đã sắp xếp là gì?',
    options: ['O(1)', 'O(log n)', 'O(n)', 'O(n log n)'],
    correctIndex: 1,
  },
  {
    id: 2,
    topic: 'Cơ sở dữ liệu',
    question: 'Trong SQL, mệnh đề nào được dùng để lọc các nhóm dữ liệu sau khi đã thực hiện GROUP BY?',
    options: ['WHERE', 'ORDER BY', 'HAVING', 'DISTINCT'],
    correctIndex: 2,
  },
  {
    id: 3,
    topic: 'Phát triển Web',
    question: 'Mã trạng thái HTTP 403 Forbidden có ý nghĩa gì?',
    options: [
      'Không tìm thấy tài nguyên yêu cầu',
      'Lỗi máy chủ nội bộ',
      'Người dùng chưa đăng nhập',
      'Máy chủ hiểu yêu cầu nhưng từ chối cấp quyền truy cập',
    ],
    correctIndex: 3,
  },
  {
    id: 4,
    topic: 'Kiến trúc hệ thống',
    question: 'Trong mô hình RESTful API, phương thức HTTP nào thường dùng để cập nhật một phần dữ liệu của tài nguyên?',
    options: ['GET', 'POST', 'PATCH', 'DELETE'],
    correctIndex: 2,
  },
  {
    id: 5,
    topic: 'AI & Dữ liệu',
    question: 'Hiện tượng mô hình học máy hoạt động rất tốt trên tập huấn luyện nhưng kém trên dữ liệu mới gọi là gì?',
    options: ['Overfitting', 'Underfitting', 'Normalization', 'Tokenization'],
    correctIndex: 0,
  },
]

export function getIntakeStorageKey(userKey?: string) {
  return `smartedu_intake_result_${userKey || 'guest'}`
}

export type IntakeDraftAnswers = Record<string, number>

const INTAKE_DRAFT_STORAGE_PREFIX = 'smartedu_intake_draft_'

export function getIntakeDraftStorageKey(userKey?: string): string {
  return `${INTAKE_DRAFT_STORAGE_PREFIX}${userKey || 'guest'}`
}

function getIntakeStorage(): Storage | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return null
    return window.localStorage
  } catch {
    return null
  }
}

function sanitizeIntakeDraft(value: unknown): IntakeDraftAnswers {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return {}
  const cleaned: IntakeDraftAnswers = {}
  for (const [questionId, optionIndex] of Object.entries(value as Record<string, unknown>)) {
    if (typeof optionIndex === 'number' && Number.isInteger(optionIndex) && optionIndex >= 0) {
      cleaned[questionId] = optionIndex
    }
  }
  return cleaned
}

export function saveIntakeDraft(userKey: string | undefined, answers: IntakeDraftAnswers): void {
  const storage = getIntakeStorage()
  if (!storage) return
  const cleaned = sanitizeIntakeDraft(answers)
  try {
    if (Object.keys(cleaned).length === 0) {
      storage.removeItem(getIntakeDraftStorageKey(userKey))
      return
    }
    storage.setItem(
      getIntakeDraftStorageKey(userKey),
      JSON.stringify({ answers: cleaned, updated_at: new Date().toISOString() })
    )
  } catch {
    // Bỏ qua khi localStorage bị khóa hoặc đầy dung lượng
  }
}

export function readIntakeDraft(userKey?: string): IntakeDraftAnswers | null {
  const storage = getIntakeStorage()
  if (!storage) return null
  try {
    const raw = storage.getItem(getIntakeDraftStorageKey(userKey))
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    const candidate =
      parsed && typeof parsed === 'object' && 'answers' in parsed
        ? (parsed as { answers: unknown }).answers
        : parsed
    const cleaned = sanitizeIntakeDraft(candidate)
    return Object.keys(cleaned).length > 0 ? cleaned : null
  } catch {
    return null
  }
}

export function clearIntakeDraft(userKey?: string): void {
  const storage = getIntakeStorage()
  if (!storage) return
  try {
    storage.removeItem(getIntakeDraftStorageKey(userKey))
  } catch {
    // Bỏ qua khi localStorage bị khóa
  }
}

export interface IntakeProgressSummary {
  totalQuestions: number
  answeredCount: number
  unansweredIndices: number[]
  unansweredIds: string[]
  completionPercent: number
  isComplete: boolean
}

export function evaluateIntakeProgress(
  questionIds: Array<string | number>,
  answers: IntakeDraftAnswers
): IntakeProgressSummary {
  const totalQuestions = questionIds.length
  if (totalQuestions === 0) {
    return {
      totalQuestions: 0,
      answeredCount: 0,
      unansweredIndices: [],
      unansweredIds: [],
      completionPercent: 0,
      isComplete: false,
    }
  }

  const unansweredIndices: number[] = []
  const unansweredIds: string[] = []
  let answeredCount = 0

  questionIds.forEach((qid, idx) => {
    const key = String(qid)
    const value = answers[key]
    if (typeof value === 'number' && Number.isInteger(value) && value >= 0) {
      answeredCount += 1
    } else {
      unansweredIndices.push(idx)
      unansweredIds.push(key)
    }
  })

  const completionPercent = Math.round((answeredCount / totalQuestions) * 100)
  return {
    totalQuestions,
    answeredCount,
    unansweredIndices,
    unansweredIds,
    completionPercent,
    isComplete: unansweredIndices.length === 0,
  }
}

export function IntakeTest() {
  const router = useRouter()
  const toast = useToast()
  const user = useAppStore((s) => s.auth.user)
  const userKey = user?.email || user?.id
  const storageKey = getIntakeStorageKey(userKey)

  const [step, setStep] = useState<'intro' | 'quiz' | 'result'>('intro')
  const [questions, setQuestions] = useState<Question[]>(INTAKE_QUESTIONS)
  const [usingServerQuestions, setUsingServerQuestions] = useState(false)
  const [currentIndex, setCurrentIndex] = useState(0)
  const [answers, setAnswers] = useState<IntakeDraftAnswers>(
    () => readIntakeDraft(user?.email || user?.id) || {}
  )
  const [draftRestored, setDraftRestored] = useState<boolean>(
    () => Boolean(readIntakeDraft(user?.email || user?.id))
  )
  const [result, setResult] = useState<IntakeTestResult | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    let cancelled = false
    api
      .get('/intake/questions')
      .then((res) => {
        if (cancelled) return
        const rows = res.data?.questions as Array<{
          question_id: string
          skill_id: string
          difficulty: string
          prompt: string
          options: string[]
        }>
        if (Array.isArray(rows) && rows.length > 0) {
          setQuestions(
            rows.map((q) => ({
              id: q.question_id,
              topic: `${q.skill_id} · ${q.difficulty}`,
              question: q.prompt,
              options: q.options,
            }))
          )
          setUsingServerQuestions(true)
        }
      })
      .catch(() => {
        // Keep local fallback questions when offline
      })

    api
      .get('/student/profile')
      .then((res) => {
        if (cancelled) return
        if (res.data?.intake_result) {
          setResult(res.data.intake_result as IntakeTestResult)
        }
      })
      .catch(() => {
        try {
          const saved = localStorage.getItem(storageKey)
          if (saved) {
            setResult(JSON.parse(saved) as IntakeTestResult)
          }
        } catch {
          // Ignore parse errors
        }
      })

    return () => {
      cancelled = true
    }
  }, [storageKey])

  const currentQuestion = questions[currentIndex] || questions[0]
  const intakeProgress = useMemo(
    () =>
      evaluateIntakeProgress(
        questions.map((q) => q.id),
        answers
      ),
    [questions, answers]
  )
  const answeredCount = intakeProgress.answeredCount
  const progressPct = intakeProgress.completionPercent

  const handleJumpToNextUnanswered = () => {
    if (intakeProgress.unansweredIndices.length === 0) return
    const nextAfterCurrent = intakeProgress.unansweredIndices.find((idx) => idx > currentIndex)
    setCurrentIndex(
      nextAfterCurrent !== undefined ? nextAfterCurrent : intakeProgress.unansweredIndices[0]
    )
  }

  const handleSelectOption = (optionIndex: number) => {
    const next = {
      ...answers,
      [String(currentQuestion.id)]: optionIndex,
    }
    setAnswers(next)
    saveIntakeDraft(userKey, next)
  }

  const handleSubmit = async () => {
    if (answeredCount < questions.length) {
      toast({
        type: 'warning',
        title: `Bạn mới trả lời ${answeredCount}/${questions.length} câu hỏi`,
      })
      return
    }

    if (usingServerQuestions) {
      setSubmitting(true)
      try {
        const res = await api.post('/intake/submit', { answers })
        const raw = res.data as IntakeTestResult & { recommended_track?: string }
        const serverResult: IntakeTestResult = {
          ...raw,
          recommendedTrack: raw.recommendedTrack || raw.recommended_track || '',
        }
        try {
          localStorage.setItem(storageKey, JSON.stringify(serverResult))
        } catch {
          // Ignore storage quota errors
        }
        clearIntakeDraft(userKey)
        setDraftRestored(false)
        setResult(serverResult)
        setStep('result')
        toast({ type: 'success', title: 'Đã chấm điểm & cập nhật hồ sơ năng lực!' })
        return
      } catch {
        toast({ type: 'error', title: 'Không thể nộp bài lên máy chủ. Vui lòng thử lại.' })
        return
      } finally {
        setSubmitting(false)
      }
    }

    let score = 0
    questions.forEach((q) => {
      if (answers[String(q.id)] === q.correctIndex) score += 1
    })

    const percentage = Math.round((score / questions.length) * 100)
    let level: IntakeTestResult['level'] = 'Cơ bản'
    let recommendedTrack = 'Lộ trình Nền tảng: Củng cố tư duy thuật toán, SQL cơ bản và Web nền tảng.'

    if (percentage >= 80) {
      level = 'Nâng cao'
      recommendedTrack = 'Lộ trình Chuyên sâu: Thiết kế hệ thống, tối ưu hiệu năng và ứng dụng AI thực chiến.'
    } else if (percentage >= 50) {
      level = 'Trung cấp'
      recommendedTrack = 'Lộ trình Thực hành: Xây dựng dự án Full-stack, REST API và phân tích dữ liệu.'
    }

    const newResult: IntakeTestResult = {
      score,
      total: questions.length,
      percentage,
      level,
      completedAt: new Date().toISOString(),
      recommendedTrack,
    }

    try {
      localStorage.setItem(storageKey, JSON.stringify(newResult))
    } catch {
      // Ignore storage quota errors
    }

    clearIntakeDraft(userKey)
    setDraftRestored(false)
    setResult(newResult)
    setStep('result')
    toast({ type: 'success', title: 'Đã hoàn thành bài kiểm tra đầu vào!' })
  }

  const handleStartOver = () => {
    clearIntakeDraft(userKey)
    setAnswers({})
    setDraftRestored(false)
    setCurrentIndex(0)
    setStep('quiz')
  }

  const handleResumeDraft = () => {
    setCurrentIndex(0)
    setStep('quiz')
  }

  if (step === 'intro') {
    return (
      <div className="max-w-3xl mx-auto space-y-6 animate-fade-in font-body">
        <div className="rounded-2xl border border-border bg-gradient-to-br from-primary/10 via-accent/5 to-surface-elevated p-6 sm:p-8 shadow-soft space-y-4">
          <div className="flex items-center gap-2">
            <Badge variant="primary" label="Đánh giá năng lực đầu vào" dot />
            {result && <Badge variant="success" label={`Trình độ hiện tại: ${result.level}`} />}
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">
            Bài kiểm tra đầu vào (Intake Test)
          </h1>
          <p className="text-sm sm:text-base text-muted-foreground leading-relaxed">
            Hoàn thành nhanh {questions.length} câu hỏi trắc nghiệm để hệ thống SmartEdu xác định đúng trình độ hiện tại và gợi ý lộ trình học tập phù hợp nhất cho bạn.
          </p>

          <div className="grid gap-3 sm:grid-cols-3 pt-2">
            <div className="rounded-xl border border-border/80 bg-surface-elevated/80 p-3.5">
              <p className="text-xs text-muted-foreground">Số lượng câu hỏi</p>
              <p className="text-lg font-bold text-foreground mt-0.5">{questions.length} câu trắc nghiệm</p>
            </div>
            <div className="rounded-xl border border-border/80 bg-surface-elevated/80 p-3.5">
              <p className="text-xs text-muted-foreground">Thời gian dự kiến</p>
              <p className="text-lg font-bold text-foreground mt-0.5">~ {questions.length > 10 ? 5 : 3} phút</p>
            </div>
            <div className="rounded-xl border border-border/80 bg-surface-elevated/80 p-3.5">
              <p className="text-xs text-muted-foreground">Kết quả</p>
              <p className="text-lg font-bold text-foreground mt-0.5">Chấm điểm tức thì</p>
            </div>
          </div>

          {answeredCount > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-primary/25 bg-surface-elevated/90 px-4 py-3 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="info" label="Đã khôi phục bài làm nháp" />
                <span className="text-muted-foreground">
                  Bạn đã hoàn thành <strong className="text-foreground">{answeredCount}/{questions.length}</strong> câu hỏi.
                </span>
              </div>
              <Button size="sm" variant="ghost" icon={<RotateCcw className="h-3.5 w-3.5" />} onClick={handleStartOver}>
                Làm lại từ đầu
              </Button>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3 pt-3">
            {answeredCount > 0 ? (
              <>
                <Button onClick={handleResumeDraft} icon={<ClipboardCheck className="h-4 w-4" />}>
                  Tiếp tục bài làm nháp
                </Button>
                <Button variant="outline" onClick={handleStartOver} icon={<RotateCcw className="h-4 w-4" />}>
                  Làm lại từ đầu
                </Button>
              </>
            ) : (
              <Button onClick={handleStartOver} icon={<ClipboardCheck className="h-4 w-4" />}>
                {result ? 'Làm lại bài kiểm tra' : 'Bắt đầu làm bài ngay'}
              </Button>
            )}
            {result && (
              <Button variant="outline" onClick={() => setStep('result')}>
                Xem lại kết quả gần nhất
              </Button>
            )}
          </div>
        </div>
      </div>
    )
  }

  if (step === 'result' && result) {
    return (
      <div className="max-w-3xl mx-auto space-y-6 animate-fade-in font-body">
        <Card padding="responsive" className="border-border shadow-soft bg-surface-elevated space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-5">
            <div className="flex items-center gap-3.5">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                <Award className="h-6 w-6" />
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                  Hoàn thành đánh giá
                </p>
                <h1 className="text-xl sm:text-2xl font-bold text-foreground">
                  Trình độ đề xuất: {result.level}
                </h1>
              </div>
            </div>
            <div className="rounded-xl border border-primary/20 bg-primary/5 px-4 py-2.5 text-center">
              <p className="text-xs text-muted-foreground">Điểm số của bạn</p>
              <p className="text-2xl font-bold text-primary tabular-nums">
                {result.score}/{result.total} ({result.percentage}%)
              </p>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-muted/20 p-4 space-y-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
              <Sparkles className="h-4 w-4 text-primary" />
              <span>Lộ trình gợi ý cho bạn</span>
            </div>
            <p className="text-sm text-muted-foreground leading-relaxed">{result.recommendedTrack}</p>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <Button variant="outline" onClick={handleStartOver} icon={<RotateCcw className="h-4 w-4" />}>
              Làm lại bài kiểm tra
            </Button>
            <div className="flex flex-wrap gap-2.5">
              <Button variant="outline" onClick={() => router.push('/app/student/profile')}>
                Về hồ sơ học tập
              </Button>
              <Button onClick={() => router.push('/app/student/browse')} icon={<Target className="h-4 w-4" />}>
                Khám phá khóa học phù hợp
              </Button>
            </div>
          </div>
        </Card>
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6 animate-fade-in font-body">
      {(draftRestored || answeredCount > 0) && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-primary/25 bg-primary/5 px-3.5 py-2">
          <div className="flex flex-wrap items-center gap-2">
            {draftRestored ? (
              <Badge variant="info" label="Đã khôi phục bài làm nháp" />
            ) : (
              <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                <Save className="h-3.5 w-3.5 text-primary" />
                Bài làm đang được tự động lưu nháp
              </span>
            )}
          </div>
          <Button
            size="sm"
            variant="ghost"
            icon={<RotateCcw className="h-3.5 w-3.5" />}
            onClick={handleStartOver}
          >
            Làm lại từ đầu
          </Button>
        </div>
      )}

      {/* Progress Header */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-muted-foreground">
          <span>
            Câu {currentIndex + 1} / {questions.length} · <strong className="text-foreground">{currentQuestion.topic}</strong>
          </span>
          <span className="tabular-nums text-foreground font-semibold">
            {answeredCount} / {questions.length} câu đã hoàn thành ({progressPct}%)
          </span>
        </div>
        <Progress
          value={progressPct}
          size="md"
          variant={progressPct === 100 ? 'success' : 'default'}
        />
      </div>

      {/* Quick Question Navigation */}
      <Card padding="sm" className="border-border bg-surface-elevated space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
            <span className="font-semibold uppercase tracking-wider text-foreground">
              Điều hướng nhanh
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500/20 border border-emerald-500/50" />
              Đã làm ({answeredCount})
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="h-2.5 w-2.5 rounded-sm bg-muted border border-border" />
              Chưa làm ({intakeProgress.unansweredIndices.length})
            </span>
          </div>

          {!intakeProgress.isComplete && (
            <Button
              size="sm"
              variant="outline"
              icon={<FastForward className="h-3.5 w-3.5" />}
              onClick={handleJumpToNextUnanswered}
            >
              Câu chưa làm tiếp theo
            </Button>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5">
          {questions.map((q, idx) => {
            const isAnswered = typeof answers[String(q.id)] === 'number'
            const isActive = idx === currentIndex
            return (
              <button
                key={q.id}
                type="button"
                onClick={() => setCurrentIndex(idx)}
                aria-label={`Câu ${idx + 1}${isAnswered ? ' (đã làm)' : ' (chưa làm)'}`}
                className={cn(
                  'flex h-8 w-8 items-center justify-center rounded-lg text-xs font-semibold transition-all',
                  isActive
                    ? 'bg-primary text-primary-foreground ring-2 ring-primary/30 ring-offset-1'
                    : isAnswered
                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/25'
                      : 'bg-muted text-muted-foreground border border-border hover:text-foreground'
                )}
              >
                {idx + 1}
              </button>
            )
          })}
        </div>
      </Card>

      {/* Question Card */}
      <Card padding="responsive" className="border-border shadow-soft bg-surface-elevated space-y-6">
        <h2 className="text-lg sm:text-xl font-semibold text-foreground leading-snug">
          {currentQuestion.question}
        </h2>

        <div className="space-y-3">
          {currentQuestion.options.map((option, idx) => {
            const selected = answers[String(currentQuestion.id)] === idx
            return (
              <button
                key={idx}
                type="button"
                onClick={() => handleSelectOption(idx)}
                className={cn(
                  'w-full flex items-center gap-3 rounded-xl border p-4 text-left text-sm transition-all',
                  selected
                    ? 'border-primary bg-primary/10 text-foreground font-medium shadow-xs'
                    : 'border-border bg-background hover:border-primary/40 hover:bg-muted/40 text-foreground/90'
                )}
              >
                <span
                  className={cn(
                    'flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-xs font-bold',
                    selected
                      ? 'border-primary bg-primary text-primary-foreground'
                      : 'border-border text-muted-foreground'
                  )}
                >
                  {String.fromCharCode(65 + idx)}
                </span>
                <span className="flex-1">{option}</span>
                {selected && <CheckCircle2 className="h-4 w-4 text-primary shrink-0" />}
              </button>
            )
          })}
        </div>

        {/* Pre-Submit Completion Status */}
        {!intakeProgress.isComplete ? (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-800 dark:text-amber-300">
            <div className="flex items-start gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>
                Còn <strong>{intakeProgress.unansweredIndices.length}</strong> câu chưa trả lời (
                {intakeProgress.unansweredIndices
                  .slice(0, 5)
                  .map((i) => `Câu ${i + 1}`)
                  .join(', ')}
                {intakeProgress.unansweredIndices.length > 5 ? ', ...' : ''}). Hãy hoàn thành đủ trước khi nộp bài.
              </span>
            </div>
            <Button size="sm" variant="outline" onClick={handleJumpToNextUnanswered}>
              Đi tới câu chưa làm
            </Button>
          </div>
        ) : (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-xs font-medium text-emerald-700 dark:text-emerald-400">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>
              Đã trả lời đủ {intakeProgress.totalQuestions}/{intakeProgress.totalQuestions} câu — bạn có thể nộp bài ngay.
            </span>
          </div>
        )}

        {/* Navigation Buttons */}
        <div className="flex items-center justify-between border-t border-border pt-4">
          <Button
            variant="outline"
            onClick={() => setCurrentIndex((prev) => Math.max(0, prev - 1))}
            disabled={currentIndex === 0}
            icon={<ArrowLeft className="h-4 w-4" />}
          >
            Câu trước
          </Button>

          {currentIndex < questions.length - 1 ? (
            <Button
              onClick={() => setCurrentIndex((prev) => prev + 1)}
              icon={<ArrowRight className="h-4 w-4" />}
            >
              Câu tiếp theo
            </Button>
          ) : (
            <Button
              onClick={handleSubmit}
              disabled={submitting}
              icon={<CheckCircle2 className="h-4 w-4" />}
            >
              {submitting ? 'Đang chấm điểm...' : 'Nộp bài & Xem kết quả'}
            </Button>
          )}
        </div>
      </Card>
    </div>
  )
}