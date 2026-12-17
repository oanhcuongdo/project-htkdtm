import { useState, useEffect, useMemo, useRef } from 'react'
import {
  AlertTriangle,
  Check,
  Copy,
  GripVertical,
  HelpCircle,
  Plus,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Textarea } from '../../components/ui/Textarea'
import { Select } from '../../components/ui/Select'
import { Badge } from '../../components/ui/Badge'
import { Modal } from '../../components/ui/Modal'
import { Card } from '../../components/ui/Card'
import { useQuiz } from '../../hooks/useQuiz'

interface QuizBuilderProps {
  lessonId: string
  isOpen: boolean
  onClose: () => void
}

export type QuizQuestionType =
  | 'SINGLE_CHOICE'
  | 'MULTIPLE_CHOICE'
  | 'TRUE_FALSE'
  | 'FILL_BLANK'

export interface QuizAnswerLike {
  id?: string
  answer_text: string
  is_correct: boolean
}

export interface QuizQuestionLike {
  id?: string
  question_text: string
  type: QuizQuestionType
  points?: number
  explanation?: string | null
  answers?: QuizAnswerLike[]
}

export interface QuizSummaryStats {
  totalQuestions: number
  totalPoints: number
  validCount: number
  incompleteCount: number
}

export interface QuizValidationResult {
  isValid: boolean
  errors: string[]
}

export function validateSingleQuestion(
  question: QuizQuestionLike,
  indexLabel?: number
): string[] {
  const errors: string[] = []
  const prefix = indexLabel !== undefined ? `Câu ${indexLabel}: ` : ''

  if (!question?.question_text?.trim()) {
    errors.push(`${prefix}Nội dung câu hỏi không được để trống.`)
  }

  if (
    typeof question?.points === 'number' &&
    (!Number.isFinite(question.points) || question.points <= 0)
  ) {
    errors.push(`${prefix}Điểm số câu hỏi phải lớn hơn 0.`)
  }

  const answers = Array.isArray(question?.answers) ? question.answers : []
  const minAnswers = question?.type === 'FILL_BLANK' ? 1 : 2

  if (answers.length < minAnswers) {
    errors.push(`${prefix}Cần có ít nhất ${minAnswers} đáp án.`)
  } else {
    if (answers.some((a) => !a?.answer_text?.trim())) {
      errors.push(`${prefix}Có đáp án đang để trống nội dung.`)
    }
    if (!answers.some((a) => Boolean(a?.is_correct))) {
      errors.push(`${prefix}Chưa chọn đáp án đúng.`)
    }
  }

  return errors
}

export function summarizeQuizQuestions(questions: QuizQuestionLike[]): QuizSummaryStats {
  if (!Array.isArray(questions) || questions.length === 0) {
    return {
      totalQuestions: 0,
      totalPoints: 0,
      validCount: 0,
      incompleteCount: 0,
    }
  }

  let totalPoints = 0
  let validCount = 0

  for (const question of questions) {
    const pts =
      typeof question?.points === 'number' &&
      Number.isFinite(question.points) &&
      question.points > 0
        ? question.points
        : 0
    totalPoints += pts

    if (validateSingleQuestion(question).length === 0) {
      validCount += 1
    }
  }

  return {
    totalQuestions: questions.length,
    totalPoints,
    validCount,
    incompleteCount: questions.length - validCount,
  }
}

export function validateQuizBeforeSave(
  quizTitle: string,
  questions: QuizQuestionLike[]
): QuizValidationResult {
  const errors: string[] = []

  if (!quizTitle?.trim()) {
    errors.push('Tiêu đề bài trắc nghiệm không được để trống.')
  }

  if (!Array.isArray(questions) || questions.length === 0) {
    errors.push('Đề thi cần có ít nhất 1 câu hỏi.')
  } else {
    questions.forEach((question, index) => {
      errors.push(...validateSingleQuestion(question, index + 1))
    })
  }

  return {
    isValid: errors.length === 0,
    errors,
  }
}

