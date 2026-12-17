/* eslint-disable react-hooks/set-state-in-effect */
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  Award,
  CheckCircle2,
  Clock,
  Flag,
  HelpCircle,
  Play,
  RotateCcw,
  Save,
  Trophy,
  XCircle,
} from 'lucide-react'
import { Modal } from '../../components/ui/Modal'
import { Button } from '../../components/ui/Button'
import { Badge } from '../../components/ui/Badge'
import { Progress } from '../../components/ui/Progress'
import { Skeleton } from '../../components/ui/Skeleton'
import { useToast } from '../../components/ui/useToast'
import {
  quizzesApi,
  type QuizAttempt,
  type QuizAttemptResult,
  type QuizStudent,
} from '../../services/api'
import { cn } from '../../utils/cn'

interface LessonQuizModalProps {
  open: boolean
  onClose: () => void
  lessonId: string
  lessonTitle: string
  onQuizCompleted?: () => void
}

type ModalView = 'overview' | 'taking' | 'result'
type QuestionFilter = 'all' | 'unanswered' | 'flagged'

export interface QuizResultSummaryInput {
  totalQuestions: number
  answersDetail?: Array<{
    is_correct: boolean
    selected_answers?: string[]
  }> | null
  score?: number | null
  passingScore?: number
  passed?: boolean | null
}

export interface QuizResultSummary {
  totalQuestions: number
  correctCount: number
  wrongCount: number
  unansweredCount: number
  accuracyPercent: number
  passed: boolean
  statusLabel: 'Đạt' | 'Cần ôn lại'
}

export function summarizeQuizResult(input: QuizResultSummaryInput): QuizResultSummary {
  const safeTotal = Math.max(0, Math.floor(input.totalQuestions))
  const details = Array.isArray(input.answersDetail) ? input.answersDetail : null
  const passingScore = input.passingScore ?? 70

  let correctCount = 0
  let wrongCount = 0
  let unansweredCount = 0
  let effectiveTotal = safeTotal

  if (details !== null) {
    effectiveTotal = Math.max(safeTotal, details.length)
    for (const item of details) {
      if (item.is_correct) {
        correctCount += 1
      } else if (Array.isArray(item.selected_answers) && item.selected_answers.length === 0) {
        unansweredCount += 1
      } else {
        wrongCount += 1
      }
    }
    unansweredCount += Math.max(0, safeTotal - details.length)
  } else if (typeof input.score === 'number' && Number.isFinite(input.score) && safeTotal > 0) {
    const clampedScore = Math.max(0, Math.min(100, input.score))
    correctCount = Math.round((clampedScore / 100) * safeTotal)
    wrongCount = Math.max(0, safeTotal - correctCount)
  } else {
    unansweredCount = safeTotal
  }

  const accuracyPercent =
    details !== null
      ? effectiveTotal > 0
        ? Math.round((correctCount / effectiveTotal) * 100)
        : 0
      : typeof input.score === 'number' && Number.isFinite(input.score)
        ? Math.max(0, Math.min(100, Math.round(input.score)))
        : 0

  const passed =
    typeof input.passed === 'boolean'
      ? input.passed
      : typeof input.score === 'number' && Number.isFinite(input.score)
        ? input.score >= passingScore
        : accuracyPercent >= passingScore

  return {
    totalQuestions: effectiveTotal,
    correctCount,
    wrongCount,
    unansweredCount,
    accuracyPercent,
    passed,
    statusLabel: passed ? 'Đạt' : 'Cần ôn lại',
  }
}

export type QuizDraftAnswers = Record<string, string[]>

const QUIZ_DRAFT_STORAGE_PREFIX = 'smartedu_quiz_draft_'

export function getQuizDraftKey(lessonId: string, quizId?: string | null): string {
  return `${QUIZ_DRAFT_STORAGE_PREFIX}${quizId || 'quiz'}_${lessonId}`
}

function getDraftStorage(): Storage | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return null
    return window.localStorage
  } catch {
    return null
  }
}

function sanitizeDraftAnswers(value: unknown): QuizDraftAnswers {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return {}
  const result: QuizDraftAnswers = {}
  for (const [questionId, answers] of Object.entries(value as Record<string, unknown>)) {
    if (!Array.isArray(answers)) continue
    const cleaned = answers.filter((item): item is string => typeof item === 'string')
    if (cleaned.length > 0) result[questionId] = cleaned
  }
  return result
}

