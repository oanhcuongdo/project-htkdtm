import { describe, it, expect, beforeEach } from 'vitest'
import {
  clearIntakeDraft,
  evaluateIntakeProgress,
  getIntakeDraftStorageKey,
  readIntakeDraft,
  saveIntakeDraft,
} from '../student/IntakeTest'
import {
  calculateRoadmapProgress,
  filterRoadmapSteps,
  formatRoadmapSummaryText,
  type RoadmapStep,
} from '../student/SkillRoadmap'

describe('IntakeTest Draft & Progress Helpers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('saves, restores, and clears intake draft answers in localStorage', () => {
    const userKey = 'student@smartedu.vn'
    const draft = { '1': 0, '3': 2, '5': 1 }

    saveIntakeDraft(userKey, draft)
    expect(localStorage.getItem(getIntakeDraftStorageKey(userKey))).not.toBeNull()

    expect(readIntakeDraft(userKey)).toEqual(draft)

    clearIntakeDraft(userKey)
    expect(readIntakeDraft(userKey)).toBeNull()
  })

  it('handles corrupted JSON in localStorage safely without crashing', () => {
    const userKey = 'corrupt-user'
    localStorage.setItem(getIntakeDraftStorageKey(userKey), '{bad-json')

    expect(() => readIntakeDraft(userKey)).not.toThrow()
    expect(readIntakeDraft(userKey)).toBeNull()

    saveIntakeDraft(userKey, { q1: 1 })
    expect(readIntakeDraft(userKey)).toEqual({ q1: 1 })

    saveIntakeDraft(userKey, {})
    expect(readIntakeDraft(userKey)).toBeNull()
  })

  it('evaluates unanswered, partially answered, and completed intake progress accurately', () => {
    const questionIds = ['q1', 'q2', 'q3', 'q4', 'q5']

    const notStarted = evaluateIntakeProgress(questionIds, {})
    expect(notStarted).toEqual({
      totalQuestions: 5,
      answeredCount: 0,
      unansweredIndices: [0, 1, 2, 3, 4],
      unansweredIds: ['q1', 'q2', 'q3', 'q4', 'q5'],
      completionPercent: 0,
      isComplete: false,
    })

    const partial = evaluateIntakeProgress(questionIds, { q1: 0, q4: 2 })
    expect(partial).toEqual({
      totalQuestions: 5,
      answeredCount: 2,
      unansweredIndices: [1, 2, 4],
      unansweredIds: ['q2', 'q3', 'q5'],
      completionPercent: 40,
      isComplete: false,
    })

    const completed = evaluateIntakeProgress(questionIds, {
      q1: 1,
      q2: 2,
      q3: 3,
      q4: 0,
      q5: 1,
    })
    expect(completed).toEqual({
      totalQuestions: 5,
      answeredCount: 5,
      unansweredIndices: [],
      unansweredIds: [],
      completionPercent: 100,
      isComplete: true,
    })

    expect(evaluateIntakeProgress([], {})).toEqual({
      totalQuestions: 0,
      answeredCount: 0,
      unansweredIndices: [],
      unansweredIds: [],
      completionPercent: 0,
      isComplete: false,
    })
  })
})

const MOCK_ROADMAP_STEPS: RoadmapStep[] = [
  {
    id: 'step-1',
    order: 1,
    skill_name: 'Tư duy lập trình Python',
    status: 'achieved',
    description: 'Nền tảng cú pháp Python và cấu trúc dữ liệu.',
    prerequisites: [],
    estimated_hours: 6,
    courses: [
      {
        course_id: 'c-1',
        title: 'Python Cơ Bản cho Người Mới',
        level_label: 'Cơ bản',
        duration_hours: 6,
        is_external: false,
        external_url: null,
        source_name: 'SmartEdu',
        price: 0,
      },
    ],
  },
  {
    id: 'step-2',
    order: 2,
    skill_name: 'SQL & Cơ sở dữ liệu',
    status: 'prerequisite',
    description: 'Truy vấn, tổng hợp và chuẩn hóa dữ liệu.',
    prerequisites: ['Tư duy lập trình Python'],
    estimated_hours: 10,
    courses: [
      {
        course_id: 'c-2',
        title: 'SQL Thực Chiến Data Analytics',
        level_label: 'Trung cấp',
        duration_hours: 10,
        is_external: false,
        external_url: null,
        source_name: 'SmartEdu',
        price: 299000,
      },
    ],
  },
  {
    id: 'step-3',
    order: 3,
    skill_name: 'Machine Learning Ứng Dụng',
    status: 'target',
    description: 'Xây dựng và đánh giá mô hình dự báo.',
    prerequisites: ['SQL & Cơ sở dữ liệu'],
    estimated_hours: 14,
    courses: [],
  },
]

describe('SkillRoadmap Progress, Filter & Summary Helpers', () => {
  it('calculates roadmap progress and handles empty roadmap safely', () => {
    expect(calculateRoadmapProgress(MOCK_ROADMAP_STEPS)).toEqual({
      totalSteps: 3,
      achievedCount: 1,
      remainingCount: 2,
      prereqCount: 1,
      targetCount: 1,
      totalHours: 30,
      percent: 33,
    })

    expect(calculateRoadmapProgress([])).toEqual({
      totalSteps: 0,
      achievedCount: 0,
      remainingCount: 0,
      prereqCount: 0,
      targetCount: 0,
      totalHours: 0,
      percent: 0,
    })
  })

  it('filters roadmap steps by status and keyword across skills and courses', () => {
    expect(filterRoadmapSteps(MOCK_ROADMAP_STEPS, 'all')).toHaveLength(3)

    const todoSteps = filterRoadmapSteps(MOCK_ROADMAP_STEPS, 'todo')
    expect(todoSteps.map((s) => s.id)).toEqual(['step-2', 'step-3'])

    const achievedSteps = filterRoadmapSteps(MOCK_ROADMAP_STEPS, 'achieved')
    expect(achievedSteps.map((s) => s.id)).toEqual(['step-1'])

    const byCourseKeyword = filterRoadmapSteps(MOCK_ROADMAP_STEPS, 'all', 'Data Analytics')
    expect(byCourseKeyword.map((s) => s.id)).toEqual(['step-2'])

    const bySkillAndStatus = filterRoadmapSteps(MOCK_ROADMAP_STEPS, 'todo', 'Machine Learning')
    expect(bySkillAndStatus.map((s) => s.id)).toEqual(['step-3'])
  })

  it('formats roadmap summary text for both populated and empty roadmaps', () => {
    const summary = formatRoadmapSummaryText('Kỹ sư Dữ liệu', MOCK_ROADMAP_STEPS)
    expect(summary).toContain('Kỹ sư Dữ liệu')
    expect(summary).toContain('1/3 chặng đạt mục tiêu (33%)')
    expect(summary).toContain('Tư duy lập trình Python')
    expect(summary).toContain('SQL Thực Chiến Data Analytics')
    expect(summary).toContain('Machine Learning Ứng Dụng')

    const emptySummary = formatRoadmapSummaryText('AI Engineer', [])
    expect(emptySummary).toContain('AI Engineer')
    expect(emptySummary).toContain('Chưa có chặng kỹ năng nào')
  })
})
