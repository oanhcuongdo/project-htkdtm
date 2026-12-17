import { beforeEach, describe, expect, it } from 'vitest'
import {
  duplicateQuizQuestion,
  formatQuizStructureSummary,
  summarizeQuizQuestions,
  validateQuizBeforeSave,
  type QuizQuestionLike,
} from '../lecturer/QuizBuilder'
import {
  clearAssignmentDraft,
  countAssignmentTextStats,
  getAssignmentDraftStorageKey,
  readAssignmentDraft,
  saveAssignmentDraft,
  validateAssignmentData,
} from '../lecturer/AssignmentBuilder'

function makeQuestion(overrides: Partial<QuizQuestionLike> = {}): QuizQuestionLike {
  return {
    id: 'q-1',
    question_text: 'React sử dụng Virtual DOM để làm gì?',
    type: 'SINGLE_CHOICE',
    points: 2,
    explanation: 'Giúp tối ưu hóa việc cập nhật DOM thực.',
    answers: [
      { id: 'a-1', answer_text: 'Tối ưu render giao diện', is_correct: true },
      { id: 'a-2', answer_text: 'Thay thế hoàn toàn HTTP', is_correct: false },
    ],
    ...overrides,
  }
}

describe('QuizBuilder pure helpers', () => {
  it('1) summarizes quiz stats, validates edge cases, and clones questions without shared references', () => {
    expect(summarizeQuizQuestions([])).toEqual({
      totalQuestions: 0,
      totalPoints: 0,
      validCount: 0,
      incompleteCount: 0,
    })

    const validQ = makeQuestion({ id: 'q-1', points: 2 })
    const noCorrectQ = makeQuestion({
      id: 'q-2',
      question_text: 'Câu chưa chọn đáp án đúng',
      points: 3,
      answers: [
        { answer_text: 'Đáp án A', is_correct: false },
        { answer_text: 'Đáp án B', is_correct: false },
      ],
    })
    const emptyAnswerQ = makeQuestion({
      id: 'q-3',
      question_text: 'Câu có đáp án rỗng',
      points: 1,
      answers: [
        { answer_text: 'Đáp án A', is_correct: true },
        { answer_text: '   ', is_correct: false },
      ],
    })

    expect(summarizeQuizQuestions([validQ, noCorrectQ, emptyAnswerQ])).toEqual({
      totalQuestions: 3,
      totalPoints: 6,
      validCount: 1,
      incompleteCount: 2,
    })

    // Empty title and empty questions fail validation
    const emptyQuizValidation = validateQuizBeforeSave('   ', [])
    expect(emptyQuizValidation.isValid).toBe(false)
    expect(emptyQuizValidation.errors.length).toBeGreaterThanOrEqual(2)

    // Quiz with incomplete question fails with specific errors
    const partialValidation = validateQuizBeforeSave('Kiểm tra React', [validQ, noCorrectQ])
    expect(partialValidation.isValid).toBe(false)
    expect(partialValidation.errors.some((e) => e.includes('Câu 2'))).toBe(true)

    // Valid quiz passes cleanly
    expect(validateQuizBeforeSave('Kiểm tra React', [validQ])).toEqual({
      isValid: true,
      errors: [],
    })

    // Deep duplication generates a new ID and detaches answer references
    const cloned = duplicateQuizQuestion(validQ)
    expect(cloned.id).not.toBe(validQ.id)
    expect(cloned.question_text).toBe('React sử dụng Virtual DOM để làm gì? (Bản sao)')
    expect(cloned.answers).not.toBe(validQ.answers)
    cloned.answers[0].answer_text = 'Đã chỉnh sửa bản sao'
    cloned.answers[0].is_correct = false
    expect(validQ.answers?.[0].answer_text).toBe('Tối ưu render giao diện')
    expect(validQ.answers?.[0].is_correct).toBe(true)
  })

  it('2) formats quiz structure summary cleanly in text and json modes', () => {
    const emptyText = formatQuizStructureSummary('Đề rỗng', [], 'text')
    expect(emptyText).toContain('Đề trắc nghiệm: Đề rỗng')
    expect(emptyText).toContain('Chưa có câu hỏi nào.')

    const q1 = makeQuestion({
      question_text: 'SQL JOIN nào trả về bản ghi khớp ở cả 2 bảng?',
      points: 5,
      answers: [
        { answer_text: 'INNER JOIN', is_correct: true },
        { answer_text: 'CROSS JOIN', is_correct: false },
      ],
    })

    const textOut = formatQuizStructureSummary('Kiểm tra SQL', [q1], 'text')
    expect(textOut).toContain('Kiểm tra SQL')
    expect(textOut).toContain('Tổng số câu: 1 | Tổng điểm: 5')
    expect(textOut).toContain('[x] INNER JOIN')
    expect(textOut).toContain('[ ] CROSS JOIN')

    const jsonOut = JSON.parse(formatQuizStructureSummary('Kiểm tra SQL', [q1], 'json')) as {
      title: string
      summary: { totalQuestions: number; totalPoints: number }
      questions: Array<{ order: number; question_text: string }>
    }
    expect(jsonOut.title).toBe('Kiểm tra SQL')
    expect(jsonOut.summary.totalQuestions).toBe(1)
    expect(jsonOut.summary.totalPoints).toBe(5)
    expect(jsonOut.questions[0].order).toBe(1)
  })
})

