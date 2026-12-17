import { useState, useEffect, useRef } from 'react'
import { AlertTriangle, ClipboardList, FileText, Plus, RotateCcw, X } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Textarea } from '../../components/ui/Textarea'
import { Badge } from '../../components/ui/Badge'
import { Card } from '../../components/ui/Card'
import { Modal } from '../../components/ui/Modal'
import type { AssignmentSubmission } from '../../services/api'
import { useAssignment, useAssignmentSubmissions } from '../../hooks/useAssignment'

interface AssignmentBuilderProps {
  lessonId: string
  isOpen: boolean
  onClose: () => void
}

export interface AssignmentDraftData {
  title: string
  description: string
  instructions: string
  deadline: string
  maxScore: number
  allowResubmit: boolean
  maxResubmits: number
}

export interface AssignmentValidationInput {
  title: string
  description?: string
  instructions?: string
  maxScore?: number
  deadline?: string | null
}

export interface AssignmentValidationResult {
  isValid: boolean
  errors: string[]
}

export function getAssignmentDraftStorageKey(lessonId: string): string {
  return `smartedu_assignment_draft_${lessonId || 'default'}`
}

export function readAssignmentDraft(lessonId: string): AssignmentDraftData | null {
  if (typeof window === 'undefined') return null
  try {
    const raw = window.localStorage.getItem(getAssignmentDraftStorageKey(lessonId))
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return null
    }
    const obj = parsed as Partial<AssignmentDraftData>
    const title = typeof obj.title === 'string' ? obj.title : ''
    const description = typeof obj.description === 'string' ? obj.description : ''
    const instructions = typeof obj.instructions === 'string' ? obj.instructions : ''
    const deadline = typeof obj.deadline === 'string' ? obj.deadline : ''
    const maxScore =
      typeof obj.maxScore === 'number' && Number.isFinite(obj.maxScore) ? obj.maxScore : 100
    const allowResubmit = Boolean(obj.allowResubmit)
    const maxResubmits =
      typeof obj.maxResubmits === 'number' && Number.isFinite(obj.maxResubmits)
        ? obj.maxResubmits
        : 1

    if (!title.trim() && !description.trim() && !instructions.trim() && !deadline.trim()) {
      return null
    }

    return {
      title,
      description,
      instructions,
      deadline,
      maxScore,
      allowResubmit,
      maxResubmits,
    }
  } catch {
    return null
  }
}

export function saveAssignmentDraft(lessonId: string, draft: AssignmentDraftData): void {
  if (typeof window === 'undefined') return
  const key = getAssignmentDraftStorageKey(lessonId)
  try {
    const hasContent =
      draft.title.trim().length > 0 ||
      draft.description.trim().length > 0 ||
      draft.instructions.trim().length > 0 ||
      draft.deadline.trim().length > 0

    if (!hasContent) {
      window.localStorage.removeItem(key)
      return
    }
    window.localStorage.setItem(key, JSON.stringify(draft))
  } catch {
    // ignore storage quota/private mode errors
  }
}

export function clearAssignmentDraft(lessonId: string): void {
  if (typeof window === 'undefined') return
  try {
    window.localStorage.removeItem(getAssignmentDraftStorageKey(lessonId))
  } catch {
    // ignore storage errors
  }
}

export function countAssignmentTextStats(text: string): { words: number; chars: number } {
  const safe = typeof text === 'string' ? text : ''
  const trimmed = safe.trim()
  return {
    words: trimmed ? trimmed.split(/\s+/).length : 0,
    chars: safe.length,
  }
}

export function validateAssignmentData(
  data: AssignmentValidationInput,
  now: Date = new Date()
): AssignmentValidationResult {
  const errors: string[] = []

  if (!data?.title?.trim()) {
    errors.push('Tiêu đề bài tập không được để trống.')
  }

  const detailText = data?.instructions?.trim() || data?.description?.trim() || ''
  if (detailText.length < 10) {
    errors.push('Mô tả hoặc hướng dẫn làm bài cần tối thiểu 10 ký tự.')
  }

  if (
    data?.maxScore !== undefined &&
    (!Number.isFinite(data.maxScore) || data.maxScore <= 0 || data.maxScore > 1000)
  ) {
    errors.push('Thang điểm tối đa phải lớn hơn 0 và không vượt quá 1000.')
  }

  if (data?.deadline && data.deadline.trim().length > 0) {
    const parsed = new Date(data.deadline)
    if (Number.isNaN(parsed.getTime())) {
      errors.push('Hạn nộp bài không đúng định dạng ngày giờ hợp lệ.')
    } else if (parsed.getTime() <= now.getTime()) {
      errors.push('Hạn nộp bài phải nằm ở thời điểm trong tương lai.')
    }
  }

  return {
    isValid: errors.length === 0,
    errors,
  }
}

