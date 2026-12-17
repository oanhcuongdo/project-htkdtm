/* eslint-disable react-hooks/set-state-in-effect */
import { useEffect, useMemo, useState } from 'react'
import {
  Check,
  Copy,
  Edit2,
  Plus,
  RotateCcw,
  Save,
  Search,
  StickyNote,
  Trash2,
  X,
} from 'lucide-react'
import { notesApi, type Note } from '../../../services/api'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Skeleton } from '../../../components/ui/Skeleton'
import { useToast } from '../../../components/ui/useToast'
import { cn } from '../../../utils/cn'

interface NotesPanelProps {
  courseId: string
  lessonId?: string
  lessonTitle?: string
}

export interface NoteDraftPayload {
  content: string
  updatedAt: string
}

export function getNoteDraftStorageKey(courseId: string, lessonId?: string): string {
  return `smartedu_note_draft_${courseId}_${lessonId || 'course'}`
}

export function readNoteDraft(courseId: string, lessonId?: string): string {
  if (typeof window === 'undefined') return ''
  try {
    const raw = window.localStorage.getItem(getNoteDraftStorageKey(courseId, lessonId))
    if (!raw) return ''
    const parsed = JSON.parse(raw) as Partial<NoteDraftPayload>
    if (parsed && typeof parsed === 'object' && typeof parsed.content === 'string') {
      return parsed.content
    }
    return ''
  } catch {
    return ''
  }
}

export function saveNoteDraft(courseId: string, content: string, lessonId?: string): void {
  if (typeof window === 'undefined') return
  const key = getNoteDraftStorageKey(courseId, lessonId)
  try {
    if (content.trim().length === 0) {
      window.localStorage.removeItem(key)
      return
    }
    const payload: NoteDraftPayload = {
      content,
      updatedAt: new Date().toISOString(),
    }
    window.localStorage.setItem(key, JSON.stringify(payload))
  } catch {
    // ignore storage quota/private mode errors
  }
}

export function clearNoteDraft(courseId: string, lessonId?: string): void {
  if (typeof window === 'undefined') return
  try {
    window.localStorage.removeItem(getNoteDraftStorageKey(courseId, lessonId))
  } catch {
    // ignore storage errors
  }
}

export function countNoteStats(text: string): { words: number; chars: number } {
  const safe = typeof text === 'string' ? text : ''
  const trimmed = safe.trim()
  return {
    words: trimmed ? trimmed.split(/\s+/).length : 0,
    chars: safe.length,
  }
}

export function filterNotesByQuery(notes: Note[], query: string): Note[] {
  if (!Array.isArray(notes) || notes.length === 0) return []
  const normalized = (query ?? '').trim().toLowerCase()
  if (!normalized) return [...notes]
  return notes.filter((note) => (note?.content ?? '').toLowerCase().includes(normalized))
}

export function formatNotesToMarkdown(notes: Note[], heading?: string): string {
  const title = heading?.trim() || 'Ghi chú bài học'
  if (!Array.isArray(notes) || notes.length === 0) {
    return `# ${title}\n\n_Chưa có ghi chú nào._`
  }

  const sections = notes.map((note, index) => {
    const timestampSource = note.updated_at || note.created_at
    let formattedDate = ''
    if (timestampSource) {
      const parsed = new Date(timestampSource)
      if (!Number.isNaN(parsed.getTime())) {
        formattedDate = ` (${parsed.toLocaleString('vi-VN', {
          day: '2-digit',
          month: '2-digit',
          year: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        })})`
      }
    }
    const content = (note.content ?? '').trim()
    return `## Ghi chú ${index + 1}${formattedDate}\n\n${content}`
  })

  return `# ${title}\n\n${sections.join('\n\n')}`
}