describe('AssignmentBuilder pure helpers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('3) validates score scale & deadline rules and handles localStorage drafts safely', () => {
    const fixedNow = new Date('2026-12-16T12:00:00Z')

    // Missing title, short instructions, invalid score, and past deadline
    const invalid = validateAssignmentData(
      {
        title: '   ',
        instructions: 'Ngắn',
        maxScore: 0,
        deadline: '2026-12-15T10:00:00Z',
      },
      fixedNow
    )
    expect(invalid.isValid).toBe(false)
    expect(invalid.errors).toHaveLength(4)

    // Invalid date format
    const badDate = validateAssignmentData(
      {
        title: 'Bài tập lớn chương 2',
        instructions: 'Hoàn thành phân tích ERD chi tiết.',
        maxScore: 100,
        deadline: 'not-a-valid-date',
      },
      fixedNow
    )
    expect(badDate.isValid).toBe(false)

    // Valid assignment with future deadline
    const valid = validateAssignmentData(
      {
        title: 'Bài tập lớn chương 2',
        instructions: 'Hoàn thành thiết kế CSDL và nộp báo cáo PDF.',
        maxScore: 100,
        deadline: '2026-12-25T23:59:00Z',
      },
      fixedNow
    )
    expect(valid).toEqual({ isValid: true, errors: [] })

    // Text stats
    expect(countAssignmentTextStats('')).toEqual({ words: 0, chars: 0 })
    expect(countAssignmentTextStats('Viết báo cáo chi tiết')).toEqual({ words: 5, chars: 21 })

    // LocalStorage draft save / read / clear
    expect(readAssignmentDraft('lesson-99')).toBeNull()

    saveAssignmentDraft('lesson-99', {
      title: 'Nháp bài tập SQL',
      description: 'Thực hành truy vấn',
      instructions: 'Viết 5 câu lệnh JOIN',
      deadline: '2026-12-30T12:00',
      maxScore: 10,
      allowResubmit: true,
      maxResubmits: 2,
    })

    const restored = readAssignmentDraft('lesson-99')
    expect(restored).not.toBeNull()
    expect(restored?.title).toBe('Nháp bài tập SQL')
    expect(restored?.maxScore).toBe(10)
    expect(restored?.allowResubmit).toBe(true)

    clearAssignmentDraft('lesson-99')
    expect(readAssignmentDraft('lesson-99')).toBeNull()

    // Corrupted JSON never throws and returns null
    localStorage.setItem(getAssignmentDraftStorageKey('lesson-99'), '{broken-json')
    expect(readAssignmentDraft('lesson-99')).toBeNull()
  })
})
