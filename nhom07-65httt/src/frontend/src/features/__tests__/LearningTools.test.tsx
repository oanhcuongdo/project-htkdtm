import { beforeEach, describe, expect, it } from 'vitest'
import type { CourseMaterial, Lesson, Note } from '../../services/api'
import {
  clearNoteDraft,
  countNoteStats,
  filterNotesByQuery,
  formatNotesToMarkdown,
  getNoteDraftStorageKey,
  readNoteDraft,
  saveNoteDraft,
} from '../courses/learning/NotesPanel'
import {
  calculateSectionProgress,
  filterCurriculumSections,
} from '../courses/learning/CurriculumSidebar'
import type { LearningItem, LearningSection } from '../courses/learning/types'

function makeNote(overrides: Partial<Note> = {}): Note {
  return {
    id: 'n-1',
    user_id: 'u-1',
    course_id: 'c-1',
    lesson_id: 'l-1',
    content: 'Ghi chú quan trọng về React Hooks',
    created_at: '2026-12-16T09:00:00Z',
    updated_at: '2026-12-16T09:30:00Z',
    ...overrides,
  }
}

function makeLesson(id: string, title: string, sectionId = 'sec-1'): LearningItem {
  const lesson: Lesson = {
    id,
    section_id: sectionId,
    title,
    description: null,
    type: 'VIDEO',
    video_url: null,
    video_duration: null,
    content: null,
    order_index: 0,
    is_preview: false,
    is_active: true,
    has_quiz: false,
    has_assignment: false,
    attachment_count: 0,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  }
  return {
    kind: 'lesson',
    id,
    sectionId,
    title,
    description: null,
    lesson,
  }
}

function makeMaterial(id: string, title: string): LearningItem {
  const material: CourseMaterial = {
    id,
    file_name: `${title}.pdf`,
    title,
    material_type: 'pdf',
    file_type: 'application/pdf',
    file_url: null,
    external_url: null,
    file_size: 1024,
    status: 'READY',
    is_indexed: true,
    file_metadata: null,
    course_id: 'c-1',
    lecturer_id: 'lec-1',
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
  }
  return {
    kind: 'material',
    id,
    sectionId: 'materials',
    title,
    description: null,
    material,
  }
}

describe('NotesPanel pure helpers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('saves, restores, and clears note drafts in localStorage safely including corrupted JSON', () => {
    expect(readNoteDraft('c-1', 'l-1')).toBe('')

    saveNoteDraft('c-1', 'Tóm tắt useEffect cleanup', 'l-1')
    expect(readNoteDraft('c-1', 'l-1')).toBe('Tóm tắt useEffect cleanup')
    expect(readNoteDraft('c-1', 'l-2')).toBe('')

    // Saving whitespace-only content removes draft
    saveNoteDraft('c-1', '   ', 'l-1')
    expect(readNoteDraft('c-1', 'l-1')).toBe('')

    // Explicit clear removes draft
    saveNoteDraft('c-1', 'Nháp tạm thời', 'l-1')
    expect(readNoteDraft('c-1', 'l-1')).toBe('Nháp tạm thời')
    clearNoteDraft('c-1', 'l-1')
    expect(readNoteDraft('c-1', 'l-1')).toBe('')

    // Corrupted JSON never throws and returns empty string
    localStorage.setItem(getNoteDraftStorageKey('c-1', 'l-1'), '{corrupted-json-payload')
    expect(readNoteDraft('c-1', 'l-1')).toBe('')

    // Word and char counting helper
    expect(countNoteStats('')).toEqual({ words: 0, chars: 0 })
    expect(countNoteStats('   ')).toEqual({ words: 0, chars: 3 })
    expect(countNoteStats('Học tốt SmartEdu')).toEqual({ words: 3, chars: 16 })
  })

  it('filters notes by keyword and formats notes cleanly to Markdown', () => {
    expect(filterNotesByQuery([], 'react')).toEqual([])
    expect(formatNotesToMarkdown([], 'Bài 1')).toBe('# Bài 1\n\n_Chưa có ghi chú nào._')

    const notes: Note[] = [
      makeNote({ id: 'n-1', content: 'Ôn lại SQL Join và Index' }),
      makeNote({ id: 'n-2', content: 'Hiểu rõ Virtual DOM trong React' }),
    ]

    expect(filterNotesByQuery(notes, '')).toHaveLength(2)
    expect(filterNotesByQuery(notes, 'sql').map((n) => n.id)).toEqual(['n-1'])
    expect(filterNotesByQuery(notes, 'python')).toEqual([])

    const md = formatNotesToMarkdown(notes, 'Tổng hợp chương 1')
    expect(md).toContain('# Tổng hợp chương 1')
    expect(md).toContain('## Ghi chú 1')
    expect(md).toContain('Ôn lại SQL Join và Index')
    expect(md).toContain('## Ghi chú 2')
    expect(md).toContain('Hiểu rõ Virtual DOM trong React')
  })
})

