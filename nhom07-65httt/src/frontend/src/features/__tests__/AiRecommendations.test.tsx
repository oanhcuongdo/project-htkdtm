import { beforeEach, describe, expect, it } from 'vitest'
import type { Enrollment } from '../../services/api'
import {
  classifyRecommendationFit,
  filterAndSortRecommendations,
  type RecommendationItem,
} from '../student/AiRecommendations'
import {
  PINNED_COURSES_STORAGE_KEY,
  calculateMyCoursesStats,
  filterAndSortEnrollments,
  getPinnedCourseIds,
  savePinnedCourseIds,
  togglePinnedCourseId,
} from '../courses/MyCourses'

function makeRecommendation(
  overrides: Partial<RecommendationItem> = {}
): RecommendationItem {
  return {
    rank: 1,
    course_id: 'course-1',
    title: 'Python cho Phân tích dữ liệu',
    description: 'Làm chủ Pandas, NumPy và trực quan hóa dữ liệu.',
    price: 499_000,
    is_external: false,
    source_name: 'SmartEdu',
    external_url: null,
    level_label: 'Cơ bản',
    match_score: 88,
    scores: { S: 90, G: 85, L: 89 },
    skills_to_gain: ['Python', 'Pandas'],
    reasons: ['Bám sát mục tiêu Data Analyst'],
    model_version: 'M2',
    ...overrides,
  }
}

function makeEnrollment(overrides: Partial<Enrollment> = {}): Enrollment {
  return {
    id: 'enr-1',
    user_id: 'stu-1',
    student_id: 'stu-1',
    course_id: 'c-1',
    progress_percent: 45,
    payment_amount_vnd: 300_000,
    payment_status: 'paid',
    payment_method: 'vnpay',
    payment_id: 'PAY-1',
    status: 'active',
    enrolled_at: '2026-12-01T10:00:00Z',
    completed_at: null,
    course_title: 'React & TypeScript Thực Chiến',
    course_thumbnail: null,
    lecturer_name: 'Nguyễn Văn A',
    ...overrides,
  }
}

describe('AiRecommendations pure helpers', () => {
  it('filters by keyword, minMatchScore, sorts cleanly, and handles empty or partial items', () => {
    expect(filterAndSortRecommendations([])).toEqual([])

    const items: RecommendationItem[] = [
      makeRecommendation({
        rank: 2,
        course_id: 'c-sql',
        title: 'SQL Nâng cao cho BI',
        price: 750_000,
        match_score: 76,
        skills_to_gain: ['SQL', 'ETL'],
      }),
      makeRecommendation({
        rank: 1,
        course_id: 'c-py',
        title: 'Lập trình Python cơ bản',
        description: undefined,
        price: 0,
        match_score: 92,
        skills_to_gain: [],
        reasons: [],
      }),
      makeRecommendation({
        rank: 3,
        course_id: 'c-ml',
        title: 'Machine Learning nhập môn',
        price: 500_000,
        is_external: true,
        source_name: 'Coursera',
        match_score: 61,
        skills_to_gain: ['Scikit-Learn'],
      }),
    ]

    // Keyword search across title, skills, and source_name (case-insensitive)
    expect(filterAndSortRecommendations(items, { query: 'coursera' }).map((i) => i.course_id)).toEqual([
      'c-ml',
    ])
    expect(filterAndSortRecommendations(items, { query: 'etl' }).map((i) => i.course_id)).toEqual([
      'c-sql',
    ])

    // Filter by minimum match score threshold
    expect(
      filterAndSortRecommendations(items, { minMatchScore: 75 }).map((i) => i.course_id)
    ).toEqual(['c-py', 'c-sql'])
    expect(
      filterAndSortRecommendations(items, { minMatchScore: 95 })
    ).toEqual([])

    // Sort by price ascending, title ascending, and default AI rank
    expect(
      filterAndSortRecommendations(items, { sortBy: 'price-asc' }).map((i) => i.course_id)
    ).toEqual(['c-py', 'c-ml', 'c-sql'])
    expect(
      filterAndSortRecommendations(items, { sortBy: 'title-asc' }).map((i) => i.course_id)
    ).toEqual(['c-py', 'c-ml', 'c-sql'])
    expect(
      filterAndSortRecommendations(items, { sortBy: 'default' }).map((i) => i.course_id)
    ).toEqual(['c-py', 'c-sql', 'c-ml'])

    // Handles item with missing optional fields safely
    const sparse = {
      rank: 4,
      course_id: 'c-sparse',
      title: 'Khóa học tối giản',
      price: 100_000,
      is_external: false,
      source_name: 'SmartEdu',
      external_url: null,
      level_label: 'Cơ bản',
      match_score: 70,
      scores: { S: 70, G: 70, L: 70 },
      model_version: 'M1',
    } as unknown as RecommendationItem

    expect(filterAndSortRecommendations([sparse], { query: 'tối giản' })).toHaveLength(1)
  })

  it('classifies AI fit tier accurately and builds safe fallback summaries', () => {
    const high = classifyRecommendationFit({
      match_score: 85,
      reasons: ['Phù hợp với định hướng Backend Engineer'],
    })
    expect(high.tier).toBe('high')
    expect(high.label).toBe('Rất phù hợp')
    expect(high.badgeVariant).toBe('success')
    expect(high.summary).toBe('Phù hợp với định hướng Backend Engineer')

    const medium = classifyRecommendationFit({
      match_score: 70,
      skills_to_gain: ['Docker', 'Kubernetes', 'CI/CD'],
      reasons: [],
    })
    expect(medium.tier).toBe('medium')
    expect(medium.label).toBe('Phù hợp')
    expect(medium.badgeVariant).toBe('primary')
    expect(medium.summary).toContain('Docker, Kubernetes')

    const reference = classifyRecommendationFit({
      match_score: 52,
    })
    expect(reference.tier).toBe('reference')
    expect(reference.label).toBe('Tham khảo')
    expect(reference.badgeVariant).toBe('warning')
    expect(reference.summary.length).toBeGreaterThan(0)
  })
})

