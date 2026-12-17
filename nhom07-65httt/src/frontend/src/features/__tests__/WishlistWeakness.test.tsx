import { beforeEach, describe, expect, it } from 'vitest'
import type { WeaknessAreaItem, WishlistItem } from '../../services/api'
import {
  WISHLIST_NOTES_STORAGE_KEY,
  calculateWishlistSummary,
  filterAndSortWishlist,
  formatWishlistShareText,
  readWishlistNotes,
  saveWishlistNote,
} from '../student/StudentWishlist'
import {
  classifyWeaknessPriority,
  filterWeaknessesByPriority,
  formatRemediationPlanText,
} from '../student/WeaknessRemediationWidget'

function makeWishlistItem(overrides: Partial<WishlistItem> = {}): WishlistItem {
  return {
    id: 'wl-1',
    user_id: 'u-1',
    course_id: 'c-1',
    course_title: 'Python Cơ Bản',
    course_thumbnail: null,
    course_price: 299_000,
    created_at: '2026-12-10T10:00:00Z',
    ...overrides,
  }
}

function makeWeakness(overrides: Partial<WeaknessAreaItem> = {}): WeaknessAreaItem {
  return {
    lesson_id: 'lesson-1',
    lesson_title: 'Hàm và Đệ quy',
    course_id: 'c-1',
    course_title: 'Lập trình Python',
    total_questions: 10,
    missed_count: 6,
    accuracy_percent: 40,
    last_attempt_at: '2026-12-15T10:00:00Z',
    missed_questions: [
      {
        question_id: 'q-1',
        question_text: 'Điều kiện dừng của hàm đệ quy là gì?',
        selected_answers: ['A'],
        correct_answers: ['B'],
      },
    ],
    ...overrides,
  }
}

describe('StudentWishlist pure helpers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('computes budget summary, filters free/paid/query, and sorts cleanly including empty list', () => {
    expect(calculateWishlistSummary([])).toEqual({
      totalCount: 0,
      freeCount: 0,
      paidCount: 0,
      totalBudget: 0,
    })
    expect(filterAndSortWishlist([])).toEqual([])

    const items: WishlistItem[] = [
      makeWishlistItem({
        id: '1',
        course_id: 'c-react',
        course_title: 'React & TypeScript Thực Chiến',
        course_price: 499_000,
      }),
      makeWishlistItem({
        id: '2',
        course_id: 'c-git',
        course_title: 'Git & GitHub Nhập Môn',
        course_price: 0,
      }),
      makeWishlistItem({
        id: '3',
        course_id: 'c-bi',
        course_title: 'Phân tích dữ liệu BI',
        course_price: 750_000,
      }),
      makeWishlistItem({
        id: '4',
        course_id: 'c-null',
        course_title: 'Algorithm Foundation',
        course_price: null,
      }),
    ]

    expect(calculateWishlistSummary(items)).toEqual({
      totalCount: 4,
      freeCount: 2,
      paidCount: 2,
      totalBudget: 1_249_000,
    })

    expect(filterAndSortWishlist(items, { priceFilter: 'free' }).map((i) => i.course_id)).toEqual([
      'c-git',
      'c-null',
    ])
    expect(filterAndSortWishlist(items, { priceFilter: 'paid' }).map((i) => i.course_id)).toEqual([
      'c-react',
      'c-bi',
    ])
    expect(filterAndSortWishlist(items, { query: 'typescript' }).map((i) => i.course_id)).toEqual([
      'c-react',
    ])

    expect(filterAndSortWishlist(items, { sortBy: 'price-asc' }).map((i) => i.course_id)).toEqual([
      'c-null',
      'c-git',
      'c-react',
      'c-bi',
    ])
    expect(filterAndSortWishlist(items, { sortBy: 'price-desc' }).map((i) => i.course_id)).toEqual([
      'c-bi',
      'c-react',
      'c-null',
      'c-git',
    ])
    expect(filterAndSortWishlist(items, { sortBy: 'title-asc' }).map((i) => i.course_id)).toEqual([
      'c-null',
      'c-git',
      'c-bi',
      'c-react',
    ])
  })

  it('persists personal notes in localStorage safely, handles corrupted JSON, and formats share text', () => {
    expect(readWishlistNotes()).toEqual({})

    saveWishlistNote('c-react', '  Học sau kỳ thi  ')
    saveWishlistNote('c-git', 'Ôn cuối tuần')
    expect(readWishlistNotes()).toEqual({
      'c-react': 'Học sau kỳ thi',
      'c-git': 'Ôn cuối tuần',
    })

    // Empty note removes the entry cleanly
    saveWishlistNote('c-git', '   ')
    expect(readWishlistNotes()).toEqual({
      'c-react': 'Học sau kỳ thi',
    })

    // Corrupted JSON & non-object values do not crash
    localStorage.setItem(WISHLIST_NOTES_STORAGE_KEY, '{corrupted-json')
    expect(readWishlistNotes()).toEqual({})

    localStorage.setItem(WISHLIST_NOTES_STORAGE_KEY, JSON.stringify(['invalid-array']))
    expect(readWishlistNotes()).toEqual({})

    expect(formatWishlistShareText([])).toBe('Danh sách khóa học yêu thích SmartEdu hiện đang trống.')

    const formatted = formatWishlistShareText(
      [
        makeWishlistItem({
          course_id: 'c-react',
          course_title: 'React & TypeScript Thực Chiến',
          course_price: 499_000,
        }),
        makeWishlistItem({
          course_id: 'c-git',
          course_title: 'Git & GitHub Nhập Môn',
          course_price: 0,
        }),
      ],
      { 'c-react': 'Học sau kỳ thi' }
    )

    expect(formatted).toContain('(2 khóa)')
    expect(formatted).toContain('499.000đ')
    expect(formatted).toContain('Miễn phí')
    expect(formatted).toContain('Ghi chú: Học sau kỳ thi')
  })
})

