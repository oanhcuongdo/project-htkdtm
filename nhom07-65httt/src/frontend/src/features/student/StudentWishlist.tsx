'use client'

import { useState, useEffect, useMemo } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import {
  Heart,
  Trash2,
  BookOpen,
  ArrowRight,
  Compass,
  Search,
  RotateCcw,
  X,
  Wallet,
  Copy,
  Check,
  StickyNote,
  Pencil,
} from 'lucide-react'
import { wishlistApi, type WishlistItem } from '../../services/api'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Skeleton } from '../../components/ui/Skeleton'
import { cn } from '../../utils/cn'

export type WishlistPriceFilter = 'all' | 'free' | 'paid'
export type WishlistSortOption = 'default' | 'price-asc' | 'price-desc' | 'title-asc'

export interface WishlistSummary {
  totalCount: number
  freeCount: number
  paidCount: number
  totalBudget: number
}

export interface WishlistFilterOptions {
  query?: string
  priceFilter?: WishlistPriceFilter
  sortBy?: WishlistSortOption
}

function normalizeCoursePrice(price: number | null | undefined): number {
  if (typeof price === 'number' && Number.isFinite(price) && price > 0) {
    return price
  }
  return 0
}

export function calculateWishlistSummary(items: WishlistItem[]): WishlistSummary {
  if (!Array.isArray(items) || items.length === 0) {
    return {
      totalCount: 0,
      freeCount: 0,
      paidCount: 0,
      totalBudget: 0,
    }
  }

  let freeCount = 0
  let paidCount = 0
  let totalBudget = 0

  for (const item of items) {
    const price = normalizeCoursePrice(item?.course_price)
    if (price === 0) {
      freeCount += 1
    } else {
      paidCount += 1
      totalBudget += price
    }
  }

  return {
    totalCount: items.length,
    freeCount,
    paidCount,
    totalBudget,
  }
}

export function filterAndSortWishlist(
  items: WishlistItem[],
  options: WishlistFilterOptions = {}
): WishlistItem[] {
  if (!Array.isArray(items) || items.length === 0) return []

  const normalizedQuery = (options.query ?? '').trim().toLowerCase()
  const priceFilter: WishlistPriceFilter = options.priceFilter ?? 'all'
  const sortBy: WishlistSortOption = options.sortBy ?? 'default'

  const filtered = items.filter((item) => {
    const price = normalizeCoursePrice(item?.course_price)
    if (priceFilter === 'free' && price !== 0) return false
    if (priceFilter === 'paid' && price <= 0) return false

    if (!normalizedQuery) return true
    const title = (item?.course_title ?? '').toLowerCase()
    return title.includes(normalizedQuery)
  })

  if (sortBy === 'default') return [...filtered]

  return [...filtered].sort((a, b) => {
    const priceA = normalizeCoursePrice(a?.course_price)
    const priceB = normalizeCoursePrice(b?.course_price)
    const titleA = a?.course_title ?? ''
    const titleB = b?.course_title ?? ''

    if (sortBy === 'price-asc') {
      if (priceA !== priceB) return priceA - priceB
      return titleA.localeCompare(titleB, 'vi')
    }
    if (sortBy === 'price-desc') {
      if (priceA !== priceB) return priceB - priceA
      return titleA.localeCompare(titleB, 'vi')
    }
    return titleA.localeCompare(titleB, 'vi')
  })
}

export const WISHLIST_NOTES_STORAGE_KEY = 'smartedu_wishlist_notes'

export function readWishlistNotes(): Record<string, string> {
  if (typeof window === 'undefined') return {}
  try {
    const raw = window.localStorage.getItem(WISHLIST_NOTES_STORAGE_KEY)
    if (!raw) return {}
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return {}
    }
    const clean: Record<string, string> = {}
    for (const [key, val] of Object.entries(parsed)) {
      const cleanKey = key.trim()
      if (cleanKey && typeof val === 'string') {
        const cleanVal = val.trim()
        if (cleanVal) {
          clean[cleanKey] = cleanVal
        }
      }
    }
    return clean
  } catch {
    return {}
  }
}

export function saveWishlistNote(
  courseId: string,
  note: string,
  currentNotes?: Record<string, string>
): Record<string, string> {
  const base = currentNotes ? { ...currentNotes } : readWishlistNotes()
  const cleanId = courseId.trim()
  if (!cleanId) return base

  const cleanNote = note.trim()
  if (cleanNote) {
    base[cleanId] = cleanNote
  } else {
    delete base[cleanId]
  }

  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem(WISHLIST_NOTES_STORAGE_KEY, JSON.stringify(base))
    } catch {
      // ignore storage quota/private mode errors
    }
  }
  return base
}

