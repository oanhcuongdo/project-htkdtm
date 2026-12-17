'use client'

import { useEffect, useMemo, useState } from 'react'
import {
  ArrowLeft,
  ArrowUpDown,
  Clock,
  FileText,
  LayoutGrid,
  List,
  Search,
  Upload,
  X,
} from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import { DocumentViewer } from './DocumentViewer'
import { DocumentCard } from './DocumentCard'
import { UploadModal } from './UploadModal'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { PageHeader } from '../../components/ui/PageHeader'
import { EmptyState } from '../../components/ui/EmptyState'
import { useDocumentStatus } from '../../hooks/useDocumentStatus'
import type { DocumentItem } from '../../types'
import { cn } from '../../utils/cn'

export type DocumentTypeFilter = 'all' | 'pdf' | 'word' | 'other'
export type DocumentSortOption = 'recent' | 'name' | 'size' | 'status'

export const RECENT_DOCS_STORAGE_KEY = 'smartedu_recent_documents'
export const MAX_RECENT_DOCUMENTS = 5

export interface DocumentFilterOptions {
  query?: string
  typeFilter?: DocumentTypeFilter
  sortBy?: DocumentSortOption
  recentIds?: string[]
}

export function classifyDocumentCategory(
  doc: Pick<DocumentItem, 'name' | 'type'>
): Exclude<DocumentTypeFilter, 'all'> {
  const typeNorm = String(doc?.type ?? '').trim().toLowerCase()
  const nameNorm = String(doc?.name ?? '').trim().toLowerCase()

  if (typeNorm === 'pdf' || nameNorm.endsWith('.pdf')) {
    return 'pdf'
  }
  if (
    typeNorm === 'word' ||
    typeNorm === 'doc' ||
    typeNorm === 'docx' ||
    nameNorm.endsWith('.doc') ||
    nameNorm.endsWith('.docx')
  ) {
    return 'word'
  }
  return 'other'
}

export function parseDocumentSizeMB(sizeStr?: string | null): number {
  if (!sizeStr || typeof sizeStr !== 'string') return 0
  const trimmed = sizeStr.trim().toUpperCase()
  const num = parseFloat(trimmed)
  if (!Number.isFinite(num) || num <= 0) return 0
  if (trimmed.includes('GB')) return num * 1024
  if (trimmed.includes('KB')) return num / 1024
  if (trimmed.includes('MB')) return num
  if (trimmed.includes('B')) return num / (1024 * 1024)
  return num
}

export function filterAndSortDocuments(
  docs: DocumentItem[],
  options: DocumentFilterOptions = {}
): DocumentItem[] {
  if (!Array.isArray(docs) || docs.length === 0) return []

  const normalizedQuery = (options.query ?? '').trim().toLowerCase()
  const typeFilter: DocumentTypeFilter = options.typeFilter ?? 'all'
  const sortBy: DocumentSortOption = options.sortBy ?? 'name'
  const recentOrder = new Map<string, number>(
    (options.recentIds ?? []).map((id, idx) => [id, idx])
  )

  const filtered = docs.filter((doc) => {
    if (typeFilter !== 'all' && classifyDocumentCategory(doc) !== typeFilter) {
      return false
    }
    if (!normalizedQuery) return true
    return (doc.name ?? '').toLowerCase().includes(normalizedQuery)
  })

  return [...filtered].sort((a, b) => {
    if (sortBy === 'recent') {
      const rankA = recentOrder.has(a.id) ? (recentOrder.get(a.id) ?? Number.MAX_SAFE_INTEGER) : Number.MAX_SAFE_INTEGER
      const rankB = recentOrder.has(b.id) ? (recentOrder.get(b.id) ?? Number.MAX_SAFE_INTEGER) : Number.MAX_SAFE_INTEGER
      if (rankA !== rankB) return rankA - rankB
      return 0
    }
    if (sortBy === 'size') {
      return parseDocumentSizeMB(b.size) - parseDocumentSizeMB(a.size)
    }
    if (sortBy === 'status') {
      return (a.status ?? '').localeCompare(b.status ?? '')
    }
    return (a.name ?? '').localeCompare(b.name ?? '', 'vi')
  })
}