export function saveQuizDraft(
  lessonId: string,
  quizId: string | null | undefined,
  answers: QuizDraftAnswers
): void {
  const storage = getDraftStorage()
  if (!storage || !lessonId) return
  const cleaned = sanitizeDraftAnswers(answers)
  try {
    if (Object.keys(cleaned).length === 0) {
      storage.removeItem(getQuizDraftKey(lessonId, quizId))
      return
    }
    storage.setItem(
      getQuizDraftKey(lessonId, quizId),
      JSON.stringify({ answers: cleaned, updated_at: new Date().toISOString() })
    )
  } catch {
    // Bỏ qua khi localStorage bị khóa hoặc đầy dung lượng
  }
}

export function readQuizDraft(
  lessonId: string,
  quizId: string | null | undefined
): QuizDraftAnswers | null {
  const storage = getDraftStorage()
  if (!storage || !lessonId) return null
  try {
    const raw = storage.getItem(getQuizDraftKey(lessonId, quizId))
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    const answers = sanitizeDraftAnswers(
      parsed && typeof parsed === 'object' && 'answers' in parsed
        ? (parsed as { answers: unknown }).answers
        : null
    )
    return Object.keys(answers).length > 0 ? answers : null
  } catch {
    return null
  }
}

export function clearQuizDraft(lessonId: string, quizId: string | null | undefined): void {
  const storage = getDraftStorage()
  if (!storage || !lessonId) return
  try {
    storage.removeItem(getQuizDraftKey(lessonId, quizId))
  } catch {
    // Bỏ qua khi localStorage bị khóa
  }
}

