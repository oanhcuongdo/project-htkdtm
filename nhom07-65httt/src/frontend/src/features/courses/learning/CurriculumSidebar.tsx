import { useMemo, useState } from 'react'
import {
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ChevronsDownUp,
  ChevronsUpDown,
  FileCheck,
  FileText,
  HelpCircle,
  Paperclip,
  Search,
  Video,
  X,
} from 'lucide-react'
import { Button } from '../../../components/ui/Button'
import { EmptyState } from '../../../components/ui/EmptyState'
import { Progress } from '../../../components/ui/Progress'
import { cn } from '../../../utils/cn'
import {
  isVideoFile,
  itemKey,
  materialTypeLabel,
  type LearningItem,
  type LearningSection,
} from './types'

interface CurriculumSidebarProps {
  sections: LearningSection[]
  currentItem: LearningItem | null
  completedLessons: Set<string>
  completedMaterials: Set<string>
  open: boolean
  onClose: () => void
  onSelectItem: (item: LearningItem) => void
}

export type CurriculumStatusFilter = 'all' | 'incomplete' | 'completed'

export interface SectionProgressStats {
  completed: number
  total: number
  percent: number
}

export interface CurriculumFilterOptions {
  query?: string
  status?: CurriculumStatusFilter
  completedLessons: Set<string>
  completedMaterials: Set<string>
}

export function isCurriculumItemCompleted(
  item: LearningItem,
  completedLessons: Set<string>,
  completedMaterials: Set<string>
): boolean {
  return item.kind === 'lesson'
    ? completedLessons.has(item.id)
    : completedMaterials.has(item.id)
}

export function calculateSectionProgress(
  section: LearningSection,
  completedLessons: Set<string>,
  completedMaterials: Set<string>
): SectionProgressStats {
  const items = Array.isArray(section?.items) ? section.items : []
  const total = items.length
  if (total === 0) {
    return { completed: 0, total: 0, percent: 0 }
  }

  let completed = 0
  for (const item of items) {
    if (isCurriculumItemCompleted(item, completedLessons, completedMaterials)) {
      completed += 1
    }
  }

  return {
    completed,
    total,
    percent: Math.round((completed / total) * 100),
  }
}

export function filterCurriculumSections(
  sections: LearningSection[],
  options: CurriculumFilterOptions
): LearningSection[] {
  if (!Array.isArray(sections) || sections.length === 0) return []

  const normalizedQuery = (options.query ?? '').trim().toLowerCase()
  const status: CurriculumStatusFilter = options.status ?? 'all'

  const result: LearningSection[] = []

  for (const section of sections) {
    const items = Array.isArray(section?.items) ? section.items : []
    const sectionMatchesQuery =
      Boolean(normalizedQuery) && (section.title ?? '').toLowerCase().includes(normalizedQuery)

    const matchedItems = items.filter((item) => {
      const done = isCurriculumItemCompleted(
        item,
        options.completedLessons,
        options.completedMaterials
      )
      if (status === 'incomplete' && done) return false
      if (status === 'completed' && !done) return false

      if (!normalizedQuery || sectionMatchesQuery) return true

      const titleMatch = (item.title ?? '').toLowerCase().includes(normalizedQuery)
      const descMatch = (item.description ?? '').toLowerCase().includes(normalizedQuery)
      return titleMatch || descMatch
    })

    if (matchedItems.length > 0) {
      result.push({
        ...section,
        items: matchedItems,
      })
    }
  }

  return result
}