function normalizeRecentIds(rawList: unknown): string[] {
  if (!Array.isArray(rawList)) return []
  const seen = new Set<string>()
  const result: string[] = []
  for (const item of rawList) {
    if (typeof item === 'string') {
      const trimmed = item.trim()
      if (trimmed && !seen.has(trimmed)) {
        seen.add(trimmed)
        result.push(trimmed)
        if (result.length >= MAX_RECENT_DOCUMENTS) break
      }
    }
  }
  return result
}

export function readRecentDocumentIds(): string[] {
  if (typeof window === 'undefined') return []
  try {
    const raw = window.localStorage.getItem(RECENT_DOCS_STORAGE_KEY)
    if (!raw) return []
    return normalizeRecentIds(JSON.parse(raw))
  } catch {
    return []
  }
}

export function recordRecentDocumentId(docId: string, currentIds?: string[]): string[] {
  const trimmed = typeof docId === 'string' ? docId.trim() : ''
  const base = Array.isArray(currentIds) ? normalizeRecentIds(currentIds) : readRecentDocumentIds()
  if (!trimmed) return base

  const next = [trimmed, ...base.filter((id) => id !== trimmed)].slice(0, MAX_RECENT_DOCUMENTS)
  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem(RECENT_DOCS_STORAGE_KEY, JSON.stringify(next))
    } catch {
      // ignore storage quota/private mode errors
    }
  }
  return next
}