export function NotesPanel({ courseId, lessonId, lessonTitle }: NotesPanelProps) {
  const toast = useToast()
  const [notes, setNotes] = useState<Note[]>([])
  const [loading, setLoading] = useState(true)
  const [newContent, setNewContent] = useState(() => readNoteDraft(courseId, lessonId))
  const [restoredDraft, setRestoredDraft] = useState(
    () => readNoteDraft(courseId, lessonId).trim().length > 0
  )
  const [saving, setSaving] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editContent, setEditContent] = useState('')
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [copiedMarkdown, setCopiedMarkdown] = useState(false)

  useEffect(() => {
    const draft = readNoteDraft(courseId, lessonId)
    setNewContent(draft)
    setRestoredDraft(draft.trim().length > 0)

    setLoading(true)
    notesApi.list({ course_id: courseId, ...(lessonId ? { lesson_id: lessonId } : {}) })
      .then(res => setNotes(res.data))
      .catch(() => setNotes([]))
      .finally(() => setLoading(false))
  }, [courseId, lessonId])

  const handleDraftChange = (value: string) => {
    setNewContent(value)
    saveNoteDraft(courseId, value, lessonId)
    if (value.trim().length === 0) {
      setRestoredDraft(false)
    }
  }

  const handleClearDraft = () => {
    clearNoteDraft(courseId, lessonId)
    setNewContent('')
    setRestoredDraft(false)
  }

  const handleCreate = async () => {
    if (!newContent.trim()) return
    setSaving(true)
    try {
      const res = await notesApi.create({ course_id: courseId, lesson_id: lessonId, content: newContent.trim() })
      setNotes(prev => [res.data, ...prev])
      clearNoteDraft(courseId, lessonId)
      setNewContent('')
      setRestoredDraft(false)
      toast({ type: 'success', title: 'Đã lưu ghi chú' })
    } catch {
      toast({ type: 'error', title: 'Không thể lưu ghi chú' })
    } finally {
      setSaving(false)
    }
  }

  const draftStats = countNoteStats(newContent)
  const filteredNotes = useMemo(
    () => filterNotesByQuery(notes, searchQuery),
    [notes, searchQuery]
  )

  const handleCopyMarkdown = async () => {
    const heading = lessonTitle ? `Ghi chú – ${lessonTitle}` : 'Ghi chú cá nhân'
    const markdown = formatNotesToMarkdown(filteredNotes, heading)
    try {
      if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(markdown)
      }
      setCopiedMarkdown(true)
      toast({ type: 'success', title: 'Đã sao chép ghi chú dạng Markdown' })
      window.setTimeout(() => setCopiedMarkdown(false), 2000)
    } catch {
      toast({ type: 'error', title: 'Không thể sao chép ghi chú lúc này' })
    }
  }

  const handleEdit = (note: Note) => {
    setEditingId(note.id)
    setEditContent(note.content)
  }

  const handleSaveEdit = async (noteId: string) => {
    if (!editContent.trim()) return
    try {
      const res = await notesApi.update(noteId, { content: editContent.trim() })
      setNotes(prev => prev.map(n => n.id === noteId ? res.data : n))
      setEditingId(null)
      toast({ type: 'success', title: 'Đã cập nhật ghi chú' })
    } catch {
      toast({ type: 'error', title: 'Không thể cập nhật ghi chú' })
    }
  }

  const handleDelete = async (noteId: string) => {
    if (deletingId !== noteId) { setDeletingId(noteId); return }
    try {
      await notesApi.delete(noteId)
      setNotes(prev => prev.filter(n => n.id !== noteId))
      setDeletingId(null)
      toast({ type: 'success', title: 'Đã xóa ghi chú' })
    } catch {
      toast({ type: 'error', title: 'Không thể xóa ghi chú' })
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-border">
        <div className="flex items-center gap-2 min-w-0">
          <StickyNote className="h-4 w-4 text-primary shrink-0" />
          <h3 className="font-semibold text-foreground text-sm truncate">
            Ghi chú cá nhân{lessonTitle ? ` – ${lessonTitle}` : ''}
          </h3>
        </div>
        <Button
          size="sm"
          variant="outline"
          disabled={filteredNotes.length === 0}
          onClick={() => void handleCopyMarkdown()}
          icon={
            copiedMarkdown ? (
              <Check className="h-3.5 w-3.5 text-emerald-500" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )
          }
          className="h-7 px-2.5 text-xs shrink-0"
        >
          {copiedMarkdown ? 'Đã sao chép' : 'Sao chép Markdown'}
        </Button>
      </div>

      {/* New note composer */}
      <div className="space-y-2">
        {(restoredDraft || newContent.length > 0) && (
          <div className="flex flex-wrap items-center justify-between gap-2">
            {restoredDraft ? (
              <Badge variant="info" label="Đã khôi phục bản nháp" />
            ) : (
              <span className="text-[11px] text-muted-foreground">Đang tự động lưu nháp</span>
            )}
            <button
              type="button"
              onClick={handleClearDraft}
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-muted-foreground hover:text-destructive transition-colors"
            >
              <RotateCcw className="h-3 w-3" />
              <span>Xóa nháp</span>
            </button>
          </div>
        )}
        <textarea
          className="w-full rounded-lg border border-input bg-muted/30 px-3 py-2 text-sm text-foreground shadow-sm placeholder:text-muted-foreground/60 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 resize-none"
          rows={3}
          placeholder="Nhập ghi chú nhanh khi đang xem bài giảng..."
          value={newContent}
          onChange={e => handleDraftChange(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) handleCreate() }}
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
            <span>Nhấn Ctrl+Enter để lưu nhanh</span>
            <span aria-hidden>·</span>
            <span className="tabular-nums font-medium text-foreground/80">
              {draftStats.words} từ · {draftStats.chars} ký tự
            </span>
          </div>
          <Button
            size="sm"
            icon={<Plus className="h-3.5 w-3.5" />}
            onClick={handleCreate}
            loading={saving}
            disabled={!newContent.trim()}
          >
            Lưu ghi chú
          </Button>
        </div>
      </div>

      {/* Notes list */}
      {loading ? (
        <div className="space-y-3">
          {[...Array(2)].map((_, i) => (
            <div key={i} className="space-y-2 p-3 rounded-lg border border-border">
              <Skeleton className="h-3 w-3/4" />
              <Skeleton className="h-3 w-1/2" />
            </div>
          ))}
        </div>
      ) : notes.length === 0 ? (
        <div className="py-8 text-center">
          <StickyNote className="h-8 w-8 text-muted-foreground/40 mx-auto mb-2" />
          <p className="text-sm text-muted-foreground">Chưa có ghi chú nào cho bài học này.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {/* Quick search within notes */}
          <div className="flex items-center gap-2">
            <div className="relative flex-1">
              <Search className="h-3.5 w-3.5 text-muted-foreground absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tìm nhanh trong ghi chú..."
                aria-label="Tìm kiếm ghi chú"
                className="w-full h-8 pl-8 pr-7 rounded-lg border border-input bg-background text-xs text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery('')}
                  aria-label="Xóa từ khóa tìm ghi chú"
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
            {searchQuery.trim() && (
              <span className="text-[11px] text-muted-foreground tabular-nums shrink-0">
                {filteredNotes.length}/{notes.length}
              </span>
            )}
          </div>

          {filteredNotes.length === 0 ? (
            <div className="py-6 text-center space-y-2 rounded-lg border border-dashed border-border">
              <p className="text-xs text-muted-foreground">
                Không tìm thấy ghi chú nào khớp &ldquo;{searchQuery.trim()}&rdquo;.
              </p>
              <Button size="sm" variant="outline" onClick={() => setSearchQuery('')}>
                Xóa tìm kiếm
              </Button>
            </div>
          ) : (
            <div className="space-y-3">
          {filteredNotes.map(note => (
            <div key={note.id} className="group rounded-lg border border-border bg-muted/20 p-3 space-y-2">
              {editingId === note.id ? (
                <>
                  <textarea
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20 resize-none"
                    rows={3}
                    value={editContent}
                    onChange={e => setEditContent(e.target.value)}
                    autoFocus
                  />
                  <div className="flex gap-2 justify-end">
                    <Button size="sm" variant="ghost" onClick={() => setEditingId(null)}>Hủy</Button>
                    <Button size="sm" icon={<Save className="h-3.5 w-3.5" />} onClick={() => handleSaveEdit(note.id)}>Lưu</Button>
                  </div>
                </>
              ) : (
                <>
                  <p className="text-sm text-foreground whitespace-pre-wrap leading-relaxed">{note.content}</p>
                  <div className="flex items-center justify-between pt-1">
                    <span className="text-xs text-muted-foreground">
                      {new Date(note.updated_at).toLocaleString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })}
                    </span>
                    <div className="flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button
                        className="p-1 rounded hover:bg-muted text-muted-foreground hover:text-foreground transition"
                        onClick={() => handleEdit(note)}
                        title="Chỉnh sửa"
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        className={cn(
                          'p-1 rounded transition',
                          deletingId === note.id
                            ? 'bg-destructive/10 text-destructive hover:bg-destructive/20'
                            : 'hover:bg-muted text-muted-foreground hover:text-destructive'
                        )}
                        onClick={() => handleDelete(note.id)}
                        title={deletingId === note.id ? 'Nhấn lần nữa để xác nhận xóa' : 'Xóa'}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
          ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