export function CurriculumSidebar({
  sections,
  currentItem,
  completedLessons,
  completedMaterials,
  open,
  onClose,
  onSelectItem,
}: CurriculumSidebarProps) {
  // Track collapsed sections (default all expanded)
  const [collapsedSections, setCollapsedSections] = useState<Set<string>>(new Set())
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState<CurriculumStatusFilter>('all')

  const toggleSection = (sectionId: string) => {
    setCollapsedSections((prev) => {
      const next = new Set(prev)
      if (next.has(sectionId)) next.delete(sectionId)
      else next.add(sectionId)
      return next
    })
  }

  const totalItemsCount = sections.reduce((acc, s) => acc + s.items.length, 0)
  const totalCompletedCount = sections.reduce(
    (acc, s) =>
      acc +
      s.items.filter((item) => isCurriculumItemCompleted(item, completedLessons, completedMaterials)).length,
    0
  )
  const percentComplete = totalItemsCount > 0 ? Math.round((totalCompletedCount / totalItemsCount) * 100) : 0

  const sectionProgressMap = useMemo(() => {
    const map = new Map<string, SectionProgressStats>()
    for (const section of sections) {
      map.set(section.id, calculateSectionProgress(section, completedLessons, completedMaterials))
    }
    return map
  }, [sections, completedLessons, completedMaterials])

  const filteredSections = useMemo(
    () =>
      filterCurriculumSections(sections, {
        query: searchQuery,
        status: statusFilter,
        completedLessons,
        completedMaterials,
      }),
    [sections, searchQuery, statusFilter, completedLessons, completedMaterials]
  )

  const allCollapsed =
    filteredSections.length > 0 && filteredSections.every((s) => collapsedSections.has(s.id))

  const handleToggleAllSections = () => {
    if (allCollapsed) {
      setCollapsedSections(new Set())
    } else {
      setCollapsedSections(new Set(sections.map((s) => s.id)))
    }
  }

  const resetFilters = () => {
    setSearchQuery('')
    setStatusFilter('all')
  }

  const content = (
    <div className="flex flex-col h-full bg-card">
      {/* Sidebar Header */}
      <div className="p-4 border-b border-border/60 bg-surface-elevated/80 backdrop-blur-md shrink-0 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <BookOpen className="h-4 w-4" />
            </span>
            <div>
              <h2 className="text-sm font-bold text-foreground">Giáo trình khóa học</h2>
              <p className="text-[11px] text-muted-foreground">
                {totalCompletedCount}/{totalItemsCount} hoàn thành
              </p>
            </div>
          </div>
          <Button
            variant="ghost"
            size="sm"
            icon={<X className="h-4 w-4" />}
            className="h-8 w-8 rounded-lg p-0 text-muted-foreground hover:text-foreground hover:bg-muted/80"
            onClick={onClose}
            title="Đóng giáo trình"
          />
        </div>

        {/* Micro progress meter */}
        <div className="space-y-1">
          <div className="flex justify-between text-[11px] font-semibold">
            <span className="text-muted-foreground">Tiến độ tổng quan</span>
            <span className="text-primary tabular-nums font-bold">{percentComplete}%</span>
          </div>
          <Progress value={percentComplete} size="sm" className="h-1.5" />
        </div>

        {/* Search, Status Filter & Expand/Collapse Controls */}
        {sections.length > 0 && (
          <div className="space-y-2 pt-1">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-muted-foreground absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tìm nhanh bài giảng..."
                aria-label="Tìm nhanh bài giảng trong giáo trình"
                className="w-full h-8 pl-8 pr-7 rounded-lg border border-input bg-background text-xs text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery('')}
                  aria-label="Xóa từ khóa tìm bài giảng"
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            <div className="flex items-center justify-between gap-1.5">
              <div className="inline-flex items-center gap-1 rounded-lg border border-border bg-muted/40 p-0.5">
                {(
                  [
                    { id: 'all', label: 'Tất cả' },
                    { id: 'incomplete', label: 'Chưa học' },
                    { id: 'completed', label: 'Đã xong' },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setStatusFilter(tab.id)}
                    className={cn(
                      'px-2 py-1 rounded-md text-[11px] font-semibold transition-all',
                      statusFilter === tab.id
                        ? 'bg-primary text-primary-foreground shadow-2xs'
                        : 'text-muted-foreground hover:text-foreground'
                    )}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              <button
                type="button"
                onClick={handleToggleAllSections}
                className="inline-flex items-center gap-1 rounded-lg border border-border bg-background px-2 py-1 text-[11px] font-semibold text-muted-foreground hover:text-foreground hover:bg-muted/60 transition-colors shrink-0"
                title={allCollapsed ? 'Mở tất cả các chương' : 'Thu gọn tất cả các chương'}
              >
                {allCollapsed ? (
                  <>
                    <ChevronsUpDown className="h-3 w-3" />
                    <span>Mở tất cả</span>
                  </>
                ) : (
                  <>
                    <ChevronsDownUp className="h-3 w-3" />
                    <span>Thu gọn tất cả</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Sections List */}
      <div className="flex-1 overflow-y-auto divide-y divide-border/40 scrollbar-thin">
        {sections.length === 0 ? (
          <div className="p-6">
            <EmptyState
              compact
              title="Chưa có nội dung"
              description="Khóa học chưa có bài học nào."
            />
          </div>
        ) : filteredSections.length === 0 ? (
          <div className="p-6 text-center space-y-2.5">
            <Search className="h-7 w-7 text-muted-foreground/50 mx-auto" />
            <p className="text-xs font-medium text-foreground">
              Không có bài học nào khớp bộ lọc hiện tại
            </p>
            <Button size="sm" variant="outline" onClick={resetFilters}>
              Đặt lại bộ lọc
            </Button>
          </div>
        ) : (
          filteredSections.map((section, sIndex) => {
            const isCollapsed = collapsedSections.has(section.id)
            const progress = sectionProgressMap.get(section.id) ??
              calculateSectionProgress(section, completedLessons, completedMaterials)
            const isSectionDone = progress.total > 0 && progress.completed === progress.total

            return (
              <div key={section.id} className="bg-card transition-colors">
                {/* Section Header Accordion */}
                <button
                  onClick={() => toggleSection(section.id)}
                  className="w-full flex items-center justify-between p-3.5 sm:px-4 text-left hover:bg-muted/40 transition-colors"
                >
                  <div className="min-w-0 flex-1 pr-2 space-y-1">
                    <div className="flex items-center gap-1.5">
                      <span className="text-[10px] font-extrabold uppercase tracking-wider text-muted-foreground">
                        Chương {sIndex + 1}
                      </span>
                      {isSectionDone && (
                        <span className="inline-flex items-center gap-0.5 text-[10px] font-bold text-success bg-success/15 px-1.5 py-0.2 rounded-full">
                          <CheckCircle2 className="h-2.5 w-2.5" /> Xong
                        </span>
                      )}
                    </div>
                    <p className="text-[13px] font-bold text-foreground line-clamp-1">
                      {section.title}
                    </p>
                    <div className="flex items-center justify-between gap-2 text-[11px] text-muted-foreground tabular-nums">
                      <span>
                        {progress.completed}/{progress.total} bài hoàn thành
                      </span>
                      <span className="font-semibold text-primary">{progress.percent}%</span>
                    </div>
                    {progress.total > 0 && (
                      <div className="h-1 w-full rounded-full bg-muted overflow-hidden">
                        <div
                          className={cn(
                            'h-full rounded-full transition-all duration-300',
                            isSectionDone ? 'bg-success' : 'bg-primary'
                          )}
                          style={{ width: `${progress.percent}%` }}
                        />
                      </div>
                    )}
                  </div>
                  <div className={cn(
                    'shrink-0 flex h-7 w-7 items-center justify-center rounded-lg text-muted-foreground transition-all',
                    isCollapsed ? 'bg-transparent' : 'bg-muted/60'
                  )}>
                    {isCollapsed ? (
                      <ChevronDown className="h-4 w-4" />
                    ) : (
                      <ChevronUp className="h-4 w-4" />
                    )}
                  </div>
                </button>

                {/* Lesson Items */}
                {!isCollapsed && (
                  <div className="py-1 px-2 pb-2 space-y-1 bg-muted/[0.15]">
                    {section.items.map((item, index) => {
                      const active = currentItem ? itemKey(item) === itemKey(currentItem) : false
                      const isCompleted =
                        item.kind === 'lesson'
                          ? completedLessons.has(item.id)
                          : completedMaterials.has(item.id)

                      return (
                        <CurriculumLessonItem
                          key={itemKey(item)}
                          item={item}
                          index={index}
                          active={active}
                          completed={isCompleted}
                          onClick={() => {
                            onSelectItem(item)
                            // On mobile, auto-close sidebar after selection
                            if (window.innerWidth < 1024) onClose()
                          }}
                        />
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })
        )}
      </div>
    </div>
  )

  // Desktop view (collapsible column on right)
  // Mobile view (slide-over drawer with backdrop)
  return (
    <>
      {/* Desktop Column */}
      {open && (
        <aside className="hidden lg:flex flex-col w-80 xl:w-96 shrink-0 border-l border-border/60 h-full overflow-hidden z-10 shadow-[0_0_24px_rgba(0,0,0,0.03)]">
          {content}
        </aside>
      )}

      {/* Mobile Drawer */}
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden flex justify-end">
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-black/50 backdrop-blur-xs animate-fade-in"
            onClick={onClose}
          />

          {/* Drawer content */}
          <div className="relative w-full max-w-sm h-full shadow-2xl animate-slide-in-right">
            {content}
          </div>
        </div>
      )}
    </>
  )
}

function CurriculumLessonItem({
  item,
  index,
  active,
  completed,
  onClick,
}: {
  item: LearningItem
  index: number
  active: boolean
  completed?: boolean
  onClick: () => void
}) {
  if (item.kind === 'material') {
    return (
      <button
        onClick={onClick}
        className={cn(
          'w-full rounded-xl px-3 py-2.5 text-left transition-all text-xs flex items-center gap-3 relative overflow-hidden group',
          active
            ? 'bg-gradient-to-r from-primary/[0.12] to-accent/[0.08] text-primary font-semibold ring-1 ring-primary/30 shadow-xs'
            : 'text-muted-foreground hover:bg-muted/70 hover:text-foreground'
        )}
      >
        {active && (
          <span className="absolute left-0 top-1/2 -translate-y-1/2 h-6 w-1 rounded-r-full bg-primary" />
        )}
        <div
          className={cn(
            'flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold transition-all',
            completed
              ? 'bg-success/15 text-success ring-1 ring-success/30'
              : active
              ? 'bg-primary text-primary-foreground shadow-xs'
              : 'bg-muted text-muted-foreground group-hover:bg-muted-foreground/20'
          )}
        >
          {completed ? <CheckCircle2 className="h-3.5 w-3.5" /> : index + 1}
        </div>
        <div className="min-w-0 flex-1">
          <p className="line-clamp-1 text-[13px] text-foreground font-medium">{item.title}</p>
          <span className="text-[10px] text-muted-foreground font-normal">
            {materialTypeLabel(item.material.material_type)}
          </span>
        </div>
      </button>
    )
  }

  const lesson = item.lesson
  const attachments = lesson.attachments || []
  const hasVideo = Boolean(lesson.video_url) || attachments.some((a) => isVideoFile(a.file_name, a.file_type))
  const hasContent = Boolean(lesson.content && lesson.content.trim().length > 0)
  const docAttachmentsCount = attachments.filter((a) => !isVideoFile(a.file_name, a.file_type)).length
  const hasQuiz = Boolean(lesson.has_quiz || lesson.quiz)
  const hasAssignment = Boolean(lesson.has_assignment || lesson.assignment)

  return (
    <button
      onClick={onClick}
      className={cn(
        'w-full rounded-xl px-3 py-2.5 text-left transition-all text-xs flex items-start gap-3 relative overflow-hidden group',
        active
          ? 'bg-gradient-to-r from-primary/[0.12] via-primary/[0.06] to-accent/[0.08] text-foreground ring-1 ring-primary/30 shadow-[0_2px_12px_rgba(79,70,229,0.1)]'
          : 'text-foreground/80 hover:bg-muted/70 hover:text-foreground'
      )}
    >
      {active && (
        <span className="absolute left-0 top-1/2 -translate-y-1/2 h-7 w-1 rounded-r-full bg-gradient-to-b from-primary to-accent" />
      )}

      <div
        className={cn(
          'mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold transition-all',
          completed
            ? 'bg-success/15 text-success ring-1 ring-success/30'
            : active
            ? 'bg-gradient-to-br from-primary to-accent text-white shadow-xs'
            : 'bg-muted text-muted-foreground group-hover:bg-muted-foreground/20'
        )}
      >
        {completed ? <CheckCircle2 className="h-3.5 w-3.5" /> : index + 1}
      </div>

      <div className="min-w-0 flex-1 space-y-1">
        <p className={cn('line-clamp-2 text-[13px] leading-snug', active ? 'text-foreground font-bold' : 'text-foreground/90 font-medium')}>
          {item.title}
        </p>

        {/* Feature micro-badges */}
        <div className="flex flex-wrap items-center gap-1">
          {hasVideo && (
            <span className="inline-flex items-center gap-1 text-[9px] font-semibold text-primary bg-primary/10 px-1.5 py-0.2 rounded-md">
              <Video className="h-2.5 w-2.5" /> Video
            </span>
          )}
          {hasContent && (
            <span className="inline-flex items-center gap-1 text-[9px] font-semibold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 px-1.5 py-0.2 rounded-md">
              <FileText className="h-2.5 w-2.5" /> Bài đọc
            </span>
          )}
          {docAttachmentsCount > 0 && (
            <span className="inline-flex items-center gap-1 text-[9px] font-semibold text-pink-600 dark:text-pink-400 bg-pink-500/10 px-1.5 py-0.2 rounded-md">
              <Paperclip className="h-2.5 w-2.5" /> {docAttachmentsCount}
            </span>
          )}
          {hasQuiz && (
            <span className="inline-flex items-center gap-1 text-[9px] font-semibold text-violet-600 dark:text-violet-400 bg-violet-500/10 px-1.5 py-0.2 rounded-md">
              <HelpCircle className="h-2.5 w-2.5" /> Quiz
            </span>
          )}
          {hasAssignment && (
            <span className="inline-flex items-center gap-1 text-[9px] font-semibold text-amber-600 dark:text-amber-400 bg-amber-500/10 px-1.5 py-0.2 rounded-md">
              <FileCheck className="h-2.5 w-2.5" /> Bài tập
            </span>
          )}
        </div>
      </div>
    </button>
  )
}
