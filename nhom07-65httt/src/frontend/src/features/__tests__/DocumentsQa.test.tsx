import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { DocumentItem } from '../../types'
import { formatFileSize, validateUploadFile } from '../documents/UploadModal'
import {
  MAX_RECENT_DOCUMENTS,
  RECENT_DOCS_STORAGE_KEY,
  filterAndSortDocuments,
  readRecentDocumentIds,
  recordRecentDocumentId,
} from '../documents/DocumentHub'

function makeDocument(overrides: Partial<DocumentItem> = {}): DocumentItem {
  return {
    id: 'doc-1',
    name: 'Giao_trinh_AI.pdf',
    type: 'pdf',
    status: 'ready',
    size: '2.5 MB',
    ...overrides,
  }
}

describe('UploadModal pure helpers', () => {
  it('formats byte sizes cleanly including zero and negative values', () => {
    expect(formatFileSize(-10)).toBe('0 B')
    expect(formatFileSize(0)).toBe('0 B')
    expect(formatFileSize(Number.NaN)).toBe('0 B')
    expect(formatFileSize(512)).toBe('512 B')
    expect(formatFileSize(1536)).toBe('1.5 KB')
    expect(formatFileSize(2.5 * 1024 * 1024)).toBe('2.5 MB')
  })

  it('validates allowed formats, max size limit, empty 0-byte files, and custom options', () => {
    expect(validateUploadFile({ name: 'Lecture_Notes.pdf', size: 1024 * 500 })).toEqual({
      valid: true,
    })
    expect(validateUploadFile({ name: 'Bai_giang.docx', size: 2048 })).toEqual({
      valid: true,
    })
    expect(validateUploadFile({ name: 'README.md', size: 120 })).toEqual({
      valid: true,
    })

    const badExt = validateUploadFile({ name: 'malware.exe', size: 1024 })
    expect(badExt.valid).toBe(false)
    expect(badExt.error).toContain('.exe')

    const emptyFile = validateUploadFile({ name: 'empty.pdf', size: 0 })
    expect(emptyFile.valid).toBe(false)
    expect(emptyFile.error).toContain('0 B')

    const oversized = validateUploadFile(
      { name: 'big_slide.pptx', size: 12 * 1024 * 1024 },
      { maxSizeMB: 10 }
    )
    expect(oversized.valid).toBe(false)
    expect(oversized.error).toContain('10 MB')

    const customAllowed = validateUploadFile(
      { name: 'notes.txt', size: 500 },
      { allowedExtensions: ['pdf'] }
    )
    expect(customAllowed.valid).toBe(false)
  })
})

describe('DocumentHub pure helpers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    localStorage.clear()
  })

  it('filters by document type/keyword and sorts cleanly including empty list', () => {
    expect(filterAndSortDocuments([])).toEqual([])

    const docs: DocumentItem[] = [
      makeDocument({ id: 'd-pdf', name: 'SQL_Guide.pdf', type: 'pdf', size: '3.2 MB' }),
      makeDocument({ id: 'd-doc', name: 'Bao_cao_thuc_tap.docx', type: 'doc', size: '512 KB' }),
      makeDocument({ id: 'd-vid', name: 'Demo_Backend.mp4', type: 'video', size: '45 MB' }),
    ]

    expect(filterAndSortDocuments(docs, { typeFilter: 'pdf' }).map((d) => d.id)).toEqual([
      'd-pdf',
    ])
    expect(filterAndSortDocuments(docs, { typeFilter: 'word' }).map((d) => d.id)).toEqual([
      'd-doc',
    ])
    expect(filterAndSortDocuments(docs, { typeFilter: 'other' }).map((d) => d.id)).toEqual([
      'd-vid',
    ])
    expect(filterAndSortDocuments(docs, { query: 'backend' }).map((d) => d.id)).toEqual([
      'd-vid',
    ])

    expect(filterAndSortDocuments(docs, { sortBy: 'name' }).map((d) => d.id)).toEqual([
      'd-doc',
      'd-vid',
      'd-pdf',
    ])
    expect(filterAndSortDocuments(docs, { sortBy: 'size' }).map((d) => d.id)).toEqual([
      'd-vid',
      'd-pdf',
      'd-doc',
    ])
    expect(
      filterAndSortDocuments(docs, { sortBy: 'recent', recentIds: ['d-doc', 'd-pdf'] }).map(
        (d) => d.id
      )
    ).toEqual(['d-doc', 'd-pdf', 'd-vid'])
  })

  it('records and reads up to 5 recent document IDs safely including corrupted JSON', () => {
    expect(readRecentDocumentIds()).toEqual([])

    for (let i = 1; i <= 7; i += 1) {
      recordRecentDocumentId(`doc-${i}`)
    }

    const recent = readRecentDocumentIds()
    expect(recent).toHaveLength(MAX_RECENT_DOCUMENTS)
    expect(recent).toEqual(['doc-7', 'doc-6', 'doc-5', 'doc-4', 'doc-3'])

    // Re-opening an older item moves it to the front without duplicates
    recordRecentDocumentId('doc-4')
    expect(readRecentDocumentIds()).toEqual(['doc-4', 'doc-7', 'doc-6', 'doc-5', 'doc-3'])

    // Corrupted JSON or invalid structure never throws
    localStorage.setItem(RECENT_DOCS_STORAGE_KEY, '{corrupted-json-data')
    expect(readRecentDocumentIds()).toEqual([])

    localStorage.setItem(RECENT_DOCS_STORAGE_KEY, JSON.stringify({ notArray: true }))
    expect(readRecentDocumentIds()).toEqual([])
  })
})