export function LessonQuizModal({
  open,
  onClose,
  lessonId,
  lessonTitle,
  onQuizCompleted,
}: LessonQuizModalProps) {
  const toast = useToast()

  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [starting, setStarting] = useState(false)
  const [quiz, setQuiz] = useState<QuizStudent | null>(null)
  const [attempts, setAttempts] = useState<QuizAttempt[]>([])
  const [view, setView] = useState<ModalView>('overview')

  // Taking state
  const [currentAttempt, setCurrentAttempt] = useState<QuizAttempt | null>(null)
  const [selectedAnswers, setSelectedAnswers] = useState<Record<string, string[]>>({})
  const [timeLeftSeconds, setTimeLeftSeconds] = useState<number | null>(null)
  const [activeQuestionIndex, setActiveQuestionIndex] = useState(0)

  // Draft state
  const [draftRestored, setDraftRestored] = useState(false)

  // Flag & filter state
  const [flaggedQuestionIds, setFlaggedQuestionIds] = useState<string[]>([])
  const [questionFilter, setQuestionFilter] = useState<QuestionFilter>('all')

  // Result state
  const [lastResult, setLastResult] = useState<QuizAttemptResult | null>(null)

  const loadQuizData = useCallback(async () => {
    if (!lessonId) return
    setLoading(true)
    try {
      const [quizRes, attemptsRes] = await Promise.all([
        quizzesApi.getStudentQuiz(lessonId).catch(() => null),
        quizzesApi.getMyAttempts(lessonId).catch(() => ({ data: [] as QuizAttempt[] })),
      ])

      if (quizRes?.data) {
        setQuiz(quizRes.data)
      } else {
        setQuiz(null)
      }

      setAttempts(attemptsRes?.data || [])
    } catch (err) {
      console.error('Failed to load lesson quiz:', err)
      toast({ type: 'error', title: 'Không thể tải thông tin bài trắc nghiệm' })
    } finally {
      setLoading(false)
    }
  }, [lessonId, toast])

  useEffect(() => {
    if (open) {
      setView('overview')
      setSelectedAnswers({})
      setLastResult(null)
      setCurrentAttempt(null)
      setDraftRestored(false)
      loadQuizData()
    }
  }, [open, loadQuizData])

  const handleSubmitAttempt = useCallback(async () => {
    if (!currentAttempt) return
    setSubmitting(true)
    try {
      const answersPayload = Object.entries(selectedAnswers).map(([question_id, selected_answers]) => ({
        question_id,
        selected_answers,
      }))

      const res = await quizzesApi.submitAttempt(lessonId, currentAttempt.id, answersPayload)
      clearQuizDraft(lessonId, quiz?.id)
      setDraftRestored(false)
      setFlaggedQuestionIds([])
      setQuestionFilter('all')
      setLastResult(res.data)
      setView('result')

      // Refresh attempts history
      const attemptsRes = await quizzesApi.getMyAttempts(lessonId).catch(() => null)
      if (attemptsRes?.data) {
        setAttempts(attemptsRes.data)
      }

      if (res.data.passed) {
        toast({ type: 'success', title: 'Chúc mừng! Bạn đã vượt qua bài trắc nghiệm' })
      } else {
        toast({ type: 'info', title: 'Bạn chưa đạt điểm qua môn. Hãy ôn tập lại nhé!' })
      }

      onQuizCompleted?.()
    } catch (err: unknown) {
      const errMsg =
        typeof err === 'object' && err !== null && 'response' in err
          ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
          : null
      toast({ type: 'error', title: errMsg || 'Nộp bài trắc nghiệm thất bại' })
    } finally {
      setSubmitting(false)
    }
  }, [currentAttempt, selectedAnswers, lessonId, quiz, toast, onQuizCompleted])

  // Persist answers as a local draft while taking the quiz (survives F5)
  useEffect(() => {
    if (view !== 'taking' || !quiz) return
    saveQuizDraft(lessonId, quiz.id, selectedAnswers)
  }, [view, quiz, lessonId, selectedAnswers])

  // Timer countdown
  useEffect(() => {
    if (view !== 'taking' || timeLeftSeconds === null) return

    if (timeLeftSeconds <= 0) {
      handleSubmitAttempt()
      return
    }

    const timer = setInterval(() => {
      setTimeLeftSeconds((prev) => (prev !== null ? Math.max(0, prev - 1) : null))
    }, 1000)

    return () => clearInterval(timer)
  }, [view, timeLeftSeconds, handleSubmitAttempt])

  const passingScore = quiz?.passing_score || 70
  const questions = useMemo(() => quiz?.questions || [], [quiz])
  const maxAttempts = quiz?.max_attempts || 3
  const attemptsCount = attempts.length
  const canAttempt = attemptsCount < maxAttempts

  const bestAttempt = useMemo(() => {
    if (attempts.length === 0) return null
    return [...attempts].sort((a, b) => (b.score || 0) - (a.score || 0))[0]
  }, [attempts])

  const handleStartAttempt = async () => {
    if (!quiz || !canAttempt) return
    setStarting(true)
    try {
      const res = await quizzesApi.startAttempt(lessonId)
      setCurrentAttempt(res.data)
      const draft = readQuizDraft(lessonId, quiz.id)
      const validQuestionIds = new Set((quiz.questions || []).map((q) => q.id))
      const restored: QuizDraftAnswers = {}
      if (draft) {
        for (const [questionId, answers] of Object.entries(draft)) {
          if (validQuestionIds.has(questionId)) restored[questionId] = answers
        }
      }
      const hasRestored = Object.keys(restored).length > 0
      setSelectedAnswers(restored)
      setDraftRestored(hasRestored)
      setFlaggedQuestionIds([])
      setQuestionFilter('all')
      setActiveQuestionIndex(0)
      if (quiz.duration_mins && quiz.duration_mins > 0) {
        setTimeLeftSeconds(quiz.duration_mins * 60)
      } else {
        setTimeLeftSeconds(null)
      }
      setView('taking')
    } catch (err: unknown) {
      const errMsg =
        typeof err === 'object' && err !== null && 'response' in err
          ? (err as { response?: { data?: { detail?: string } } }).response?.data?.detail
          : null
      toast({ type: 'error', title: errMsg || 'Không thể bắt đầu lượt làm bài' })
    } finally {
      setStarting(false)
    }
  }

  const handleSelectOption = (questionId: string, answerId: string, isMultiple: boolean) => {
    setSelectedAnswers((prev) => {
      const current = prev[questionId] || []
      if (isMultiple) {
        if (current.includes(answerId)) {
          return { ...prev, [questionId]: current.filter((id) => id !== answerId) }
        } else {
          return { ...prev, [questionId]: [...current, answerId] }
        }
      } else {
        return { ...prev, [questionId]: [answerId] }
      }
    })
  }

  const formatTimer = (seconds: number) => {
    const mins = Math.floor(seconds / 60)
    const secs = seconds % 60
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
  }

  const answeredCount = questions.filter((q) => (selectedAnswers[q.id] || []).length > 0).length
  const unansweredCount = Math.max(0, questions.length - answeredCount)
  const flaggedCount = questions.filter((q) => flaggedQuestionIds.includes(q.id)).length

  const filteredQuestionEntries = useMemo(() => {
    return questions
      .map((question, index) => ({ question, index }))
      .filter(({ question }) => {
        if (questionFilter === 'unanswered') {
          return (selectedAnswers[question.id] || []).length === 0
        }
        if (questionFilter === 'flagged') {
          return flaggedQuestionIds.includes(question.id)
        }
        return true
      })
  }, [questions, questionFilter, selectedAnswers, flaggedQuestionIds])

  const resultSummary = useMemo(
    () =>
      summarizeQuizResult({
        totalQuestions: questions.length,
        answersDetail: lastResult?.answers_detail,
        score: lastResult?.score,
        passingScore,
        passed: lastResult?.passed,
      }),
    [lastResult, questions, passingScore]
  )

  const toggleFlagQuestion = (questionId: string) => {
    setFlaggedQuestionIds((prev) =>
      prev.includes(questionId) ? prev.filter((id) => id !== questionId) : [...prev, questionId]
    )
  }

  const hasSavedDraft = useMemo(
    () => (view === 'overview' && quiz ? Boolean(readQuizDraft(lessonId, quiz.id)) : false),
    [view, quiz, lessonId]
  )

  const handleResetDraft = () => {
    clearQuizDraft(lessonId, quiz?.id)
    setSelectedAnswers({})
    setDraftRestored(false)
    setFlaggedQuestionIds([])
    setQuestionFilter('all')
    setActiveQuestionIndex(0)
  }

  return (
    <Modal
      open={open}
      onClose={() => {
        if (view === 'taking') {
          if (window.confirm('Bạn đang trong quá trình làm bài. Bạn có chắc chắn muốn thoát không?')) {
            onClose()
          }
        } else {
          onClose()
        }
      }}
      size="3xl"
      title={view === 'taking' ? quiz?.title || 'Bài kiểm tra trắc nghiệm' : undefined}
      hideClose={view === 'taking'}
    >
      <div className="p-4 sm:p-6">
        {loading ? (
          <div className="space-y-4 py-6">
            <Skeleton className="h-8 w-2/3" />
            <Skeleton className="h-4 w-1/2" />
            <Skeleton className="h-36 w-full rounded-xl" />
          </div>
        ) : !quiz ? (
          <div className="py-12 text-center">
            <HelpCircle className="mx-auto h-12 w-12 text-muted-foreground/50" />
            <h3 className="mt-3 text-base font-semibold text-foreground">Chưa có bài trắc nghiệm</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Bài học này chưa được thiết lập bài trắc nghiệm hoặc đang được cập nhật.
            </p>
            <Button variant="outline" className="mt-5" onClick={onClose}>
              Đóng
            </Button>
          </div>
        ) : view === 'overview' ? (
          // ================= VIEW: OVERVIEW =================
          <div className="space-y-6">
            <div className="flex flex-col gap-2 border-b border-border pb-5 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <Badge variant="primary" label="Trắc nghiệm ôn tập" />
                  <span className="text-xs text-muted-foreground">{lessonTitle}</span>
                </div>
                <h2 className="mt-2 text-xl font-bold tracking-tight text-foreground sm:text-2xl">
                  {quiz.title}
                </h2>
                {quiz.description && (
                  <p className="mt-1 text-sm text-muted-foreground">{quiz.description}</p>
                )}
              </div>

              {bestAttempt && (
                <div className="flex shrink-0 items-center gap-2 rounded-xl border border-border bg-card p-3 shadow-xs">
                  <div
                    className={cn(
                      'flex h-10 w-10 items-center justify-center rounded-lg',
                      bestAttempt.passed ? 'bg-success/15 text-success' : 'bg-warning/15 text-warning'
                    )}
                  >
                    <Trophy className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="text-[11px] font-medium text-muted-foreground">Điểm cao nhất</div>
                    <div className="text-base font-bold text-foreground">
                      {Math.round(bestAttempt.score || 0)}/100
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Quick Metrics Grid */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-border/80 bg-muted/20 p-3.5 text-center">
                <div className="text-xs text-muted-foreground">Số câu hỏi</div>
                <div className="mt-1 text-lg font-bold text-foreground">{questions.length}</div>
              </div>

              <div className="rounded-xl border border-border/80 bg-muted/20 p-3.5 text-center">
                <div className="text-xs text-muted-foreground">Điểm cần đạt</div>
                <div className="mt-1 text-lg font-bold text-primary">{passingScore}/100</div>
              </div>

              <div className="rounded-xl border border-border/80 bg-muted/20 p-3.5 text-center">
                <div className="text-xs text-muted-foreground">Thời gian</div>
                <div className="mt-1 text-lg font-bold text-foreground">
                  {quiz.duration_mins && quiz.duration_mins > 0 ? `${quiz.duration_mins} phút` : 'Tự do'}
                </div>
              </div>

              <div className="rounded-xl border border-border/80 bg-muted/20 p-3.5 text-center">
                <div className="text-xs text-muted-foreground">Lượt làm bài</div>
                <div className="mt-1 text-lg font-bold text-foreground">
                  {attemptsCount}/{maxAttempts}
                </div>
              </div>
            </div>

            {hasSavedDraft && canAttempt && questions.length > 0 && (
              <div className="flex items-start gap-2 rounded-xl border border-primary/25 bg-primary/5 px-3.5 py-2.5 text-xs text-foreground">
                <Save className="h-4 w-4 shrink-0 text-primary mt-0.5" />
                <span>
                  Bạn có bài làm nháp chưa nộp. Đáp án đã chọn sẽ được tự động khôi phục khi bắt đầu làm bài.
                </span>
              </div>
            )}

            {/* Attempts History */}
            {attempts.length > 0 && (
              <div className="space-y-3">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Lịch sử các lần làm bài
                </h4>
                <div className="space-y-2">
                  {attempts.map((att) => (
                    <div
                      key={att.id}
                      className="flex items-center justify-between rounded-xl border border-border bg-card/60 px-4 py-3 text-sm transition hover:bg-muted/40"
                    >
                      <div className="flex items-center gap-3">
                        <div
                          className={cn(
                            'flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold',
                            att.passed ? 'bg-success/15 text-success' : 'bg-destructive/15 text-destructive'
                          )}
                        >
                          {att.passed ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
                        </div>
                        <div>
                          <div className="font-medium text-foreground">Lần {att.attempt_number}</div>
                          <div className="text-xs text-muted-foreground">
                            {new Date(att.started_at).toLocaleString('vi-VN')}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-3">
                        <span
                          className={cn(
                            'font-bold tabular-nums',
                            att.passed ? 'text-success' : 'text-destructive'
                          )}
                        >
                          {Math.round(att.score || 0)}/100
                        </span>
                        <Badge
                          variant={att.passed ? 'success' : 'error'}
                          label={att.passed ? 'Đạt' : 'Chưa đạt'}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Action Buttons */}
            <div className="flex flex-col gap-2.5 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-end">
              <Button variant="outline" onClick={onClose}>
                Đóng
              </Button>
              {questions.length === 0 ? (
                <Button disabled>Chưa có câu hỏi nào</Button>
              ) : canAttempt ? (
                <Button
                  onClick={handleStartAttempt}
                  loading={starting}
                  icon={<Play className="h-4 w-4" />}
                  className="shadow-sm"
                >
                  {attemptsCount === 0 ? 'Bắt đầu làm bài' : 'Làm lại bài kiểm tra'}
                </Button>
              ) : (
                <Button disabled variant="outline">
                  Đã hết lượt làm bài ({maxAttempts}/{maxAttempts})
                </Button>
              )}
            </div>
          </div>
        ) : view === 'taking' ? (
          // ================= VIEW: TAKING =================
          <div className="space-y-5">
            {/* Taking Header Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
              <div className="flex items-center gap-3">
                <span className="text-sm font-semibold text-foreground">
                  Câu {activeQuestionIndex + 1} / {questions.length}
                </span>
                <span className="text-xs text-muted-foreground">
                  (Đã trả lời {answeredCount}/{questions.length})
                </span>
              </div>

              <div className="flex items-center gap-3">
                {timeLeftSeconds !== null && (
                  <div
                    className={cn(
                      'flex items-center gap-1.5 rounded-lg px-3 py-1 font-mono text-sm font-semibold transition-colors',
                      timeLeftSeconds < 120
                        ? 'bg-destructive/15 text-destructive animate-pulse'
                        : 'bg-muted text-foreground'
                    )}
                  >
                    <Clock className="h-4 w-4" />
                    <span>{formatTimer(timeLeftSeconds)}</span>
                  </div>
                )}

                <Button
                  size="sm"
                  variant="primary"
                  onClick={handleSubmitAttempt}
                  loading={submitting}
                  icon={<CheckCircle2 className="h-4 w-4" />}
                >
                  Nộp bài
                </Button>
              </div>
            </div>

            {(draftRestored || answeredCount > 0) && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-primary/25 bg-primary/5 px-3.5 py-2">
                <div className="flex flex-wrap items-center gap-2">
                  {draftRestored ? (
                    <Badge variant="info" label="Đã khôi phục bài làm nháp" />
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                      <Save className="h-3.5 w-3.5 text-primary" />
                      Đáp án đang được tự động lưu nháp
                    </span>
                  )}
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  icon={<RotateCcw className="h-3.5 w-3.5" />}
                  onClick={handleResetDraft}
                >
                  Làm lại từ đầu
                </Button>
              </div>
            )}

            {/* Progress bar */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-muted-foreground">Tiến độ trả lời</span>
                <span className="font-semibold tabular-nums text-foreground">
                  {answeredCount} / {questions.length} câu đã chọn
                </span>
              </div>
              <Progress value={Math.round((answeredCount / Math.max(1, questions.length)) * 100)} />
            </div>

            {/* Question Filter & Legend */}
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    variant={questionFilter === 'all' ? 'primary' : 'outline'}
                    onClick={() => setQuestionFilter('all')}
                  >
                    Tất cả ({questions.length})
                  </Button>
                  <Button
                    size="sm"
                    variant={questionFilter === 'unanswered' ? 'primary' : 'outline'}
                    onClick={() => setQuestionFilter('unanswered')}
                  >
                    Chưa làm ({unansweredCount})
                  </Button>
                  <Button
                    size="sm"
                    variant={questionFilter === 'flagged' ? 'primary' : 'outline'}
                    icon={<Flag className="h-3.5 w-3.5" />}
                    onClick={() => setQuestionFilter('flagged')}
                  >
                    Đang gắn cờ ({flaggedCount})
                  </Button>
                </div>

                <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
                  <span className="inline-flex items-center gap-1">
                    <span className="h-2.5 w-2.5 rounded-sm bg-primary/20 border border-primary/40" />
                    Đã làm
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-2.5 w-2.5 rounded-sm bg-muted border border-border" />
                    Chưa làm
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="h-2.5 w-2.5 rounded-sm bg-amber-500/25 border border-amber-500/60" />
                    Đang gắn cờ
                  </span>
                </div>
              </div>

              {/* Question Quick Jump Pills */}
              <div className="flex flex-wrap gap-1.5 py-1">
                {filteredQuestionEntries.length === 0 ? (
                  <span className="text-xs italic text-muted-foreground">
                    Không có câu hỏi nào khớp bộ lọc hiện tại.
                  </span>
                ) : (
                  filteredQuestionEntries.map(({ question: q, index: idx }) => {
                    const isAnswered = (selectedAnswers[q.id] || []).length > 0
                    const isFlagged = flaggedQuestionIds.includes(q.id)
                    const isActive = idx === activeQuestionIndex
                    return (
                      <button
                        key={q.id}
                        type="button"
                        onClick={() => setActiveQuestionIndex(idx)}
                        aria-label={`Câu ${idx + 1}${isFlagged ? ' (đang gắn cờ)' : ''}${isAnswered ? ' (đã làm)' : ' (chưa làm)'}`}
                        className={cn(
                          'relative flex h-7 w-7 items-center justify-center rounded-lg text-xs font-semibold transition-all',
                          isActive
                            ? 'bg-primary text-primary-foreground ring-2 ring-primary/30 ring-offset-1'
                            : isFlagged
                              ? 'bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/50'
                              : isAnswered
                                ? 'bg-primary/15 text-primary border border-primary/30'
                                : 'bg-muted text-muted-foreground hover:bg-muted/80'
                        )}
                      >
                        {idx + 1}
                        {isFlagged && isActive && (
                          <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-amber-400 ring-1 ring-background" />
                        )}
                      </button>
                    )
                  })
                )}
              </div>
            </div>

            {/* Current Question Body */}
            {questions[activeQuestionIndex] && (
              <div className="rounded-2xl border border-border bg-card p-4 sm:p-6 shadow-xs">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span className="flex h-6 items-center rounded-md bg-primary/10 px-2 text-[11px] font-bold text-primary">
                      Câu {activeQuestionIndex + 1}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {questions[activeQuestionIndex].points} điểm
                    </span>
                    {questions[activeQuestionIndex].type === 'MULTIPLE_CHOICE' && (
                      <Badge variant="info" label="Chọn nhiều đáp án" />
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant={
                      flaggedQuestionIds.includes(questions[activeQuestionIndex].id)
                        ? 'secondary'
                        : 'outline'
                    }
                    icon={
                      <Flag
                        className={cn(
                          'h-3.5 w-3.5',
                          flaggedQuestionIds.includes(questions[activeQuestionIndex].id) &&
                            'fill-amber-500 text-amber-600'
                        )}
                      />
                    }
                    onClick={() => toggleFlagQuestion(questions[activeQuestionIndex].id)}
                  >
                    {flaggedQuestionIds.includes(questions[activeQuestionIndex].id)
                      ? 'Đã gắn cờ'
                      : 'Gắn cờ xem lại'}
                  </Button>
                </div>

                <h3 className="mt-3 text-base font-semibold leading-relaxed text-foreground sm:text-lg">
                  {questions[activeQuestionIndex].question_text}
                </h3>

                {/* Answers list */}
                <div className="mt-5 space-y-2.5">
                  {(questions[activeQuestionIndex].answers || []).map((answer, ansIdx) => {
                    const isSelected = (
                      selectedAnswers[questions[activeQuestionIndex].id] || []
                    ).includes(answer.id)
                    const isMultiple = questions[activeQuestionIndex].type === 'MULTIPLE_CHOICE'
                    const letter = String.fromCharCode(65 + ansIdx)

                    return (
                      <button
                        key={answer.id}
                        onClick={() =>
                          handleSelectOption(questions[activeQuestionIndex].id, answer.id, isMultiple)
                        }
                        className={cn(
                          'flex w-full items-center gap-3.5 rounded-xl border p-3.5 text-left text-sm transition-all',
                          isSelected
                            ? 'border-primary bg-primary/10 text-foreground font-medium shadow-xs ring-1 ring-primary'
                            : 'border-border bg-card hover:border-border/80 hover:bg-muted/40 text-foreground/90'
                        )}
                      >
                        <div
                          className={cn(
                            'flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-bold transition-colors',
                            isSelected
                              ? 'bg-primary text-primary-foreground'
                              : 'bg-muted text-muted-foreground'
                          )}
                        >
                          {letter}
                        </div>
                        <span className="flex-1 text-sm leading-snug">{answer.answer_text}</span>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            {/* Navigation buttons */}
            <div className="flex items-center justify-between pt-2">
              <Button
                variant="outline"
                size="sm"
                disabled={activeQuestionIndex === 0}
                onClick={() => setActiveQuestionIndex((prev) => Math.max(0, prev - 1))}
              >
                Câu trước
              </Button>

              <div className="flex gap-2">
                {activeQuestionIndex < questions.length - 1 ? (
                  <Button
                    size="sm"
                    onClick={() =>
                      setActiveQuestionIndex((prev) => Math.min(questions.length - 1, prev + 1))
                    }
                  >
                    Câu tiếp theo
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    variant="primary"
                    onClick={handleSubmitAttempt}
                    loading={submitting}
                  >
                    Hoàn thành & Nộp bài
                  </Button>
                )}
              </div>
            </div>
          </div>
        ) : (
          // ================= VIEW: RESULT =================
          <div className="py-6 text-center space-y-6">
            {/* Result Summary Card */}
            <div className="mx-auto max-w-xl rounded-2xl border border-border bg-muted/20 p-4 text-left space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                    Tổng kết kết quả
                  </span>
                  <Badge
                    variant={resultSummary.passed ? 'success' : 'warning'}
                    label={resultSummary.statusLabel}
                  />
                </div>
                <span className="text-xs font-semibold text-foreground tabular-nums">
                  Tỷ lệ đúng: {resultSummary.accuracyPercent}%
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="rounded-xl border border-border bg-card p-2.5 text-center">
                  <div className="text-[11px] text-muted-foreground">Tỷ lệ đúng</div>
                  <div className="mt-0.5 text-base font-bold text-primary tabular-nums">
                    {resultSummary.accuracyPercent}%
                  </div>
                </div>
                <div className="rounded-xl border border-border bg-card p-2.5 text-center">
                  <div className="text-[11px] text-muted-foreground">Đúng</div>
                  <div className="mt-0.5 text-base font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                    {resultSummary.correctCount}
                  </div>
                </div>
                <div className="rounded-xl border border-border bg-card p-2.5 text-center">
                  <div className="text-[11px] text-muted-foreground">Sai</div>
                  <div className="mt-0.5 text-base font-bold text-destructive tabular-nums">
                    {resultSummary.wrongCount}
                  </div>
                </div>
                <div className="rounded-xl border border-border bg-card p-2.5 text-center">
                  <div className="text-[11px] text-muted-foreground">Bỏ trống</div>
                  <div className="mt-0.5 text-base font-bold text-muted-foreground tabular-nums">
                    {resultSummary.unansweredCount}
                  </div>
                </div>
              </div>
            </div>

            <div
              className={cn(
                'mx-auto flex h-20 w-20 items-center justify-center rounded-full',
                lastResult?.passed
                  ? 'bg-success/15 text-success ring-8 ring-success/10'
                  : 'bg-destructive/15 text-destructive ring-8 ring-destructive/10'
              )}
            >
              {lastResult?.passed ? (
                <Award className="h-10 w-10 animate-bounce" />
              ) : (
                <AlertCircle className="h-10 w-10" />
              )}
            </div>

            <div>
              <h3 className="text-2xl font-bold tracking-tight text-foreground">
                {lastResult?.passed ? 'Xuất sắc! Bạn đã vượt qua' : 'Chưa đạt điểm yêu cầu'}
              </h3>
              <p className="mt-1 text-sm text-muted-foreground">
                {lastResult?.passed
                  ? 'Bạn đã hoàn thành bài kiểm tra và đạt chuẩn kiến thức của bài học này.'
                  : `Bạn cần đạt tối thiểu ${passingScore}/100 để hoàn thành bài trắc nghiệm này.`}
              </p>
            </div>

            <div className="mx-auto max-w-xs rounded-2xl border border-border bg-card p-5 shadow-xs">
              <div className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Điểm số đạt được
              </div>
              <div
                className={cn(
                  'mt-2 text-4xl font-extrabold tracking-tight',
                  lastResult?.passed ? 'text-success' : 'text-destructive'
                )}
              >
                {Math.round(lastResult?.score || 0)}/100
              </div>
              <div className="mt-2 text-xs text-muted-foreground">
                Lần làm bài thứ {lastResult?.attempt_number} · Điểm đạt: {passingScore}/100
              </div>
            </div>

            {/* Weak-point remediation highlight block */}
            {lastResult?.answers_detail && lastResult.answers_detail.filter((d) => !d.is_correct).length > 0 && (
              <div className="mx-auto max-w-xl rounded-2xl border border-amber-500/30 bg-amber-500/5 p-4 text-left space-y-3">
                <h4 className="text-sm font-bold text-amber-700 dark:text-amber-300 flex items-center gap-1.5">
                  ⚠️ Các khái niệm bạn cần củng cố lại:
                </h4>
                <div className="space-y-2">
                  {lastResult.answers_detail
                    .filter((d) => !d.is_correct)
                    .map((d) => (
                      <div
                        key={d.question_id}
                        className="rounded-xl border border-destructive/20 bg-card/80 p-3 text-xs"
                      >
                        <p className="font-semibold text-foreground line-clamp-2">
                          {d.question_text || 'Câu hỏi'}
                        </p>
                        {d.explanation && (
                          <p className="mt-1 text-muted-foreground line-clamp-3">
                            💡 {d.explanation}
                          </p>
                        )}
                      </div>
                    ))}
                </div>
                <Button
                  size="sm"
                  variant="primary"
                  onClick={() => {
                    onClose()
                  }}
                  className="mt-1 bg-gradient-to-r from-amber-500 to-primary text-white hover:brightness-110 shadow-sm"
                >
                  🚀 Luyện tập củng cố ngay (trên Dashboard)
                </Button>
              </div>
            )}

            <div className="flex flex-col gap-2.5 sm:flex-row sm:justify-center">
              <Button variant="outline" onClick={onClose}>
                Quay lại bài học
              </Button>
              {canAttempt && (
                <Button
                  onClick={handleStartAttempt}
                  loading={starting}
                  icon={<RotateCcw className="h-4 w-4" />}
                >
                  Làm lại bài kiểm tra
                </Button>
              )}
            </div>
          </div>
        )}
      </div>
    </Modal>
  )
}