describe('CurriculumSidebar pure helpers', () => {
  it('calculates section progress accurately including 0-item sections', () => {
    const emptySection: LearningSection = {
      id: 'sec-empty',
      title: 'Chương trống',
      description: null,
      items: [],
    }
    expect(calculateSectionProgress(emptySection, new Set(), new Set())).toEqual({
      completed: 0,
      total: 0,
      percent: 0,
    })

    const section: LearningSection = {
      id: 'sec-1',
      title: 'Nền tảng Web',
      description: null,
      items: [
        makeLesson('l-1', 'HTML Cơ bản'),
        makeLesson('l-2', 'CSS Grid & Flexbox'),
        makeMaterial('m-1', 'Tài liệu tham khảo CSS'),
      ],
    }

    expect(
      calculateSectionProgress(section, new Set(['l-1']), new Set(['m-1']))
    ).toEqual({
      completed: 2,
      total: 3,
      percent: 67,
    })

    expect(
      calculateSectionProgress(section, new Set(['l-1', 'l-2']), new Set(['m-1']))
    ).toEqual({
      completed: 3,
      total: 3,
      percent: 100,
    })
  })

  it('filters curriculum sections by keyword, status (incomplete/completed), and combined criteria', () => {
    const sections: LearningSection[] = [
      {
        id: 'sec-1',
        title: 'Chương 1: Python Cơ bản',
        description: null,
        items: [
          makeLesson('l-1', 'Biến và kiểu dữ liệu', 'sec-1'),
          makeLesson('l-2', 'Vòng lặp For & While', 'sec-1'),
        ],
      },
      {
        id: 'sec-2',
        title: 'Chương 2: Học liệu bổ trợ',
        description: null,
        items: [
          makeLesson('l-3', 'Hàm nâng cao', 'sec-2'),
          makeMaterial('m-1', 'Slide Python OOP'),
        ],
      },
    ]

    const completedLessons = new Set(['l-1'])
    const completedMaterials = new Set(['m-1'])

    // Status = incomplete returns only unfinished lessons/materials
    const incomplete = filterCurriculumSections(sections, {
      status: 'incomplete',
      completedLessons,
      completedMaterials,
    })
    expect(incomplete.map((s) => s.id)).toEqual(['sec-1', 'sec-2'])
    expect(incomplete[0].items.map((i) => i.id)).toEqual(['l-2'])
    expect(incomplete[1].items.map((i) => i.id)).toEqual(['l-3'])

    // Status = completed returns only completed items
    const completed = filterCurriculumSections(sections, {
      status: 'completed',
      completedLessons,
      completedMaterials,
    })
    expect(completed.map((s) => s.id)).toEqual(['sec-1', 'sec-2'])
    expect(completed[0].items.map((i) => i.id)).toEqual(['l-1'])
    expect(completed[1].items.map((i) => i.id)).toEqual(['m-1'])

    // Keyword search matches item title across sections
    const queryOnly = filterCurriculumSections(sections, {
      query: 'vòng lặp',
      status: 'all',
      completedLessons,
      completedMaterials,
    })
    expect(queryOnly).toHaveLength(1)
    expect(queryOnly[0].items.map((i) => i.id)).toEqual(['l-2'])

    // Combined keyword + incomplete filter excludes completed items matching section title
    const combined = filterCurriculumSections(sections, {
      query: 'Python',
      status: 'incomplete',
      completedLessons,
      completedMaterials,
    })
    expect(combined).toHaveLength(1)
    expect(combined[0].items.map((i) => i.id)).toEqual(['l-2'])
  })
})