export function formatWishlistShareText(
  items: WishlistItem[],
  notes: Record<string, string> = {}
): string {
  if (!Array.isArray(items) || items.length === 0) {
    return 'Danh sách khóa học yêu thích SmartEdu hiện đang trống.'
  }

  const summary = calculateWishlistSummary(items)
  const formatVnd = (value: number) => `${new Intl.NumberFormat('vi-VN').format(value)}đ`

  const lines: string[] = [
    `Danh sách khóa học yêu thích SmartEdu (${summary.totalCount} khóa)`,
    `Tổng ngân sách dự kiến: ${summary.totalBudget === 0 ? '0đ' : formatVnd(summary.totalBudget)}`,
    '',
  ]

  items.forEach((item, idx) => {
    const price = normalizeCoursePrice(item?.course_price)
    const priceLabel = price === 0 ? 'Miễn phí' : formatVnd(price)
    const title = item?.course_title?.trim() || 'Khóa học'
    lines.push(`${idx + 1}. ${title} — ${priceLabel}`)
    const note = item?.course_id ? notes[item.course_id]?.trim() : ''
    if (note) {
      lines.push(`   Ghi chú: ${note}`)
    }
  })

  return lines.join('\n')
}

export function StudentWishlist() {
  const [items, setItems] = useState<WishlistItem[]>([])
  const [loading, setLoading] = useState(true)
  const [searchQuery, setSearchQuery] = useState('')
  const [priceFilter, setPriceFilter] = useState<WishlistPriceFilter>('all')
  const [sortBy, setSortBy] = useState<WishlistSortOption>('default')
  const [notes, setNotes] = useState<Record<string, string>>(() => readWishlistNotes())
  const [editingCourseId, setEditingCourseId] = useState<string | null>(null)
  const [draftNote, setDraftNote] = useState('')
  const [copiedList, setCopiedList] = useState(false)
  const router = useRouter()

  useEffect(() => {
    let cancelled = false
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true)
    wishlistApi
      .list()
      .then((res) => {
        if (!cancelled) setItems(res.data)
      })
      .catch(() => {
        if (!cancelled) setItems([])
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const removeItem = async (courseId: string) => {
    try {
      await wishlistApi.remove(courseId)
      setItems((prev) => prev.filter((i) => i.course_id !== courseId))
    } catch {
      // ignore
    }
  }

  const formatPrice = (price: number | null) => {
    if (price === null) return ''
    return new Intl.NumberFormat('vi-VN').format(price)
  }

  const summary = useMemo(() => calculateWishlistSummary(items), [items])
  const filteredItems = useMemo(
    () =>
      filterAndSortWishlist(items, {
        query: searchQuery,
        priceFilter,
        sortBy,
      }),
    [items, searchQuery, priceFilter, sortBy]
  )

  const hasActiveFilters =
    searchQuery.trim().length > 0 || priceFilter !== 'all' || sortBy !== 'default'

  const resetFilters = () => {
    setSearchQuery('')
    setPriceFilter('all')
    setSortBy('default')
  }

  const startEditingNote = (courseId: string) => {
    setEditingCourseId(courseId)
    setDraftNote(notes[courseId] ?? '')
  }

  const commitNote = (courseId: string) => {
    setNotes((prev) => saveWishlistNote(courseId, draftNote, prev))
    setEditingCourseId(null)
    setDraftNote('')
  }

  const cancelEditingNote = () => {
    setEditingCourseId(null)
    setDraftNote('')
  }

  const handleCopyWishlist = async () => {
    const text = formatWishlistShareText(filteredItems, notes)
    try {
      if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text)
      }
      setCopiedList(true)
      window.setTimeout(() => setCopiedList(false), 2000)
    } catch {
      setCopiedList(false)
    }
  }

  if (loading) {
    return (
      <div className="space-y-6 animate-fade-in font-body">
        <div className="space-y-2">
          <Skeleton className="h-8 w-48 rounded-xl" />
          <Skeleton className="h-4 w-64 rounded-md" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="rounded-2xl border border-border/70 bg-surface-elevated p-4 space-y-3">
              <Skeleton className="h-40 w-full rounded-xl" />
              <Skeleton className="h-5 w-3/4" />
              <Skeleton className="h-4 w-1/2" />
            </div>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-8 animate-fade-in font-body pb-12">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-rose-500/10 text-rose-500 ring-1 ring-rose-500/20 shadow-xs">
            <Heart className="h-5 w-5 fill-rose-500/20 text-rose-500" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl md:text-2xl font-extrabold text-foreground tracking-tight">
                Khóa học đã lưu
              </h1>
              <span className="text-2xs font-bold px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-600 dark:text-rose-400">
                {items.length} khóa
              </span>
            </div>
            <p className="text-xs md:text-sm text-muted-foreground">
              Danh sách khóa học bạn quan tâm để dành học trong tương lai
            </p>
          </div>
        </div>

        {items.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleCopyWishlist()}
              icon={copiedList ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
              className="rounded-xl border-border/70 text-xs"
            >
              {copiedList ? 'Đã sao chép' : 'Sao chép danh sách'}
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => router.push('/app/student/browse')}
              iconRight={<Compass className="h-4 w-4" />}
              className="rounded-xl border-border/70 text-xs"
            >
              Khám phá thêm
            </Button>
          </div>
        )}
      </div>

      {/* Content */}
      {items.length === 0 ? (
        <div className="rounded-3xl border-2 border-dashed border-border/80 bg-surface-elevated/40 p-12 text-center space-y-4 max-w-md mx-auto">
          <div className="flex h-16 w-16 mx-auto items-center justify-center rounded-2xl bg-rose-500/10 text-rose-500">
            <Heart className="h-8 w-8" />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-bold text-foreground">Danh sách yêu thích đang trống</h3>
            <p className="text-xs text-muted-foreground">
              Hãy lưu lại những khóa học bạn ấn tượng để dễ dàng tìm lại và đăng ký học bất cứ lúc nào.
            </p>
          </div>
          <Button
            onClick={() => router.push('/app/student/browse')}
            iconRight={<Compass className="h-4 w-4" />}
            className="rounded-xl px-5"
          >
            Khám phá khóa học ngay
          </Button>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Budget Summary Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <Card padding="responsive" className="space-y-1">
              <p className="text-xs text-muted-foreground">Tổng khóa đã lưu</p>
              <p className="text-xl font-bold text-foreground tabular-nums">{summary.totalCount}</p>
            </Card>
            <Card padding="responsive" className="space-y-1">
              <p className="text-xs text-muted-foreground">Khóa miễn phí</p>
              <p className="text-xl font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                {summary.freeCount}
              </p>
            </Card>
            <Card padding="responsive" className="space-y-1">
              <p className="text-xs text-muted-foreground">Khóa có phí</p>
              <p className="text-xl font-bold text-primary tabular-nums">{summary.paidCount}</p>
            </Card>
            <Card padding="responsive" className="space-y-1 border-primary/25 bg-primary/5">
              <div className="flex items-center justify-between gap-1 text-xs text-muted-foreground">
                <span>Tổng ngân sách dự kiến</span>
                <Wallet className="h-3.5 w-3.5 text-primary shrink-0" />
              </div>
              <p className="text-xl font-extrabold text-primary tabular-nums">
                {summary.totalBudget === 0 ? '0đ' : `${formatPrice(summary.totalBudget)}đ`}
              </p>
            </Card>
          </div>

          {/* Search, Price Filter & Sort Toolbar */}
          <Card padding="responsive" className="space-y-3">
            <div className="flex flex-col lg:flex-row lg:items-center gap-3">
              <div className="relative flex-1">
                <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Tìm khóa học yêu thích theo tên..."
                  aria-label="Tìm kiếm khóa học trong wishlist"
                  className="w-full h-9 pl-9 pr-8 rounded-xl border border-border bg-background text-xs sm:text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/30"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery('')}
                    aria-label="Xóa từ khóa tìm kiếm"
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="inline-flex items-center gap-1 rounded-xl border border-border bg-muted/40 p-1">
                  {(
                    [
                      { id: 'all', label: 'Tất cả' },
                      { id: 'free', label: 'Miễn phí' },
                      { id: 'paid', label: 'Có phí' },
                    ] as const
                  ).map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setPriceFilter(opt.id)}
                      className={cn(
                        'px-2.5 py-1 rounded-lg text-xs font-semibold transition-all',
                        priceFilter === opt.id
                          ? 'bg-primary text-primary-foreground shadow-2xs'
                          : 'text-muted-foreground hover:text-foreground'
                      )}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>

                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as WishlistSortOption)}
                  aria-label="Sắp xếp danh sách yêu thích"
                  className="h-9 rounded-xl border border-border bg-background px-2.5 text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-primary/30"
                >
                  <option value="default">Thứ tự mặc định</option>
                  <option value="price-asc">Giá tăng dần</option>
                  <option value="price-desc">Giá giảm dần</option>
                  <option value="title-asc">Tên A–Z</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/60">
              <Badge
                variant="primary"
                label={`Hiển thị ${filteredItems.length} / ${items.length} khóa`}
              />
              {hasActiveFilters && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={resetFilters}
                  icon={<RotateCcw className="h-3.5 w-3.5" />}
                >
                  Đặt lại bộ lọc
                </Button>
              )}
            </div>
          </Card>

          {filteredItems.length === 0 ? (
            <Card padding="responsive" className="text-center py-10 space-y-3">
              <Search className="h-9 w-9 text-muted-foreground mx-auto" />
              <h3 className="text-base font-bold text-foreground">
                Không có khóa học nào khớp bộ lọc
              </h3>
              <p className="text-xs text-muted-foreground max-w-md mx-auto">
                Hãy thử đổi từ khóa tìm kiếm hoặc đặt lại bộ lọc giá để xem toàn bộ danh sách đã lưu.
              </p>
              <Button
                size="sm"
                variant="outline"
                onClick={resetFilters}
                icon={<RotateCcw className="h-3.5 w-3.5" />}
              >
                Đặt lại bộ lọc
              </Button>
            </Card>
          ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {filteredItems.map((item) => (
            <div
              key={item.id}
              className="group relative flex flex-col justify-between rounded-2xl border border-border/70 bg-surface-elevated overflow-hidden hover:border-primary/40 hover:shadow-soft hover:-translate-y-1 transition-all duration-200"
            >
              <div>
                {/* Thumbnail */}
                <Link href={`/app/student/courses/${item.course_id}`}>
                  <div className="relative aspect-video bg-gradient-to-br from-primary/10 to-rose-500/10 overflow-hidden">
                    {item.course_thumbnail ? (
                      <img
                        src={item.course_thumbnail}
                        alt={item.course_title || ''}
                        className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                      />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center">
                        <BookOpen className="h-10 w-10 text-primary/40" />
                      </div>
                    )}

                    <div className="absolute bottom-2.5 left-2.5">
                      <span
                        className={cn(
                          'px-2 py-0.5 rounded-md text-3xs font-bold shadow-2xs backdrop-blur-xs',
                          item.course_price === 0
                            ? 'bg-emerald-500/90 text-white'
                            : 'bg-primary/90 text-white'
                        )}
                      >
                        {item.course_price === 0 ? 'Miễn phí' : `${formatPrice(item.course_price)}đ`}
                      </span>
                    </div>
                  </div>
                </Link>

                {/* Info & Personal Note */}
                <div className="p-4 space-y-2.5">
                  <Link
                    href={`/app/student/courses/${item.course_id}`}
                    className="font-bold text-sm text-foreground hover:text-primary transition-colors line-clamp-2 leading-snug block"
                  >
                    {item.course_title || 'Khóa học'}
                  </Link>

                  {editingCourseId === item.course_id ? (
                    <div className="space-y-2 pt-1">
                      <input
                        type="text"
                        value={draftNote}
                        onChange={(e) => setDraftNote(e.target.value)}
                        placeholder="VD: Học sau kỳ thi..."
                        maxLength={120}
                        aria-label="Ghi chú mục tiêu cá nhân"
                        className="w-full h-8 rounded-lg border border-border bg-background px-2.5 text-xs text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/30"
                      />
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={cancelEditingNote}
                          className="px-2 py-1 rounded-md text-2xs font-semibold text-muted-foreground hover:bg-muted"
                        >
                          Hủy
                        </button>
                        <button
                          type="button"
                          onClick={() => commitNote(item.course_id)}
                          className="px-2.5 py-1 rounded-md bg-primary text-primary-foreground text-2xs font-semibold hover:opacity-95"
                        >
                          Lưu
                        </button>
                      </div>
                    </div>
                  ) : notes[item.course_id] ? (
                    <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 px-2.5 py-1.5 text-xs text-foreground/90 flex items-start justify-between gap-2">
                      <div className="flex items-start gap-1.5 min-w-0">
                        <StickyNote className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                        <span className="break-words">{notes[item.course_id]}</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => startEditingNote(item.course_id)}
                        aria-label="Sửa ghi chú cá nhân"
                        title="Sửa ghi chú"
                        className="text-muted-foreground hover:text-foreground shrink-0 p-0.5"
                      >
                        <Pencil className="h-3 w-3" />
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => startEditingNote(item.course_id)}
                      className="inline-flex items-center gap-1 text-2xs font-medium text-muted-foreground hover:text-primary transition-colors"
                    >
                      <StickyNote className="h-3 w-3" />
                      <span>Thêm ghi chú mục tiêu</span>
                    </button>
                  )}
                </div>
              </div>

              {/* Actions Footer */}
              <div className="p-4 pt-0">
                <div className="pt-3 border-t border-border/50 flex items-center justify-between">
                  <Link
                    href={`/app/student/courses/${item.course_id}`}
                    className="inline-flex items-center gap-1 text-2xs font-bold text-primary hover:text-primary/80 transition-colors"
                  >
                    <span>Xem khóa học</span>
                    <ArrowRight className="h-3 w-3" />
                  </Link>

                  <button
                    onClick={() => removeItem(item.course_id)}
                    className="p-1.5 rounded-lg text-muted-foreground hover:text-rose-500 hover:bg-rose-500/10 transition-colors"
                    title="Xóa khỏi danh sách lưu"
                    aria-label="Xóa khỏi danh sách lưu"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
          )}
        </div>
      )}
    </div>
  )
}
