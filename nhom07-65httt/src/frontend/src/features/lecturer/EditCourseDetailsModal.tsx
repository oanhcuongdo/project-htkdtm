/* eslint-disable react-hooks/set-state-in-effect */
import { useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  Sparkles,
} from 'lucide-react'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Input } from '../../components/ui/Input'
import { Modal } from '../../components/ui/Modal'
import { Textarea } from '../../components/ui/Textarea'
import { coursesApi, type Course } from '../../services/api'
import { useAppStore } from '../../stores/appStore'
import { cn } from '../../utils/cn'

export interface SmartEduCourseMetadata {
  input_skills: string[]
  output_skills: string[]
  prerequisites: string
  estimated_hours: number
  level: string
}

const SKILL_TAXONOMY = [
  'Tư duy lập trình',
  'Python',
  'JavaScript / TypeScript',
  'React / Next.js',
  'SQL & Cơ sở dữ liệu',
  'Phân tích dữ liệu (BI)',
  'Machine Learning / AI',
  'Thiết kế hệ thống & API',
  'Cloud & DevOps',
  'An toàn thông tin',
]

const LEVEL_OPTIONS = [
  { value: 'beginner', label: 'Cơ bản (Beginner)' },
  { value: 'intermediate', label: 'Trung cấp (Intermediate)' },
  { value: 'advanced', label: 'Nâng cao (Advanced)' },
]

const POPULAR_SKILL_SUGGESTIONS = [
  'Python',
  'SQL & Cơ sở dữ liệu',
  'React / Next.js',
  'Phân tích dữ liệu (BI)',
  'Machine Learning',
  'Cloud & Docker',
]

const MIN_ESTIMATED_HOURS = 1
const MAX_ESTIMATED_HOURS = 200

export function readCourseSmartEduMeta(courseId: string): SmartEduCourseMetadata | null {
  if (typeof window === 'undefined') return null
  try {
    const raw = localStorage.getItem(`smartedu_course_meta_${courseId}`)
    if (!raw) return null
    return JSON.parse(raw) as SmartEduCourseMetadata
  } catch {
    return null
  }
}

export function saveCourseSmartEduMeta(courseId: string, meta: SmartEduCourseMetadata): void {
  if (typeof window === 'undefined') return
  localStorage.setItem(`smartedu_course_meta_${courseId}`, JSON.stringify(meta))
}

export interface CourseReadinessInput {
  title?: string | null
  description?: string | null
  output_skills?: string[] | null
  prerequisites?: string | null
  estimated_hours?: number | string | null
  level?: string | null
}

export interface CourseReadinessResult {
  score: number
  missingItems: string[]
}

export function evaluateCourseReadiness(data: CourseReadinessInput): CourseReadinessResult {
  const checks: Array<{ ok: boolean; label: string }> = [
    {
      ok: Boolean(data.title?.trim()) && Boolean(data.description?.trim()),
      label: 'Tiêu đề và mô tả khóa học đầy đủ',
    },
    {
      ok: Array.isArray(data.output_skills) && data.output_skills.length > 0,
      label: 'Ít nhất 1 kỹ năng đầu ra (output_skills)',
    },
    {
      ok: Boolean(data.prerequisites?.trim()),
      label: 'Điều kiện tiên quyết (prerequisites)',
    },
    {
      ok: Number.isFinite(Number(data.estimated_hours)) && Number(data.estimated_hours) > 0,
      label: 'Thời lượng ước tính hợp lệ (> 0 giờ)',
    },
    {
      ok: Boolean(data.level?.trim()),
      label: 'Cấp độ khóa học (level)',
    },
  ]

  const passed = checks.filter((c) => c.ok).length
  const missingItems = checks.filter((c) => !c.ok).map((c) => c.label)
  const score = Math.round((passed / checks.length) * 100)
  return { score, missingItems }
}

function formatCoursePrice(rawPrice: string): string {
  const parsed = Number(rawPrice)
  if (!Number.isFinite(parsed) || parsed <= 0) return 'Miễn phí'
  return `${new Intl.NumberFormat('vi-VN').format(parsed)}đ`
}

function formatJsonArrayString(value: string | null | undefined): string {
  if (!value) return ''
  const trimmed = value.trim()
  if (trimmed.startsWith('[') && trimmed.endsWith(']')) {
    try {
      const parsed = JSON.parse(trimmed)
      if (Array.isArray(parsed)) {
        return parsed.map((item) => String(item).trim()).filter(Boolean).join(', ')
      }
    } catch {
      // Fallback to raw string
    }
  }
  return value
}