export function AssignmentBuilder({ lessonId, isOpen, onClose }: AssignmentBuilderProps) {
  const { assignment, fetchAssignment, createAssignment, updateAssignment, deleteAssignment } = useAssignment(lessonId)
  const { submissions, total, fetchSubmissions, gradeSubmission } = useAssignmentSubmissions(assignment ? lessonId : '')
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [showSubmissions, setShowSubmissions] = useState(false)
  const [title, setTitle] = useState(() => readAssignmentDraft(lessonId)?.title ?? '')
  const [description, setDescription] = useState(() => readAssignmentDraft(lessonId)?.description ?? '')
  const [instructions, setInstructions] = useState(() => readAssignmentDraft(lessonId)?.instructions ?? '')
  const [deadline, setDeadline] = useState(() => readAssignmentDraft(lessonId)?.deadline ?? '')
  const [maxScore, setMaxScore] = useState(() => readAssignmentDraft(lessonId)?.maxScore ?? 100)
  const [allowResubmit, setAllowResubmit] = useState(() => readAssignmentDraft(lessonId)?.allowResubmit ?? false)
  const [maxResubmits, setMaxResubmits] = useState(() => readAssignmentDraft(lessonId)?.maxResubmits ?? 1)
  const [isActive, setIsActive] = useState(true)
  const [restoredDraft, setRestoredDraft] = useState(() => Boolean(readAssignmentDraft(lessonId)))
  const [validationErrors, setValidationErrors] = useState<string[]>([])
  const [gradingSubmission, setGradingSubmission] = useState<AssignmentSubmission | null>(null)
  const [gradeScore, setGradeScore] = useState(0)
  const [gradeFeedback, setGradeFeedback] = useState('')
  const initializedRef = useRef(false)

  useEffect(() => {
    if (isOpen) {
      fetchAssignment()
      initializedRef.current = false
    }
  }, [isOpen, fetchAssignment])

  useEffect(() => {
    if (assignment && !initializedRef.current) {
      setTitle(assignment.title)
      setDescription(assignment.description || '')
      setInstructions(assignment.instructions || '')
      setDeadline(assignment.deadline || '')
      setMaxScore(assignment.max_score)
      setAllowResubmit(assignment.allow_resubmit)
      setMaxResubmits(assignment.max_resubmits)
      setIsActive(assignment.is_active)
      initializedRef.current = true
    }
  }, [assignment])

  useEffect(() => {
    if (showSubmissions && assignment) {
      fetchSubmissions()
    }
  }, [showSubmissions, assignment, fetchSubmissions])

  const persistDraft = (patch: Partial<AssignmentDraftData>) => {
    if (assignment) return
    saveAssignmentDraft(lessonId, {
      title,
      description,
      instructions,
      deadline,
      maxScore,
      allowResubmit,
      maxResubmits,
      ...patch,
    })
  }

  const handleClearDraft = () => {
    clearAssignmentDraft(lessonId)
    setTitle('')
    setDescription('')
    setInstructions('')
    setDeadline('')
    setMaxScore(100)
    setAllowResubmit(false)
    setMaxResubmits(1)
    setRestoredDraft(false)
    setValidationErrors([])
  }

  const handleCreate = async () => {
    const result = validateAssignmentData({
      title,
      description,
      instructions,
      maxScore,
      deadline,
    })
    if (!result.isValid) {
      setValidationErrors(result.errors)
      return
    }
    setValidationErrors([])
    await createAssignment({
      title: title.trim(),
      description: description || undefined,
      instructions: instructions || undefined,
      deadline: deadline || undefined,
      max_score: maxScore,
      allow_resubmit: allowResubmit,
      max_resubmits: maxResubmits,
    })
    clearAssignmentDraft(lessonId)
    setRestoredDraft(false)
    setShowCreateForm(false)
  }

  const handleUpdate = async () => {
    const result = validateAssignmentData({
      title,
      description,
      instructions,
      maxScore,
      deadline,
    })
    if (!result.isValid) {
      setValidationErrors(result.errors)
      return
    }
    setValidationErrors([])
    await updateAssignment({
      title: title.trim(),
      description: description || undefined,
      instructions: instructions || undefined,
      deadline: deadline || undefined,
      max_score: maxScore,
      allow_resubmit: allowResubmit,
      max_resubmits: maxResubmits,
      is_active: isActive,
    })
  }

  const instructionsStats = countAssignmentTextStats(instructions)

  const handleDelete = async () => {
    if (confirm('Bạn có chắc chắn muốn xóa bài tập này không?')) {
      await deleteAssignment()
      onClose()
    }
  }

  const openGradingModal = (submission: AssignmentSubmission) => {
    setGradingSubmission(submission)
    setGradeScore(submission.score || 0)
    setGradeFeedback(submission.feedback || '')
  }

  const handleGrade = async () => {
    if (gradingSubmission) {
      await gradeSubmission(gradingSubmission.id, gradeScore, gradeFeedback)
      setGradingSubmission(null)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-foreground/40 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-fade-in">
      <div className="bg-surface-elevated border border-border rounded-2xl shadow-lift w-full max-w-4xl max-h-[90vh] overflow-hidden flex flex-col animate-slide-in-from-bottom">
        <div className="flex items-center justify-between p-4 border-b border-border">
          <div className="flex items-center gap-3">
            <ClipboardList className="h-5 w-5 text-warning" />
            <h2 className="text-lg font-semibold text-foreground">Xây Dựng Bài Tập Tự Luận</h2>
          </div>
          <Button variant="ghost" size="icon" onClick={onClose} aria-label="Đóng">
            <X className="h-5 w-5" />
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {!assignment && !showCreateForm && (
            <div className="text-center py-8">
              <ClipboardList className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
              <h3 className="text-lg font-medium mb-2">Chưa có bài tập nào</h3>
              <p className="text-muted-foreground mb-4">Tạo bài tập tự luận và giao bài cho học viên thực hành</p>
              <Button onClick={() => setShowCreateForm(true)} icon={<Plus className="h-4 w-4" />}>
                Tạo bài tập
              </Button>
            </div>
          )}

          {showCreateForm && (
            <Card className="p-4 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-medium">Tạo Bài Tập Mới</h3>
                  {restoredDraft && <Badge variant="info" label="Đã khôi phục bản nháp" />}
                </div>
                {(restoredDraft || title || description || instructions || deadline) && (
                  <button
                    type="button"
                    onClick={handleClearDraft}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-muted-foreground hover:text-destructive transition-colors"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    <span>Xóa nháp</span>
                  </button>
                )}
              </div>
              <div>
                <label className="text-sm font-medium">Tiêu đề bài tập</label>
                <Input
                  value={title}
                  onChange={(v) => {
                    setTitle(v)
                    persistDraft({ title: v })
                  }}
                  className="mt-1"
                  placeholder="Nhập tiêu đề bài tập..."
                />
              </div>
              <div>
                <label className="text-sm font-medium">Mô tả ngắn</label>
                <Textarea
                  value={description}
                  onChange={(e) => {
                    const val = e.target.value
                    setDescription(val)
                    persistDraft({ description: val })
                  }}
                  className="mt-1"
                  rows={2}
                />
              </div>
              <div>
                <div className="flex items-center justify-between gap-2">
                  <label className="text-sm font-medium">Hướng dẫn làm bài</label>
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {instructionsStats.words} từ · {instructionsStats.chars} ký tự
                  </span>
                </div>
                <Textarea
                  value={instructions}
                  onChange={(e) => {
                    const val = e.target.value
                    setInstructions(val)
                    persistDraft({ instructions: val })
                  }}
                  className="mt-1"
                  rows={4}
                  placeholder="Hướng dẫn chi tiết yêu cầu bài tập cho học viên..."
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="text-sm font-medium">Hạn chót nộp bài</label>
                  <Input
                    type="datetime-local"
                    value={deadline}
                    onChange={(v) => {
                      setDeadline(v)
                      persistDraft({ deadline: v })
                    }}
                    className="mt-1"
                  />
                </div>
                <div>
                  <label className="text-sm font-medium">Điểm tối đa</label>
                  <Input
                    type="number"
                    value={maxScore}
                    onChange={(v) => {
                      const parsed = Number(v)
                      const nextScore = v === '' || !Number.isFinite(parsed) ? 0 : parsed
                      setMaxScore(nextScore)
                      persistDraft({ maxScore: nextScore })
                    }}
                    className="mt-1"
                    min={1}
                  />
                </div>
              </div>
              {validationErrors.length > 0 && (
                <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive space-y-1">
                  {validationErrors.map((err, idx) => (
                    <div key={idx} className="flex items-start gap-1.5">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                      <span>{err}</span>
                    </div>
                  ))}
                </div>
              )}
              <div className="flex justify-end gap-2">
                <Button variant="ghost" onClick={() => { setShowCreateForm(false); setValidationErrors([]) }}>Hủy</Button>
                <Button onClick={handleCreate}>Tạo bài tập</Button>
              </div>
            </Card>
          )}

          {assignment && (
            <>
              <Card className="p-4 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <Input
                      value={title}
                      onChange={setTitle}
                      className="text-lg font-semibold max-w-md"
                      onBlur={handleUpdate}
                    />
                    <Badge variant={assignment.is_active ? 'success' : 'default'} label={assignment.is_active ? 'Đang mở' : 'Đã đóng'} />
                  </div>
                  <Button variant="danger" size="sm" onClick={handleDelete}>Xóa bài tập</Button>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 sm:gap-4 text-sm">
                  <div>
                    <span className="text-muted-foreground">Điểm tối đa: </span>
                    <span className="font-medium">{assignment.max_score}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Hạn chót: </span>
                    <span className="font-medium">{assignment.deadline ? new Date(assignment.deadline).toLocaleString('vi-VN') : 'Không có hạn'}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Nộp lại: </span>
                    <span className="font-medium">{assignment.allow_resubmit ? `Có (tối đa ${assignment.max_resubmits} lần)` : 'Không'}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Số bài nộp: </span>
                    <span className="font-medium">{assignment.submission_count || 0}</span>
                  </div>
                </div>
                <div>
                  <label className="text-sm font-medium">Mô tả ngắn</label>
                  <Textarea value={description} onChange={(e) => setDescription(e.target.value)} className="mt-1" rows={2} onBlur={handleUpdate} />
                </div>
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <label className="text-sm font-medium">Hướng dẫn làm bài</label>
                    <span className="text-xs text-muted-foreground tabular-nums">
                      {instructionsStats.words} từ · {instructionsStats.chars} ký tự
                    </span>
                  </div>
                  <Textarea value={instructions} onChange={(e) => setInstructions(e.target.value)} className="mt-1" rows={4} onBlur={handleUpdate} />
                </div>
                {validationErrors.length > 0 && (
                  <div role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-xs text-destructive space-y-1">
                    {validationErrors.map((err, idx) => (
                      <div key={idx} className="flex items-start gap-1.5">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                        <span>{err}</span>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              <Card className="p-4">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="font-medium">Bài nộp của học viên ({total})</h3>
                  <Button variant="outline" size="sm" onClick={() => setShowSubmissions(!showSubmissions)}>
                    {showSubmissions ? 'Ẩn' : 'Xem'} bài nộp
                  </Button>
                </div>

                {showSubmissions && (
                  <div className="space-y-3">
                    {submissions.map((sub) => (
                      <div key={sub.id} className="border border-border rounded-lg p-3">
                        <div className="flex items-start justify-between">
                          <div>
                            <p className="font-medium">{sub.student_name || 'Học viên ẩn danh'}</p>
                            <p className="text-sm text-muted-foreground">
                              Đã nộp: {new Date(sub.submitted_at).toLocaleString('vi-VN')}
                              {sub.is_late && <span className="text-destructive ml-2">(Nộp muộn)</span>}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            {sub.score !== null ? (
                              <Badge variant={sub.score >= 70 ? 'success' : sub.score >= 50 ? 'warning' : 'error'} label={`${sub.score}/${assignment.max_score}`} />
                            ) : (
                              <Badge variant="default" label="Chưa chấm" />
                            )}
                            <Button size="sm" variant="outline" onClick={() => openGradingModal(sub)}>
                              {sub.score !== null ? 'Chấm lại' : 'Chấm điểm'}
                            </Button>
                          </div>
                        </div>
                        {sub.submission_text && (
                          <p className="mt-2 text-sm bg-muted/30 p-2 rounded">{sub.submission_text}</p>
                        )}
                        {sub.attachments && sub.attachments.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-2">
                            {sub.attachments.map((att, idx) => (
                              <a key={idx} href={att.file_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-sm text-primary hover:underline">
                                <FileText className="h-4 w-4" /> {att.file_name}
                              </a>
                            ))}
                          </div>
                        )}
                        {sub.feedback && (
                          <p className="mt-2 text-sm text-muted-foreground italic">Nhận xét: {sub.feedback}</p>
                        )}
                      </div>
                    ))}
                    {submissions.length === 0 && (
                      <p className="text-center py-4 text-muted-foreground">Chưa có bài nộp nào</p>
                    )}
                  </div>
                )}
              </Card>
            </>
          )}

          <Modal open={!!gradingSubmission} onClose={() => setGradingSubmission(null)} title="Chấm Điểm Bài Nộp">
            <div className="space-y-4">
              <div>
                <label className="text-sm font-medium">Điểm số (trên thang {assignment?.max_score})</label>
                <Input type="number" value={gradeScore} onChange={(v) => setGradeScore(parseInt(v))} className="mt-1" min={0} max={assignment?.max_score} />
              </div>
              <div>
                <label className="text-sm font-medium">Nhận xét & Góp ý</label>
                <Textarea value={gradeFeedback} onChange={(e) => setGradeFeedback(e.target.value)} className="mt-1" rows={4} placeholder="Nhập nhận xét, hướng dẫn chi tiết cho học viên..." />
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="ghost" onClick={() => setGradingSubmission(null)}>Hủy</Button>
                <Button onClick={handleGrade}>Lưu điểm số</Button>
              </div>
            </div>
          </Modal>
        </div>
      </div>
    </div>
  )
}