export function duplicateQuizQuestion<T extends QuizQuestionLike>(
  question: T,
  idPrefix = 'q-copy'
): Omit<T, 'id' | 'answers'> & { id: string; answers: QuizAnswerLike[] } {
  const answers = Array.isArray(question.answers)
    ? question.answers.map((ans) => ({
        answer_text: ans.answer_text,
        is_correct: Boolean(ans.is_correct),
      }))
    : []

  const uniqueId = `${idPrefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
  const baseText = (question.question_text ?? '').trim()

  return {
    ...question,
    id: uniqueId,
    question_text: baseText ? `${baseText} (Bản sao)` : 'Câu hỏi (Bản sao)',
    answers,
  }
}

export function formatQuizStructureSummary(
  quizTitle: string,
  questions: QuizQuestionLike[],
  format: 'text' | 'json' = 'text'
): string {
  const safeTitle = quizTitle?.trim() || 'Bài trắc nghiệm SmartEdu'
  const list = Array.isArray(questions) ? questions : []
  const summary = summarizeQuizQuestions(list)

  if (format === 'json') {
    return JSON.stringify(
      {
        title: safeTitle,
        summary,
        questions: list.map((q, index) => ({
          order: index + 1,
          type: q.type,
          points: q.points ?? 1,
          question_text: q.question_text,
          answers: (q.answers ?? []).map((a) => ({
            answer_text: a.answer_text,
            is_correct: Boolean(a.is_correct),
          })),
        })),
      },
      null,
      2
    )
  }

  const lines: string[] = [
    `Đề trắc nghiệm: ${safeTitle}`,
    `Tổng số câu: ${summary.totalQuestions} | Tổng điểm: ${summary.totalPoints}`,
    '',
  ]

  if (list.length === 0) {
    lines.push('Chưa có câu hỏi nào.')
    return lines.join('\n')
  }

  list.forEach((q, idx) => {
    lines.push(`${idx + 1}. [${q.type} · ${q.points ?? 1} điểm] ${q.question_text}`)
    const ansList = Array.isArray(q.answers) ? q.answers : []
    ansList.forEach((a) => {
      lines.push(`   ${a.is_correct ? '[x]' : '[ ]'} ${a.answer_text}`)
    })
  })

  return lines.join('\n')
}

const QUESTION_TYPES = [
  { value: 'SINGLE_CHOICE', label: 'Một đáp án đúng (Single Choice)' },
  { value: 'MULTIPLE_CHOICE', label: 'Nhiều đáp án đúng (Multiple Choice)' },
  { value: 'TRUE_FALSE', label: 'Đúng / Sai (True/False)' },
  { value: 'FILL_BLANK', label: 'Điền vào chỗ trống' },
]

export function QuizBuilder({ lessonId, isOpen, onClose }: QuizBuilderProps) {
  const {
    quiz,
    questions,
    loading,
    fetchQuiz,
    createQuiz,
    updateQuiz,
    deleteQuiz,
    addQuestion,
    deleteQuestion,
    generateQuizAI,
  } = useQuiz(lessonId)

  const [showAiModal, setShowAiModal] = useState(false)
  const [aiQuestionCount, setAiQuestionCount] = useState(5)

  const [showQuizForm, setShowQuizForm] = useState(false)
  const [showQuestionForm, setShowQuestionForm] = useState(false)
  const [quizTitle, setQuizTitle] = useState('')
  const [quizDescription, setQuizDescription] = useState('')
  const [passingScore, setPassingScore] = useState(70)
  const [durationMins, setDurationMins] = useState<number | undefined>()
  const [maxAttempts, setMaxAttempts] = useState(3)
  const [isActive, setIsActive] = useState(true)
  const [quizFormErrors, setQuizFormErrors] = useState<string[]>([])
  const [questionFormErrors, setQuestionFormErrors] = useState<string[]>([])
  const [copiedSummary, setCopiedSummary] = useState(false)
  const [duplicatingId, setDuplicatingId] = useState<string | null>(null)

  const [newQuestionText, setNewQuestionText] = useState('')
  const [newQuestionType, setNewQuestionType] = useState<'SINGLE_CHOICE' | 'MULTIPLE_CHOICE' | 'TRUE_FALSE' | 'FILL_BLANK'>('SINGLE_CHOICE')
  const [newQuestionPoints, setNewQuestionPoints] = useState(1)
  const [newQuestionExplanation, setNewQuestionExplanation] = useState('')
  const [newAnswers, setNewAnswers] = useState<{ answer_text: string; is_correct: boolean }[]>([
    { answer_text: '', is_correct: true },
    { answer_text: '', is_correct: false },
  ])

  const initializedRef = useRef(false)

  useEffect(() => {
    if (isOpen) {
      fetchQuiz()
      initializedRef.current = false
    }
  }, [isOpen, fetchQuiz])

  useEffect(() => {
    if (quiz && !initializedRef.current) {
      setQuizTitle(quiz.title)
      setQuizDescription(quiz.description || '')
      setPassingScore(quiz.passing_score)
      setDurationMins(quiz.duration_mins || undefined)
      setMaxAttempts(quiz.max_attempts)
      setIsActive(quiz.is_active)
      initializedRef.current = true
    }
  }, [quiz])

  const handleCreateQuiz = async () => {
    const errors: string[] = []
    if (!quizTitle.trim()) {
      errors.push('Tiêu đề bài trắc nghiệm không được để trống.')
    }
    if (!Number.isFinite(passingScore) || passingScore < 0 || passingScore > 100) {
      errors.push('Điểm đạt phải nằm trong khoảng 0 đến 100%.')
    }
    if (errors.length > 0) {
      setQuizFormErrors(errors)
      return
    }
    setQuizFormErrors([])
    await createQuiz({
      title: quizTitle.trim(),
      description: quizDescription || undefined,
      passing_score: passingScore,
      duration_mins: durationMins,
      max_attempts: maxAttempts,
    })
    setShowQuizForm(false)
  }

  const handleUpdateQuiz = async () => {
    if (!quizTitle.trim()) {
      setQuizFormErrors(['Tiêu đề bài trắc nghiệm không được để trống.'])
      return
    }
    setQuizFormErrors([])
    await updateQuiz({
      title: quizTitle.trim(),
      description: quizDescription || undefined,
      passing_score: passingScore,
      duration_mins: durationMins,
      max_attempts: maxAttempts,
      is_active: isActive,
    })
  }

  const handleAddQuestion = async () => {
    const errors = validateSingleQuestion({
      question_text: newQuestionText,
      type: newQuestionType,
      points: newQuestionPoints,
      answers: newAnswers,
    })
    if (errors.length > 0) {
      setQuestionFormErrors(errors)
      return
    }
    setQuestionFormErrors([])
    await addQuestion({
      question_text: newQuestionText.trim(),
      type: newQuestionType,
      points: newQuestionPoints,
      explanation: newQuestionExplanation || undefined,
      answers: newAnswers.map((a) => ({
        answer_text: a.answer_text.trim(),
        is_correct: a.is_correct,
      })),
    })
    setNewQuestionText('')
    setNewQuestionType('SINGLE_CHOICE')
    setNewQuestionPoints(1)
    setNewQuestionExplanation('')
    setNewAnswers([
      { answer_text: '', is_correct: true },
      { answer_text: '', is_correct: false },
    ])
    setShowQuestionForm(false)
  }

  const summary = useMemo(() => summarizeQuizQuestions(questions), [questions])
  const quizValidation = useMemo(
    () => validateQuizBeforeSave(quizTitle, questions),
    [quizTitle, questions]
  )

  const handleDeleteQuiz = async () => {
    if (confirm('Bạn có chắc chắn muốn xóa bài trắc nghiệm này? Toàn bộ câu hỏi cũng sẽ bị xóa.')) {
      await deleteQuiz()
      onClose()
    }
  }

  const addAnswerOption = () => {
    setNewAnswers([...newAnswers, { answer_text: '', is_correct: false }])
  }

  const removeAnswerOption = (index: number) => {
    setNewAnswers(newAnswers.filter((_, i) => i !== index))
  }

  const toggleCorrect = (index: number) => {
    setNewAnswers(newAnswers.map((a, i) => ({
      ...a,
      is_correct: newQuestionType === 'MULTIPLE_CHOICE' ? a.is_correct : i === index,
    })))
  }

  const handleDuplicateQuestion = async (question: QuizQuestionLike) => {
    const cloned = duplicateQuizQuestion(question)
    setDuplicatingId(question.id ?? null)
    try {
      await addQuestion({
        question_text: cloned.question_text,
        type: cloned.type,
        points: cloned.points ?? 1,
        explanation: cloned.explanation || undefined,
        answers: cloned.answers.map((a) => ({
          answer_text: a.answer_text,
          is_correct: a.is_correct,
        })),
      })
    } finally {
      setDuplicatingId(null)
    }
  }

  const handleCopyStructure = async () => {
    const titleToExport = quizTitle.trim() || quiz?.title || 'Bài trắc nghiệm'
    const text = formatQuizStructureSummary(titleToExport, questions, 'text')
    try {
      if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text)
      }
      setCopiedSummary(true)
      window.setTimeout(() => setCopiedSummary(false), 2000)
    } catch {
      setCopiedSummary(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-foreground/40 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-fade-in">
      <div className="bg-surface-elevated border border-border rounded-2xl shadow-lift w-full max-w-4xl max-h-[90vh] overflow-hidden flex flex-col animate-slide-in-from-bottom">
        <div className="flex items-center justify-between px-4 py-3 sm:p-4 border-b border-border">
          <h2 className="text-lg font-semibold text-foreground">Xây Dựng Bài Trắc Nghiệm (Quiz)</h2>
          <Button variant="ghost" size="icon" onClick={onClose} aria-label="Đóng">
            <X className="h-5 w-5" />
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {!quiz && !showQuizForm && (
            <div className="text-center py-8">
              <HelpCircle className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
              <h3 className="text-lg font-medium mb-2">Chưa có bài trắc nghiệm nào</h3>
              <p className="text-muted-foreground mb-4">Tạo câu hỏi thủ công hoặc dùng AI tự động tạo trắc nghiệm từ tài liệu bài học</p>
              <div className="flex justify-center gap-3">
                <Button onClick={() => setShowQuizForm(true)} icon={<Plus className="h-4 w-4" />}>
                  Tạo bài trắc nghiệm
                </Button>
                <Button onClick={() => setShowAiModal(true)} variant="outline" icon={<Sparkles className="h-4 w-4 text-primary" />}>
                  Tạo tự động bằng AI
                </Button>
              </div>
            </div>
          )}

          {showQuizForm && (
            <Card className="p-4 space-y-4">
              <h3 className="font-medium">Tạo Bài Trắc Nghiệm</h3>
              <div>
                <label className="text-sm font-medium">Tiêu đề bài trắc nghiệm</label>
                <Input value={quizTitle} onChange={setQuizTitle} className="mt-1" placeholder="Nhập tiêu đề trắc nghiệm..." />
              </div>
              <div>
                <label className="text-sm font-medium">Mô tả ngắn</label>
                <Textarea value={quizDescription} onChange={(e) => setQuizDescription(e.target.value)} className="mt-1" rows={2} />
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                <div>
                  <label className="text-sm font-medium">Điểm đạt (%)</label>
                  <Input type="number" value={passingScore} onChange={(v) => setPassingScore(parseInt(v))} className="mt-1" min={0} max={100} />
                </div>
                <div>
                  <label className="text-sm font-medium">Thời gian (phút)</label>
                  <Input type="number" value={durationMins || ''} onChange={(v) => setDurationMins(parseInt(v) || undefined)} className="mt-1" />
                </div>
                <div>
                  <label className="text-sm font-medium">Số lần thử tối đa</label>
                  <Input type="number" value={maxAttempts} onChange={(v) => setMaxAttempts(parseInt(v))} className="mt-1" min={1} />
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="ghost" onClick={() => { setShowQuizForm(false); setQuizFormErrors([]) }}>Hủy</Button>
                <Button onClick={handleCreateQuiz}>Tạo bài trắc nghiệm</Button>
              </div>
              {quizFormErrors.length > 0 && (
                <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive space-y-1">
                  {quizFormErrors.map((err, idx) => (
                    <div key={idx} className="flex items-start gap-1.5">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                      <span>{err}</span>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          {quiz && (
            <>
              {/* Quiz Summary Bar */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <Card className="p-3 space-y-0.5">
                  <p className="text-xs text-muted-foreground">Tổng số câu hỏi</p>
                  <p className="text-lg font-bold text-foreground tabular-nums">{summary.totalQuestions}</p>
                </Card>
                <Card className="p-3 space-y-0.5">
                  <p className="text-xs text-muted-foreground">Tổng điểm đề</p>
                  <p className="text-lg font-bold text-primary tabular-nums">{summary.totalPoints}</p>
                </Card>
                <Card className="p-3 space-y-0.5">
                  <p className="text-xs text-muted-foreground">Câu hợp lệ</p>
                  <p className="text-lg font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">{summary.validCount}</p>
                </Card>
                <Card className="p-3 space-y-0.5">
                  <p className="text-xs text-muted-foreground">Thiếu thông tin</p>
                  <p className={`text-lg font-bold tabular-nums ${summary.incompleteCount > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-foreground'}`}>
                    {summary.incompleteCount}
                  </p>
                </Card>
              </div>

              {(!quizValidation.isValid || quizFormErrors.length > 0) && (
                <div role="alert" className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-300 space-y-1.5">
                  <div className="font-bold flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>Cảnh báo kiểm tra đề thi</span>
                  </div>
                  <ul className="list-disc pl-5 space-y-0.5">
                    {(quizFormErrors.length > 0 ? quizFormErrors : quizValidation.errors).map((err, idx) => (
                      <li key={idx}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}

              <Card className="p-4 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Input
                      value={quizTitle}
                      onChange={setQuizTitle}
                      className="text-lg font-semibold max-w-md"
                      onBlur={handleUpdateQuiz}
                    />
                    <Badge variant={quiz.is_active ? 'success' : 'default'} label={quiz.is_active ? 'Đang bật' : 'Đã tắt'} />
                  </div>
                  <Button variant="danger" size="sm" onClick={handleDeleteQuiz}>Xóa trắc nghiệm</Button>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
                  <div>
                    <span className="text-muted-foreground">Điểm đạt: </span>
                    <span className="font-medium">{quiz.passing_score}%</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Thời gian: </span>
                    <span className="font-medium">{quiz.duration_mins ? `${quiz.duration_mins} phút` : 'Không giới hạn'}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Số lần thử: </span>
                    <span className="font-medium">{quiz.max_attempts}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Số câu hỏi: </span>
                    <span className="font-medium">{questions.length}</span>
                  </div>
                </div>
              </Card>

              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-medium">Danh sách câu hỏi ({questions.length})</h3>
                <div className="flex flex-wrap gap-2">
                  <Button
                    onClick={() => void handleCopyStructure()}
                    size="sm"
                    variant="outline"
                    icon={copiedSummary ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
                  >
                    {copiedSummary ? 'Đã sao chép' : 'Sao chép cấu trúc đề'}
                  </Button>
                  <Button onClick={() => setShowAiModal(true)} size="sm" variant="outline" icon={<Sparkles className="h-4 w-4 text-primary" />}>
                    Tạo tự động bằng AI
                  </Button>
                  <Button onClick={() => setShowQuestionForm(true)} size="sm" icon={<Plus className="h-4 w-4" />}>
                    Thêm câu hỏi
                  </Button>
                </div>
              </div>

              <div className="space-y-3">
                {questions.map((q, idx) => (
                  <Card key={q.id} className="p-4">
                    <div className="flex items-start gap-3">
                      <GripVertical className="h-5 w-5 text-muted-foreground cursor-grab mt-1" />
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <span className="text-sm font-medium">Câu {idx + 1}</span>
                          <Badge variant="outline" label={q.type.replace('_', ' ')} />
                          <span className="text-xs text-muted-foreground">{q.points} điểm</span>
                        </div>
                        <p className="text-foreground">{q.question_text}</p>
                        {q.answers && q.answers.length > 0 && (
                          <div className="mt-2 space-y-1">
                            {q.answers.map((a) => (
                              <div key={a.id} className="flex items-center gap-2 text-sm">
                                <div className={`h-4 w-4 rounded border ${a.is_correct ? 'bg-success border-success' : 'border-border'}`}>
                                  {a.is_correct && <Check className="h-3 w-3 text-white" />}
                                </div>
                                <span>{a.answer_text}</span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        <Button
                          variant="ghost"
                          size="sm"
                          loading={duplicatingId === q.id}
                          icon={<Copy className="h-3.5 w-3.5" />}
                          onClick={() => void handleDuplicateQuestion(q)}
                          title="Nhân bản câu hỏi"
                        >
                          Nhân bản
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          icon={<Trash2 className="h-4 w-4" />}
                          onClick={() => deleteQuestion(q.id)}
                          aria-label="Xóa câu hỏi"
                        />
                      </div>
                    </div>
                  </Card>
                ))}
                {questions.length === 0 && (
                  <div className="text-center py-6 text-muted-foreground">
                    Chưa có câu hỏi nào. Bấm "Thêm câu hỏi" để bắt đầu soạn.
                  </div>
                )}
              </div>
            </>
          )}

          {showQuestionForm && (
            <Modal open={showQuestionForm} onClose={() => setShowQuestionForm(false)} title="Thêm Câu Hỏi Mới">
              {/* Question form content */}
              <div className="space-y-4">
                <div>
                  <label className="text-sm font-medium">Nội dung câu hỏi</label>
                  <Textarea value={newQuestionText} onChange={(e) => setNewQuestionText(e.target.value)} className="mt-1" rows={3} placeholder="Nhập câu hỏi..." />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 sm:gap-4">
                  <div>
                    <label className="text-sm font-medium">Loại câu hỏi</label>
                    <Select
                      value={newQuestionType}
                      onChange={(v) => setNewQuestionType(v as 'SINGLE_CHOICE' | 'MULTIPLE_CHOICE' | 'TRUE_FALSE' | 'FILL_BLANK')}
                      options={QUESTION_TYPES}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <label className="text-sm font-medium">Điểm số</label>
                    <Input type="number" value={newQuestionPoints} onChange={(v) => setNewQuestionPoints(parseInt(v))} className="mt-1" min={1} />
                  </div>
                </div>
                <div>
                  <label className="text-sm font-medium">Giải thích đáp án (không bắt buộc)</label>
                  <Input value={newQuestionExplanation} onChange={setNewQuestionExplanation} className="mt-1" placeholder="Giải thích lý do đáp án đúng..." />
                </div>
                <div>
                  <label className="text-sm font-medium">Các lựa chọn đáp án</label>
                  <div className="space-y-2 mt-1">
                    {newAnswers.map((ans, idx) => (
                      <div key={idx} className="flex items-center gap-2">
                        <button
                          onClick={() => toggleCorrect(idx)}
                          className={`h-5 w-5 rounded border flex items-center justify-center ${ans.is_correct ? 'bg-success border-success' : 'border-border'}`}
                        >
                          {ans.is_correct && <Check className="h-3 w-3 text-white" />}
                        </button>
                        <Input
                          value={ans.answer_text}
                          onChange={(v) => {
                            const updated = [...newAnswers]
                            updated[idx].answer_text = v
                            setNewAnswers(updated)
                          }}
                          placeholder={`Lựa chọn ${idx + 1}`}
                          className="flex-1"
                        />
                        {newAnswers.length > 2 && (
                          <Button variant="ghost" size="sm" icon={<X className="h-4 w-4" />} onClick={() => removeAnswerOption(idx)} />
                        )}
                      </div>
                    ))}
                    {newQuestionType !== 'TRUE_FALSE' && newQuestionType !== 'FILL_BLANK' && (
                      <Button variant="ghost" size="sm" onClick={addAnswerOption} icon={<Plus className="h-4 w-4" />}>
                        Thêm lựa chọn
                      </Button>
                    )}
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">Bấm vào ô vuông để đánh dấu đáp án đúng</p>
                </div>
                {questionFormErrors.length > 0 && (
                  <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive space-y-1">
                    {questionFormErrors.map((err, idx) => (
                      <div key={idx} className="flex items-start gap-1.5">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                        <span>{err}</span>
                      </div>
                    ))}
                  </div>
                )}
                <div className="flex justify-end gap-2 pt-4">
                  <Button variant="ghost" onClick={() => { setShowQuestionForm(false); setQuestionFormErrors([]) }}>Hủy</Button>
                  <Button onClick={handleAddQuestion}>Thêm câu hỏi</Button>
                </div>
              </div>
            </Modal>
          )}

          {showAiModal && (
            <Modal open={showAiModal} onClose={() => setShowAiModal(false)} title="Tạo Bài Trắc Nghiệm Bằng AI">
              <div className="space-y-4">
                <div className="p-4 bg-primary/5 rounded-xl border border-primary/20 flex gap-3 items-start">
                  <Sparkles className="h-5 w-5 text-primary shrink-0 mt-0.5" />
                  <div className="text-sm">
                    <p className="font-semibold text-primary">Trí Tuệ Nhân Tạo AI Soạn Trắc Nghiệm</p>
                    <p className="text-muted-foreground mt-0.5">
                      Hệ thống AI sẽ tự động phân tích nội dung bài học cùng các tài liệu đính kèm (PDF, Word...) để biên soạn bộ câu hỏi trắc nghiệm chất lượng cao.
                    </p>
                  </div>
                </div>

                <div>
                  <label className="text-sm font-medium">Số lượng câu hỏi</label>
                  <Select
                    value={String(aiQuestionCount)}
                    onChange={(val) => setAiQuestionCount(Number(val))}
                    options={[
                      { value: '3', label: '3 Câu hỏi' },
                      { value: '5', label: '5 Câu hỏi' },
                      { value: '10', label: '10 Câu hỏi' },
                      { value: '15', label: '15 Câu hỏi' },
                    ]}
                    className="mt-1"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-4 border-t border-border">
                  <Button variant="ghost" onClick={() => setShowAiModal(false)}>Hủy</Button>
                  <Button
                    onClick={async () => {
                      setShowAiModal(false)
                      await generateQuizAI(aiQuestionCount)
                    }}
                  >
                    Bắt đầu tạo câu hỏi
                  </Button>
                </div>
              </div>
            </Modal>
          )}

          {loading && (
            <div className="absolute inset-0 bg-background/60 backdrop-blur-[2px] flex flex-col items-center justify-center z-50">
              <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-primary mb-4"></div>
              <p className="font-medium text-foreground">AI đang biên soạn câu hỏi trắc nghiệm...</p>
              <p className="text-sm text-muted-foreground mt-1">Đang đọc và phân tích nội dung học liệu của bài giảng</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}