describe('WeaknessRemediationWidget pure helpers', () => {
  it('classifies priority levels, filters items, and formats checklist plan text', () => {
    expect(filterWeaknessesByPriority([])).toEqual([])
    expect(formatRemediationPlanText([])).toBe('Hiện không có lỗ hổng kiến thức nào cần ôn tập.')

    const urgentItem = makeWeakness({
      lesson_id: 'l-1',
      lesson_title: 'Đệ quy nâng cao',
      accuracy_percent: 35,
      missed_count: 6,
      total_questions: 10,
    })
    const reinforceItem = makeWeakness({
      lesson_id: 'l-2',
      lesson_title: 'JOIN & Subquery SQL',
      course_title: 'Cơ sở dữ liệu SQL',
      accuracy_percent: 65,
      missed_count: 3,
      total_questions: 10,
    })
    const monitorItem = makeWeakness({
      lesson_id: 'l-3',
      lesson_title: 'React Hooks',
      course_title: 'Frontend Nâng cao',
      accuracy_percent: 82,
      missed_count: 1,
      total_questions: 10,
      missed_questions: [],
    })

    expect(classifyWeaknessPriority(urgentItem)).toEqual({
      level: 'urgent',
      label: 'Khẩn cấp',
      badgeVariant: 'error',
    })
    expect(classifyWeaknessPriority(reinforceItem)).toEqual({
      level: 'reinforce',
      label: 'Cần củng cố',
      badgeVariant: 'warning',
    })
    expect(classifyWeaknessPriority(monitorItem)).toEqual({
      level: 'monitor',
      label: 'Theo dõi',
      badgeVariant: 'info',
    })

    const all = [urgentItem, reinforceItem, monitorItem]
    expect(filterWeaknessesByPriority(all, 'all')).toHaveLength(3)
    expect(filterWeaknessesByPriority(all, 'urgent').map((w) => w.lesson_id)).toEqual(['l-1'])
    expect(filterWeaknessesByPriority(all, 'reinforce').map((w) => w.lesson_id)).toEqual(['l-2'])
    expect(filterWeaknessesByPriority(all, 'monitor').map((w) => w.lesson_id)).toEqual(['l-3'])

    const planText = formatRemediationPlanText(all)
    expect(planText).toContain('(3 chủ đề)')
    expect(planText).toContain('- [ ] [Khẩn cấp] Đệ quy nâng cao')
    expect(planText).toContain('- [ ] [Cần củng cố] JOIN & Subquery SQL')
    expect(planText).toContain('- [ ] [Theo dõi] React Hooks')
    expect(planText).toContain('Điều kiện dừng của hàm đệ quy là gì?')
  })
})