describe('MyCourses stats, filtering, and pinned persistence', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('computes personal learning stats accurately including 0-course empty state', () => {
    expect(calculateMyCoursesStats([])).toEqual({
      total: 0,
      all: 0,
      notStarted: 0,
      inProgress: 0,
      completed: 0,
      locked: 0,
      avgProgress: 0,
    })

    const sample: Enrollment[] = [
      makeEnrollment({ id: '1', course_id: 'c1', status: 'active', progress_percent: 0 }),
      makeEnrollment({ id: '2', course_id: 'c2', status: 'active', progress_percent: 50 }),
      makeEnrollment({ id: '3', course_id: 'c3', status: 'completed', progress_percent: 100 }),
      makeEnrollment({ id: '4', course_id: 'c4', status: 'cancelled', progress_percent: 0 }),
    ]

    expect(calculateMyCoursesStats(sample)).toEqual({
      total: 4,
      all: 4,
      notStarted: 1,
      inProgress: 1,
      completed: 1,
      locked: 1,
      avgProgress: 50,
    })
  })

  it('filters by status/keyword and sorts pinned courses ahead of unpinned ones', () => {
    const sample: Enrollment[] = [
      makeEnrollment({
        id: '1',
        course_id: 'c-not-started',
        course_title: 'Nhập môn Git',
        lecturer_name: 'Trần B',
        status: 'active',
        progress_percent: 0,
        enrolled_at: '2026-12-01T10:00:00Z',
      }),
      makeEnrollment({
        id: '2',
        course_id: 'c-progress',
        course_title: 'Python FastAPI',
        lecturer_name: 'Lê C',
        status: 'active',
        progress_percent: 60,
        enrolled_at: '2026-12-05T10:00:00Z',
      }),
      makeEnrollment({
        id: '3',
        course_id: 'c-done',
        course_title: 'SQL Cơ bản',
        lecturer_name: 'Phạm D',
        status: 'completed',
        progress_percent: 100,
        enrolled_at: '2026-12-10T10:00:00Z',
      }),
    ]

    expect(
      filterAndSortEnrollments(sample, { filter: 'in-progress' }).map((e) => e.course_id)
    ).toEqual(['c-progress'])
    expect(
      filterAndSortEnrollments(sample, { filter: 'completed' }).map((e) => e.course_id)
    ).toEqual(['c-done'])
    expect(
      filterAndSortEnrollments(sample, { filter: 'not-started' }).map((e) => e.course_id)
    ).toEqual(['c-not-started'])
    expect(
      filterAndSortEnrollments(sample, { query: 'fastapi' }).map((e) => e.course_id)
    ).toEqual(['c-progress'])

    // Pinned course moves to the very top even when sorting by progress-desc
    expect(
      filterAndSortEnrollments(sample, {
        sortBy: 'progress-desc',
        pinnedIds: ['c-not-started'],
      }).map((e) => e.course_id)
    ).toEqual(['c-not-started', 'c-done', 'c-progress'])
  })

  it('saves, reads, toggles pinned course IDs and survives corrupted JSON safely', () => {
    expect(getPinnedCourseIds()).toEqual([])

    const saved = savePinnedCourseIds(['c1', 'c2', 'c1', '  '])
    expect(saved).toEqual(['c1', 'c2'])
    expect(getPinnedCourseIds()).toEqual(['c1', 'c2'])

    const afterAdd = togglePinnedCourseId('c3')
    expect(afterAdd).toEqual(['c3', 'c1', 'c2'])
    expect(getPinnedCourseIds()).toEqual(['c3', 'c1', 'c2'])

    const afterRemove = togglePinnedCourseId('c1')
    expect(afterRemove).toEqual(['c3', 'c2'])
    expect(getPinnedCourseIds()).toEqual(['c3', 'c2'])

    localStorage.setItem(PINNED_COURSES_STORAGE_KEY, '{corrupted-json-payload')
    expect(getPinnedCourseIds()).toEqual([])

    localStorage.setItem(PINNED_COURSES_STORAGE_KEY, JSON.stringify({ invalid: true }))
    expect(getPinnedCourseIds()).toEqual([])
  })
})
