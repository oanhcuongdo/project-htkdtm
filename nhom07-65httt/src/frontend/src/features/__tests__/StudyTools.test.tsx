import { beforeEach, describe, expect, it } from 'vitest'
import {
  ESSAY_DRAFT_STORAGE_KEY,
  calculateEssayStats,
  clearEssayDraft,
  evaluateEssayReadiness,
  formatGradingReportText,
  readEssayDraft,
  saveEssayDraft,
} from '../study/EssayGrading'
import {
  exportMindmapToMarkdown,
  parseMindmapNodes,
  searchMindmapNodes,
} from '../study/InteractiveMindmap'

describe('EssayGrading pure helpers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('1) calculates word/char/paragraph/reading-time stats and evaluates essay readiness accurately', () => {
    expect(calculateEssayStats('')).toEqual({
      words: 0,
      chars: 0,
      paragraphs: 0,
      readingTimeMinutes: 0,
    })

    expect(calculateEssayStats('   \n\n   ')).toEqual({
      words: 0,
      chars: 8,
      paragraphs: 0,
      readingTimeMinutes: 0,
    })

    const paragraph1 = Array.from({ length: 30 }, (_, i) => `word${i + 1}`).join(' ')
    const paragraph2 = Array.from({ length: 25 }, (_, i) => `term${i + 1}`).join(' ')
    const fullEssay = `${paragraph1}\n\n${paragraph2}`

    const stats = calculateEssayStats(fullEssay, 200)
    expect(stats.words).toBe(55)
    expect(stats.paragraphs).toBe(2)
    expect(stats.chars).toBe(fullEssay.length)
    expect(stats.readingTimeMinutes).toBe(1)

    expect(evaluateEssayReadiness('').level).toBe('empty')
    expect(evaluateEssayReadiness('Quá ngắn để chấm').level).toBe('too_short')
    expect(evaluateEssayReadiness(`${paragraph1} ${paragraph2}`).level).toBe('needs_structure')

    const ready = evaluateEssayReadiness(fullEssay)
    expect(ready).toEqual({
      level: 'ready',
      isReady: true,
      label: 'Sẵn sàng nộp chấm',
      badgeVariant: 'success',
      warnings: [],
    })
  })

  it('2) manages essay drafts in localStorage safely including corrupted JSON and formats grading report', () => {
    expect(readEssayDraft()).toBeNull()

    saveEssayDraft({
      selectedDoc: 'doc-123',
      essay: 'Trí tuệ nhân tạo đang thay đổi giáo dục hiện đại.',
    })

    const restored = readEssayDraft()
    expect(restored).not.toBeNull()
    expect(restored?.selectedDoc).toBe('doc-123')
    expect(restored?.essay).toContain('Trí tuệ nhân tạo')

    clearEssayDraft()
    expect(readEssayDraft()).toBeNull()

    // Corrupted JSON never throws and safely returns null
    localStorage.setItem(ESSAY_DRAFT_STORAGE_KEY, '{corrupted-json')
    expect(readEssayDraft()).toBeNull()

    expect(formatGradingReportText(null)).toBe('Chưa có kết quả chấm điểm bài luận.')

    const report = formatGradingReportText(
      {
        score: 8.5,
        feedback: 'Lập luận chặt chẽ, dẫn chứng bám sát giáo trình.',
        comparisons: [
          {
            student_point: 'Nêu đúng khái niệm Học sâu.',
            source_match: 'Chương 3: Deep Learning cơ bản.',
            similarity: 0.9,
            assessment: 'Chính xác',
          },
        ],
      },
      'Giao_trinh_AI.pdf'
    )

    expect(report).toContain('Giao_trinh_AI.pdf')
    expect(report).toContain('8.5/10')
    expect(report).toContain('Lập luận chặt chẽ')
    expect(report).toContain('[Chính xác · 90%]')
  })
})

describe('InteractiveMindmap pure helpers', () => {
  it('3) searches nodes recursively and exports clean Markdown outlines for empty and multi-level mindmaps', () => {
    expect(parseMindmapNodes('')).toEqual([])
    expect(searchMindmapNodes('', 'react')).toEqual([])
    expect(exportMindmapToMarkdown('', 'Ôn tập')).toBe(
      '# Ôn tập\n\n_Chưa có nội dung sơ đồ tư duy._'
    )

    const sourceMarkdown = [
      '# Kiến trúc Web Hiện Đại',
      '## Frontend',
      '- **React** Server Components',
      '  - State với `Zustand`',
      '## Backend API',
      '- FastAPI & PostgreSQL',
    ].join('\n')

    const tree = parseMindmapNodes(sourceMarkdown)
    expect(tree).toHaveLength(1)
    expect(tree[0].label).toBe('Kiến trúc Web Hiện Đại')
    expect(tree[0].children).toHaveLength(2)
    expect(tree[0].children[0].children[0].children[0].label).toBe('State với Zustand')

    // Empty query returns []
    expect(searchMindmapNodes(tree, '   ')).toEqual([])

    // Matches root/branch/nested leaf case-insensitively
    expect(searchMindmapNodes(tree, 'react').map((n) => n.label)).toEqual([
      'React Server Components',
    ])
    expect(searchMindmapNodes(tree, 'zustand').map((n) => n.label)).toEqual([
      'State với Zustand',
    ])

    const exported = exportMindmapToMarkdown(tree)
    expect(exported).toContain('# Kiến trúc Web Hiện Đại')
    expect(exported).toContain('## Frontend')
    expect(exported).toContain('- React Server Components')
    expect(exported).toContain('  - State với Zustand')
    expect(exported).toContain('## Backend API')
    expect(exported).toContain('- FastAPI & PostgreSQL')
  })
})