function getLevelLabel(levelValue: string): string {
  const matched = LEVEL_OPTIONS.find((opt) => opt.value === levelValue)
  return matched ? matched.label : levelValue || 'Cơ bản (Beginner)'
}

interface EditCourseDetailsModalProps {
  course: Course
  open: boolean
  onClose: () => void
  onSaved: (course: Course) => void
}

export function EditCourseDetailsModal({ course, open, onClose, onSaved }: EditCourseDetailsModalProps) {
  const toasts = useAppStore((state) => state.toasts)
  const [title, setTitle] = useState(course.title)
  const [description, setDescription] = useState(course.description)
  const [price, setPrice] = useState(String(course.price ?? 0))
  const [level, setLevel] = useState(course.level || 'beginner')
  const [language, setLanguage] = useState(course.language || 'Tiếng Việt')
  const [estimatedHours, setEstimatedHours] = useState('12')
  const [inputSkills, setInputSkills] = useState<string[]>([])
  const [outputSkills, setOutputSkills] = useState<string[]>([])
  const [requirements, setRequirements] = useState(course.requirements || '')
  const [learningOutcomes, setLearningOutcomes] = useState(formatJsonArrayString(course.learning_outcomes))
  const [tags, setTags] = useState(formatJsonArrayString(course.tags))
  const [showPreview, setShowPreview] = useState(false)
  const [validationErrors, setValidationErrors] = useState<{
    estimatedHours?: string
    outputSkills?: string
    general?: string
  }>({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    const savedMeta = readCourseSmartEduMeta(course.id)
    setTitle(course.title)
    setDescription(course.description)
    setPrice(String(course.price ?? 0))
    setLevel(savedMeta?.level || course.level || 'beginner')
    setLanguage(course.language || 'Tiếng Việt')
    setEstimatedHours(String(savedMeta?.estimated_hours ?? 12))
    setInputSkills(savedMeta?.input_skills || [])
    setOutputSkills(savedMeta?.output_skills || [])
    setRequirements(savedMeta?.prerequisites || course.requirements || '')
    setLearningOutcomes(formatJsonArrayString(course.learning_outcomes))
    setTags(formatJsonArrayString(course.tags))
  }, [course, open])

  const toggleSkill = (list: string[], setList: (next: string[]) => void, skill: string) => {
    if (list.includes(skill)) {
      setList(list.filter((s) => s !== skill))
    } else {
      setList([...list, skill])
    }
  }

  const addSkillUnique = (list: string[], setList: (next: string[]) => void, skill: string) => {
    if (!list.includes(skill)) {
      setList([...list, skill])
    }
  }

  const availableInputSkills = useMemo(
    () => Array.from(new Set([...SKILL_TAXONOMY, ...inputSkills])),
    [inputSkills]
  )

  const availableOutputSkills = useMemo(
    () => Array.from(new Set([...SKILL_TAXONOMY, ...outputSkills])),
    [outputSkills]
  )

  const handleClose = () => {
    setValidationErrors({})
    onClose()
  }

  const readiness = useMemo(
    () =>
      evaluateCourseReadiness({
        title,
        description,
        output_skills: outputSkills,
        prerequisites: requirements,
        estimated_hours: estimatedHours,
        level,
      }),
    [title, description, outputSkills, requirements, estimatedHours, level]
  )

  const save = async () => {
    const nextErrors: {
      estimatedHours?: string
      outputSkills?: string
      general?: string
    } = {}

    if (!title.trim()) {
      nextErrors.general = 'Vui lòng nhập tên khóa học.'
    }

    const parsedPrice = Number(price)
    if (!nextErrors.general && (Number.isNaN(parsedPrice) || parsedPrice < 0)) {
      nextErrors.general = 'Giá học phí không hợp lệ.'
    }

    const parsedHours = Number(estimatedHours)
    if (
      !Number.isFinite(parsedHours) ||
      parsedHours < MIN_ESTIMATED_HOURS ||
      parsedHours > MAX_ESTIMATED_HOURS
    ) {
      nextErrors.estimatedHours = `Thời lượng ước tính phải nằm trong khoảng từ ${MIN_ESTIMATED_HOURS} đến ${MAX_ESTIMATED_HOURS} giờ.`
    }

    if (outputSkills.length === 0) {
      nextErrors.outputSkills =
        'Vui lòng chọn ít nhất 1 kỹ năng đầu ra (output_skills) trước khi lưu.'
    }

    if (Object.keys(nextErrors).length > 0) {
      setValidationErrors(nextErrors)
      const firstError =
        nextErrors.general || nextErrors.estimatedHours || nextErrors.outputSkills || 'Dữ liệu chưa hợp lệ.'
      toasts.add({ type: 'error', title: firstError })
      return
    }

    setValidationErrors({})

    const mergedTags = Array.from(
      new Set([
        ...tags
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
        ...outputSkills,
      ])
    ).join(', ')

    saveCourseSmartEduMeta(course.id, {
      input_skills: inputSkills,
      output_skills: outputSkills,
      prerequisites: requirements.trim(),
      estimated_hours: parsedHours,
      level,
    })

    setSaving(true)
    try {
      const res = await coursesApi.update(course.id, {
        title: title.trim(),
        description: description.trim(),
        price: parsedPrice,
        level: level.trim(),
        language: language.trim(),
        requirements: requirements.trim() || null,
        learning_outcomes: learningOutcomes.trim() || null,
        tags: mergedTags || null,
      })
      onSaved(res.data)
      toasts.add({ type: 'success', title: 'Cập nhật thông tin & metadata SmartEdu thành công' })
      onClose()
    } catch {
      toasts.add({ type: 'error', title: 'Không thể cập nhật khóa học lên máy chủ' })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Chỉnh sửa khóa học nội bộ (Chuẩn Metadata SmartEdu)"
      description="Điền đầy đủ kỹ năng đầu vào/đầu ra theo taxonomy, điều kiện tiên quyết, cấp độ và thời lượng trước khi gửi Admin duyệt mở bán."
      size="3xl"
      footer={
        <>
          <Button variant="ghost" onClick={handleClose}>
            Hủy
          </Button>
          <Button onClick={save} loading={saving}>
            Lưu metadata khóa học
          </Button>
        </>
      }
    >
      <div className="grid gap-5 max-h-[70vh] overflow-y-auto pr-1">
        {validationErrors.general && (
          <p
            role="alert"
            className="flex items-start gap-1.5 rounded-xl border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs font-medium text-destructive"
          >
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{validationErrors.general}</span>
          </p>
        )}
        {/* Readiness Score & Metadata Checklist */}
        <Card padding="md" className="space-y-3 bg-muted/30">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold text-foreground">
                Mức độ sẵn sàng gửi duyệt
              </span>
              <Badge
                variant={
                  readiness.score === 100
                    ? 'success'
                    : readiness.score >= 60
                      ? 'warning'
                      : 'error'
                }
                label={`${readiness.score}%`}
              />
            </div>
            <span className="text-xs text-muted-foreground">
              {readiness.score === 100
                ? 'Sẵn sàng gửi Admin duyệt'
                : `Còn thiếu ${readiness.missingItems.length} mục`}
            </span>
          </div>

          <div
            role="progressbar"
            aria-valuenow={readiness.score}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Mức độ sẵn sàng gửi duyệt"
            className="h-2.5 w-full overflow-hidden rounded-full bg-muted"
          >
            <div
              className={cn(
                'h-full transition-all duration-300',
                readiness.score === 100
                  ? 'bg-emerald-500'
                  : readiness.score >= 60
                    ? 'bg-amber-500'
                    : 'bg-destructive'
              )}
              style={{ width: `${readiness.score}%` }}
            />
          </div>

          {readiness.missingItems.length === 0 ? (
            <p className="flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-400">
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
              Hồ sơ metadata đã đầy đủ 100% theo chuẩn SmartEdu.
            </p>
          ) : (
            <ul className="grid gap-1 sm:grid-cols-2">
              {readiness.missingItems.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-1.5 text-xs text-amber-700 dark:text-amber-300"
                >
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* Live Catalog Card Preview Toggle & Card */}
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs text-muted-foreground">
              Kiểm tra giao diện hiển thị của khóa học trên danh mục học viên
            </span>
            <Button
              size="sm"
              variant={showPreview ? 'primary' : 'outline'}
              icon={showPreview ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              onClick={() => setShowPreview((prev) => !prev)}
            >
              {showPreview ? 'Ẩn Xem trước thẻ Catalog' : 'Xem trước thẻ Catalog (Live Preview)'}
            </Button>
          </div>

          {showPreview && (
            <Card
              variant="elevated"
              padding="md"
              className="space-y-3 border-primary/25 bg-surface-elevated"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="primary" label="Khóa nội bộ SmartEdu" />
                  <Badge variant="outline" label={getLevelLabel(level)} />
                </div>
                <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <Clock className="h-3.5 w-3.5 text-primary" />
                  {Number.isFinite(Number(estimatedHours)) && Number(estimatedHours) > 0
                    ? `${Number(estimatedHours)} giờ`
                    : 'Chưa rõ thời lượng'}
                </span>
              </div>

              <div className="space-y-1">
                <h4 className="text-sm font-bold text-foreground">
                  {title.trim() || 'Chưa có tên khóa học'}
                </h4>
                <p className="line-clamp-2 text-xs text-muted-foreground">
                  {description.trim() || 'Chưa có mô tả khóa học. Nhập mô tả để học viên hiểu rõ nội dung.'}
                </p>
              </div>

              {outputSkills.length > 0 ? (
                <div className="flex flex-wrap items-center gap-1.5">
                  {outputSkills.slice(0, 3).map((skill) => (
                    <Badge key={`preview-${skill}`} variant="success" label={skill} />
                  ))}
                  {outputSkills.length > 3 && (
                    <Badge variant="default" label={`+${outputSkills.length - 3} kỹ năng`} />
                  )}
                </div>
              ) : (
                <p className="text-[11px] italic text-muted-foreground">
                  Chưa chọn kỹ năng đầu ra (tối đa 3 chip hiển thị trên thẻ Catalog).
                </p>
              )}

              <div className="flex items-center justify-between border-t border-border pt-2.5 text-xs">
                <span className="text-muted-foreground">
                  Ngôn ngữ: <strong className="text-foreground">{language.trim() || 'Tiếng Việt'}</strong>
                </span>
                <span className="text-sm font-bold text-primary">{formatCoursePrice(price)}</span>
              </div>
            </Card>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="text-sm font-medium text-foreground">Tên khóa học *</label>
            <Input
              value={title}
              onChange={(val) => {
                setTitle(val)
                if (validationErrors.general) {
                  setValidationErrors((prev) => ({ ...prev, general: undefined }))
                }
              }}
              className="mt-2"
            />
          </div>
          <div>
            <label className="text-sm font-medium text-foreground">Giá học phí (VNĐ)</label>
            <Input
              type="number"
              value={price}
              onChange={(val) => {
                setPrice(val)
                if (validationErrors.general) {
                  setValidationErrors((prev) => ({ ...prev, general: undefined }))
                }
              }}
              className="mt-2"
              min={0}
            />
          </div>
          <div>
            <label className="text-sm font-medium text-foreground">Cấp độ (Level) *</label>
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              className="mt-2 h-10 w-full rounded-md border border-input bg-surface-elevated px-3 text-sm text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
            >
              {LEVEL_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-sm font-medium text-foreground">
              Thời lượng ước tính (giờ) * ({MIN_ESTIMATED_HOURS}–{MAX_ESTIMATED_HOURS} giờ)
            </label>
            <Input
              type="number"
              value={estimatedHours}
              onChange={(val) => {
                setEstimatedHours(val)
                if (validationErrors.estimatedHours) {
                  setValidationErrors((prev) => ({ ...prev, estimatedHours: undefined }))
                }
              }}
              className="mt-2"
              min={MIN_ESTIMATED_HOURS}
              max={MAX_ESTIMATED_HOURS}
              placeholder="VD: 16"
            />
            {validationErrors.estimatedHours && (
              <p
                role="alert"
                className="mt-1.5 flex items-start gap-1.5 text-xs font-medium text-destructive"
              >
                <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                <span>{validationErrors.estimatedHours}</span>
              </p>
            )}
          </div>
          <div>
            <label className="text-sm font-medium text-foreground">Ngôn ngữ</label>
            <Input value={language} onChange={setLanguage} className="mt-2" placeholder="Tiếng Việt, Tiếng Anh..." />
          </div>
        </div>

        {/* Input Skills Taxonomy */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-foreground">
            Kỹ năng đầu vào (Taxonomy) — Học viên nên biết trước
          </label>
          <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-dashed border-border bg-muted/20 px-3 py-2">
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-muted-foreground">
              <Sparkles className="h-3.5 w-3.5 text-amber-500" />
              Gợi ý nhanh:
            </span>
            {POPULAR_SKILL_SUGGESTIONS.map((skill) => {
              const added = inputSkills.includes(skill)
              return (
                <button
                  key={`quick-in-${skill}`}
                  type="button"
                  disabled={added}
                  onClick={() => addSkillUnique(inputSkills, setInputSkills, skill)}
                  className={cn(
                    'rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-all',
                    added
                      ? 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300 cursor-default'
                      : 'border-border bg-background text-foreground hover:border-amber-500/50'
                  )}
                >
                  {added ? '✓ ' : '+ '}
                  {skill}
                </button>
              )
            })}
          </div>
          <div className="flex flex-wrap gap-2">
            {availableInputSkills.map((skill) => {
              const selected = inputSkills.includes(skill)
              return (
                <button
                  key={`in-${skill}`}
                  type="button"
                  onClick={() => toggleSkill(inputSkills, setInputSkills, skill)}
                  className={cn(
                    'rounded-lg border px-2.5 py-1 text-xs font-medium transition-all',
                    selected
                      ? 'border-amber-500 bg-amber-500/15 text-amber-700 dark:text-amber-300'
                      : 'border-border bg-background text-muted-foreground hover:text-foreground'
                  )}
                >
                  {selected ? '✓ ' : '+ '}
                  {skill}
                </button>
              )
            })}
          </div>
        </div>

        {/* Output Skills Taxonomy */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-foreground">
            Kỹ năng đầu ra (Taxonomy) * — Bắt buộc để AI gợi ý & dựng Roadmap
          </label>
          <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-dashed border-border bg-muted/20 px-3 py-2">
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-muted-foreground">
              <Sparkles className="h-3.5 w-3.5 text-primary" />
              Gợi ý nhanh:
            </span>
            {POPULAR_SKILL_SUGGESTIONS.map((skill) => {
              const added = outputSkills.includes(skill)
              return (
                <button
                  key={`quick-out-${skill}`}
                  type="button"
                  disabled={added}
                  onClick={() => {
                    addSkillUnique(outputSkills, setOutputSkills, skill)
                    if (validationErrors.outputSkills) {
                      setValidationErrors((prev) => ({ ...prev, outputSkills: undefined }))
                    }
                  }}
                  className={cn(
                    'rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-all',
                    added
                      ? 'border-primary/40 bg-primary/10 text-primary cursor-default'
                      : 'border-border bg-background text-foreground hover:border-primary/50'
                  )}
                >
                  {added ? '✓ ' : '+ '}
                  {skill}
                </button>
              )
            })}
          </div>
          <div className="flex flex-wrap gap-2">
            {availableOutputSkills.map((skill) => {
              const selected = outputSkills.includes(skill)
              return (
                <button
                  key={`out-${skill}`}
                  type="button"
                  onClick={() => {
                    toggleSkill(outputSkills, setOutputSkills, skill)
                    if (validationErrors.outputSkills) {
                      setValidationErrors((prev) => ({ ...prev, outputSkills: undefined }))
                    }
                  }}
                  className={cn(
                    'rounded-lg border px-2.5 py-1 text-xs font-medium transition-all',
                    selected
                      ? 'border-primary bg-primary/15 text-primary'
                      : 'border-border bg-background text-muted-foreground hover:text-foreground'
                  )}
                >
                  {selected ? '✓ ' : '+ '}
                  {skill}
                </button>
              )
            })}
          </div>
          {validationErrors.outputSkills && (
            <p
              role="alert"
              className="mt-1.5 flex items-start gap-1.5 text-xs font-medium text-destructive"
            >
              <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>{validationErrors.outputSkills}</span>
            </p>
          )}
        </div>

        <div>
          <label className="text-sm font-medium text-foreground">Điều kiện tiên quyết (Prerequisites)</label>
          <Textarea
            value={requirements}
            onChange={(event) => setRequirements(event.target.value)}
            className="mt-2"
            placeholder="VD: Đã hoàn thành lập trình cơ bản hoặc biết sử dụng SQL..."
          />
        </div>

        <div>
          <label className="text-sm font-medium text-foreground">Mô tả khóa học</label>
          <Textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            className="mt-2 min-h-24"
          />
        </div>

        <div>
          <label className="text-sm font-medium text-foreground">Mục tiêu đầu ra chi tiết</label>
          <Textarea
            value={learningOutcomes}
            onChange={(event) => setLearningOutcomes(event.target.value)}
            className="mt-2"
          />
        </div>

        <div>
          <label className="text-sm font-medium text-foreground">Thẻ phân loại bổ sung (Tags)</label>
          <Input value={tags} onChange={setTags} className="mt-2" placeholder="Cách nhau bằng dấu phẩy" />
        </div>
      </div>
    </Modal>
  )
}