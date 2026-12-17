import { describe, it, expect, beforeEach } from 'vitest'
import {
  clearQuizDraft,
  getQuizDraftKey,
  readQuizDraft,
  saveQuizDraft,
  summarizeQuizResult,
} from '../courses/LessonQuizModal'
import {
  calculateCourseProgress,
  getLastLessonStorageKey,
  readLastViewedLesson,
  resolveInitialLearningItemKey,
  saveLastViewedLesson,
} from '../courses/CourseLearning'

describe('LessonQuizModal Draft & Result Summary', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('saves, restores, and clears quiz draft answers in localStorage', () => {
    const lessonId = 'lesson-101'
    const quizId = 'quiz-202'
    const draftAnswers = {
      q1: ['ans-a'],
      q2: ['ans-b', 'ans-c'],
    }

    saveQuizDraft(lessonId, quizId, draftAnswers)
    expect(localStorage.getItem(getQuizDraftKey(lessonId, quizId))).not.toBeNull()

    const restored = readQuizDraft(lessonId, quizId)
    expect(restored).toEqual(draftAnswers)

    clearQuizDraft(lessonId, quizId)
    expect(readQuizDraft(lessonId, quizId)).toBeNull()
  })

  it('handles corrupted JSON in localStorage without crashing and clears empty drafts', () => {
    const lessonId = 'lesson-corrupt'
    const quizId = 'quiz-corrupt'
    localStorage.setItem(getQuizDraftKey(lessonId, quizId), '{invalid-json')

    expect(() => readQuizDraft(lessonId, quizId)).not.toThrow()
    expect(readQuizDraft(lessonId, quizId)).toBeNull()

    saveQuizDraft(lessonId, quizId, { q1: ['a1'] })
    expect(readQuizDraft(lessonId, quizId)).toEqual({ q1: ['a1'] })

    saveQuizDraft(lessonId, quizId, {})
    expect(readQuizDraft(lessonId, quizId)).toBeNull()
  })

  it('summarizes passing quiz result accurately when score is high', () => {
    const summary = summarizeQuizResult({
      totalQuestions: 5,
      score: 80,
      passingScore: 70,
      passed: true,
      answersDetail: [
        { is_correct: true, selected_answers: ['a'] },
        { is_correct: true, selected_answers: ['b'] },
        { is_correct: true, selected_answers: ['c'] },
        { is_correct: true, selected_answers: ['d'] },
        { is_correct: false, selected_answers: ['a'] },
      ],
    })

    expect(summary).toEqual({
      totalQuestions: 5,
      correctCount: 4,
      wrongCount: 1,
      unansweredCount: 0,
      accuracyPercent: 80,
      passed: true,
      statusLabel: 'Đạt',
    })
  })

  it('summarizes failing quiz result accurately when score is low', () => {
    const summary = summarizeQuizResult({
      totalQuestions: 4,
      score: 25,
      passingScore: 70,
      passed: false,
      answersDetail: [
        { is_correct: true, selected_answers: ['a'] },
        { is_correct: false, selected_answers: ['b'] },
        { is_correct: false, selected_answers: ['c'] },
        { is_correct: false, selected_answers: ['d'] },
      ],
    })

    expect(summary).toEqual({
      totalQuestions: 4,
      correctCount: 1,
      wrongCount: 3,
      unansweredCount: 0,
      accuracyPercent: 25,
      passed: false,
      statusLabel: 'Cần ôn lại',
    })
  })

  it('counts unanswered questions and handles zero-question edge case safely', () => {
    const withUnanswered = summarizeQuizResult({
      totalQuestions: 5,
      score: 40,
      passingScore: 70,
      answersDetail: [
        { is_correct: true, selected_answers: ['a'] },
        { is_correct: true, selected_answers: ['b'] },
        { is_correct: false, selected_answers: [] },
        { is_correct: false, selected_answers: ['d'] },
      ],
    })

    expect(withUnanswered).toEqual({
      totalQuestions: 5,
      correctCount: 2,
      wrongCount: 1,
      unansweredCount: 2,
      accuracyPercent: 40,
      passed: false,
      statusLabel: 'Cần ôn lại',
    })

    const emptyQuiz = summarizeQuizResult({
      totalQuestions: 0,
      answersDetail: [],
      score: 0,
      passingScore: 70,
    })

    expect(emptyQuiz).toEqual({
      totalQuestions: 0,
      correctCount: 0,
      wrongCount: 0,
      unansweredCount: 0,
      accuracyPercent: 0,
      passed: false,
      statusLabel: 'Cần ôn lại',
    })
  })
})

describe('CourseLearning Resume & Progress Helpers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('saves, reads, and safely resolves last viewed lesson key', () => {
    const courseId = 'course-abc'
    const availableKeys = ['lesson:l1', 'lesson:l2', 'material:m1']

    saveLastViewedLesson(courseId, 'lesson:l2')
    expect(localStorage.getItem(getLastLessonStorageKey(courseId))).toBe('lesson:l2')
    expect(readLastViewedLesson(courseId)).toBe('lesson:l2')

    // Restores saved lesson when no URL override is provided
    expect(resolveInitialLearningItemKey(availableKeys, { lastViewedKey: readLastViewedLesson(courseId) })).toBe(
      'lesson:l2'
    )

    // Prioritizes explicit URL query param over saved lesson
    expect(
      resolveInitialLearningItemKey(availableKeys, {
        itemFromParams: 'material:m1',
        lastViewedKey: 'lesson:l2',
      })
    ).toBe('material:m1')

    // Falls back safely to first item if saved lesson no longer exists in curriculum
    expect(
      resolveInitialLearningItemKey(availableKeys, {
        lastViewedKey: 'lesson:deleted-id',
      })
    ).toBe('lesson:l1')

    // Returns null when curriculum has no items
    expect(resolveInitialLearningItemKey([], { lastViewedKey: 'lesson:l2' })).toBeNull()
  })

  it('calculates course progress percentage accurately including 0-lesson edge case', () => {
    expect(calculateCourseProgress(3, 8)).toEqual({
      completedCount: 3,
      totalCount: 8,
      percent: 38,
    })

    expect(calculateCourseProgress(10, 8)).toEqual({
      completedCount: 8,
      totalCount: 8,
      percent: 100,
    })

    expect(calculateCourseProgress(-2, 5)).toEqual({
      completedCount: 0,
      totalCount: 5,
      percent: 0,
    })

    expect(calculateCourseProgress(0, 0)).toEqual({
      completedCount: 0,
      totalCount: 0,
      percent: 0,
    })

    expect(calculateCourseProgress(4, 0)).toEqual({
      completedCount: 0,
      totalCount: 0,
      percent: 0,
    })
  })
})