export function DocumentHub() {
  const docs = useAppStore((s) => s.documents.items)
  const selectedId = useAppStore((s) => s.documents.selectedId)
  const openUpload = useAppStore((s) => s.ui.openUploadModal)
  const uploadModalOpen = useAppStore((s) => s.ui.uploadModalOpen)
  const closeUploadModal = useAppStore((s) => s.ui.closeUploadModal)
  const loadDocuments = useAppStore((s) => s.documents.loadDocuments)
  const removeDoc = useAppStore((s) => s.documents.remove)
  const retryDoc = useAppStore((s) => s.documents.retry)
  const selectDoc = useAppStore((s) => s.documents.select)

  const [viewMode, setViewMode] = useState<'grid' | 'list'>('list')
  const [sortBy, setSortBy] = useState<DocumentSortOption>('name')
  const [typeFilter, setTypeFilter] = useState<DocumentTypeFilter>('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [recentIds, setRecentIds] = useState<string[]>(() => readRecentDocumentIds())
  const [showMobileViewer, setShowMobileViewer] = useState(false)

  const handleSelectDoc = (id: string) => {
    selectDoc(id)
    setRecentIds((prev) => recordRecentDocumentId(id, prev))
    if (window.innerWidth < 1024) {
      setShowMobileViewer(true)
    }
  }

  useDocumentStatus()

  useEffect(() => {
    loadDocuments()
  }, [loadDocuments])

  const selectedDoc = docs.find((d) => d.id === selectedId)
  const readyDocs = docs.filter((d) => d.status === 'ready').length

  const filteredDocs = useMemo(
    () =>
      filterAndSortDocuments(docs, {
        query: searchQuery,
        typeFilter,
        sortBy,
        recentIds,
      }),
    [docs, searchQuery, typeFilter, sortBy, recentIds]
  )

  const recentDocs = useMemo(
    () =>
      recentIds
        .map((id) => docs.find((d) => d.id === id))
        .filter((d): d is DocumentItem => Boolean(d)),
    [docs, recentIds]
  )

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        subtitle="Không gian học tập"
        title="Tài liệu của tôi"
        description={`${docs.length} tài liệu · ${readyDocs} đã sẵn sàng học tập`}
        icon={<FileText />}
        actions={
          <Button onClick={openUpload} icon={<Upload className="h-4 w-4" />}>
            Tải lên
          </Button>
        }
      />

      <div className="flex flex-1 gap-4 min-h-0">
        <div className="w-full shrink-0 lg:w-[360px] flex flex-col min-h-0 bg-surface-elevated/20 border border-border/40 rounded-2xl p-3 shadow-soft">
          {docs.length === 0 ? (
            <EmptyState
              icon={<FileText />}
              title="Chưa có tài liệu nào"
              description="Tải lên tệp PDF, video, audio hoặc liên kết để bắt đầu học tập cùng trợ lý AI."
              action={
                <Button onClick={openUpload} icon={<Upload className="h-4 w-4" />}>
                  Tải lên tài liệu đầu tiên
                </Button>
              }
              className="flex-1"
            />
          ) : (
            <>
              {/* Controls bar (Search, Type Filter, Sort, Grid/List view toggle) */}
              <div className="space-y-2.5 mb-3">
                {/* Search field */}
                <div className="relative">
                  <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground/60" />
                  <input
                    type="text"
                    placeholder="Tìm kiếm tài liệu..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="w-full rounded-xl border border-input bg-surface pl-9 pr-8 py-2 text-sm text-foreground placeholder:text-muted-foreground/70 outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
                  />
                  {searchQuery && (
                    <button
                      type="button"
                      onClick={() => setSearchQuery('')}
                      aria-label="Xóa từ khóa tìm kiếm"
                      className="absolute right-2.5 top-2.5 text-muted-foreground hover:text-foreground"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>

                {/* Document Type Filter Pills */}
                <div className="flex flex-wrap items-center gap-1 rounded-xl border border-border bg-muted/40 p-1">
                  {(
                    [
                      { id: 'all', label: 'Tất cả' },
                      { id: 'pdf', label: 'PDF' },
                      { id: 'word', label: 'Word' },
                      { id: 'other', label: 'Khác' },
                    ] as const
                  ).map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setTypeFilter(opt.id)}
                      className={cn(
                        'flex-1 px-2 py-1 rounded-lg text-[11px] font-semibold transition-all',
                        typeFilter === opt.id
                          ? 'bg-primary text-primary-foreground shadow-2xs'
                          : 'text-muted-foreground hover:text-foreground'
                      )}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>

                {/* Sort, Counter and View Toggle */}
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                    <ArrowUpDown className="h-3.5 w-3.5" />
                    <span>Sắp xếp:</span>
                    <select
                      value={sortBy}
                      onChange={(e) => setSortBy(e.target.value as DocumentSortOption)}
                      className="bg-transparent font-semibold text-foreground outline-none cursor-pointer hover:text-primary transition"
                    >
                      <option value="recent">Mới nhất</option>
                      <option value="name">Tên tài liệu (A–Z)</option>
                      <option value="size">Dung lượng</option>
                      <option value="status">Trạng thái</option>
                    </select>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <Badge variant="default" label={`${filteredDocs.length} / ${docs.length} tài liệu`} />
                    <div className="flex items-center gap-1 rounded-lg border border-border bg-muted/40 p-0.5">
                      <button
                        onClick={() => setViewMode('list')}
                        className={cn(
                          'p-1 rounded-md transition-all',
                          viewMode === 'list'
                            ? 'bg-surface shadow-soft text-foreground'
                            : 'text-muted-foreground hover:text-foreground'
                        )}
                        title="Xem danh sách"
                      >
                        <List className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => setViewMode('grid')}
                        className={cn(
                          'p-1 rounded-md transition-all',
                          viewMode === 'grid'
                            ? 'bg-surface shadow-soft text-foreground'
                            : 'text-muted-foreground hover:text-foreground'
                        )}
                        title="Xem dạng lưới"
                      >
                        <LayoutGrid className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>

                {/* Recent Documents Strip */}
                {recentDocs.length > 0 && (
                  <div className="rounded-xl border border-border/60 bg-background/60 p-2 space-y-1.5">
                    <div className="flex items-center gap-1 text-[11px] font-semibold text-muted-foreground">
                      <Clock className="h-3 w-3 text-primary" />
                      <span>Mở gần đây</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {recentDocs.map((doc) => (
                        <button
                          key={doc.id}
                          type="button"
                          onClick={() => handleSelectDoc(doc.id)}
                          className={cn(
                            'max-w-[150px] truncate rounded-md border px-2 py-0.5 text-[11px] font-medium transition-colors',
                            selectedId === doc.id
                              ? 'border-primary/40 bg-primary/10 text-primary'
                              : 'border-border bg-background text-foreground/80 hover:border-primary/40'
                          )}
                          title={doc.name}
                        >
                          {doc.name}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Document items list */}
              {filteredDocs.length === 0 ? (
                <div className="flex-1 flex flex-col items-center justify-center p-6 text-center text-xs text-muted-foreground gap-2">
                  <span>Không tìm thấy tài liệu phù hợp với bộ lọc hiện tại</span>
                  {(searchQuery || typeFilter !== 'all') && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setSearchQuery('')
                        setTypeFilter('all')
                      }}
                    >
                      Đặt lại bộ lọc
                    </Button>
                  )}
                </div>
              ) : viewMode === 'list' ? (
                <div className="flex-1 overflow-y-auto scrollbar-thin pr-1 space-y-2">
                  {filteredDocs.map((doc) => (
                    <DocumentCard
                      key={doc.id}
                      doc={doc}
                      isSelected={selectedId === doc.id}
                      onSelect={() => handleSelectDoc(doc.id)}
                      onRemove={removeDoc}
                      onRetry={retryDoc}
                    />
                  ))}
                </div>
              ) : (
                <div className="flex-1 overflow-y-auto scrollbar-thin pr-1 grid grid-cols-1 min-[420px]:grid-cols-2 gap-2 auto-rows-max">
                  {filteredDocs.map((doc) => (
                    <DocumentCard
                      key={doc.id}
                      doc={doc}
                      isSelected={selectedId === doc.id}
                      onSelect={() => handleSelectDoc(doc.id)}
                      onRemove={removeDoc}
                      onRetry={retryDoc}
                      variant="compact"
                      className="h-full"
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </div>

        <div className="hidden flex-1 lg:block min-h-0 bg-surface-elevated/30 border border-border/40 rounded-2xl p-4 shadow-soft">
          {selectedDoc ? (
            <DocumentViewer doc={selectedDoc} />
          ) : (
            <EmptyState
              icon={<FileText />}
              title="Chọn một tài liệu"
              description="Chọn tài liệu từ danh sách để xem nội dung, hỏi đáp với AI và tạo học liệu ôn tập."
              className="h-full"
            />
          )}
        </div>
      </div>

      {showMobileViewer && selectedDoc && (
        <div className="fixed inset-0 z-50 animate-fade-in lg:hidden">
          <div className="flex h-full flex-col bg-background">
            <div className="flex items-center gap-3 border-b border-border px-3 py-3 sm:px-4">
              <button
                onClick={() => setShowMobileViewer(false)}
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg hover:bg-muted transition-colors"
                aria-label="Quay lại"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <div className="min-w-0 flex-1">
                <p className="text-2xs font-semibold uppercase tracking-wider text-muted-foreground">
                  XEM TÀI LIỆU
                </p>
                <p className="text-sm font-semibold text-foreground truncate">{selectedDoc.name}</p>
              </div>
            </div>
            <div className="flex-1 min-h-0">
              <DocumentViewer doc={selectedDoc} />
            </div>
          </div>
        </div>
      )}

      <UploadModal open={uploadModalOpen} onClose={closeUploadModal} />
    </div>
  )
}
