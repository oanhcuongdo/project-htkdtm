import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook } from '@testing-library/react'
import api from '../../services/api'
import {
  flushPendingEvents,
  getPendingEventCount,
  resetTrackerState,
  trackCourseView,
  trackEvent,
  trackRecommendationClick,
  trackRecommendationImpression,
  useLearningHeartbeat,
} from '../eventTracker'

vi.mock('../../services/api', () => ({
  default: {
    post: vi.fn().mockResolvedValue({ data: { ok: true } }),
  },
}))

describe('eventTracker (Module 10 BI Tracking)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    resetTrackerState()
    vi.mocked(api.post).mockResolvedValue({ data: { ok: true } })
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
  })

  it('tracks course_view and debounces duplicate rapid calls', async () => {
    await trackCourseView('course-bi-1')
    await trackCourseView('course-bi-1')

    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith(
      '/events/track',
      expect.objectContaining({
        event_type: 'course_view',
        course_id: 'course-bi-1',
      })
    )
  })

  it('tracks recommendation_impression with run_id, rank, and model_version', async () => {
    await trackRecommendationImpression({
      courseId: 'course-rec-1',
      runId: 'run-123',
      rank: 1,
      modelVersion: 'catalog_v1',
    })

    expect(api.post).toHaveBeenCalledWith(
      '/events/track',
      expect.objectContaining({
        event_type: 'recommendation_impression',
        course_id: 'course-rec-1',
        run_id: 'run-123',
        rank: 1,
        model_version: 'catalog_v1',
      })
    )
  })

  it('tracks recommendation_click with run_id and rank', async () => {
    await trackRecommendationClick({
      courseId: 'course-rec-2',
      runId: 'run-456',
      rank: 2,
      modelVersion: 'catalog_v1',
    })

    expect(api.post).toHaveBeenCalledWith(
      '/events/track',
      expect.objectContaining({
        event_type: 'recommendation_click',
        course_id: 'course-rec-2',
        run_id: 'run-456',
        rank: 2,
      })
    )
  })

  it('queues failed events in localStorage and flushes them via flushPendingEvents()', async () => {
    vi.mocked(api.post).mockRejectedValueOnce(new Error('Network Error'))

    await trackCourseView('course-offline-1')

    expect(getPendingEventCount()).toBe(1)
    const rawQueue = localStorage.getItem('smartedu_bi_event_queue')
    expect(rawQueue).toContain('course-offline-1')

    const flushed = await flushPendingEvents()
    expect(flushed).toBe(1)
    expect(getPendingEventCount()).toBe(0)
    expect(api.post).toHaveBeenLastCalledWith(
      '/events/track',
      expect.objectContaining({
        event_type: 'course_view',
        course_id: 'course-offline-1',
      })
    )
  })

  it('caps the offline event queue at a maximum of 50 events', async () => {
    vi.mocked(api.post).mockRejectedValue(new Error('Offline'))

    for (let i = 1; i <= 60; i += 1) {
      await trackEvent(
        {
          event_type: 'course_view',
          course_id: `course-cap-${i}`,
        },
        0
      )
    }

    expect(getPendingEventCount()).toBe(50)
    const stored = JSON.parse(localStorage.getItem('smartedu_bi_event_queue') || '[]') as Array<{
      course_id: string
    }>
    expect(stored).toHaveLength(50)
    expect(stored[0].course_id).toBe('course-cap-11')
    expect(stored[49].course_id).toBe('course-cap-60')
  })

  it('sends residual learning_heartbeat via navigator.sendBeacon when tab becomes hidden', async () => {
    vi.useFakeTimers()
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    const sendBeaconMock = vi.fn().mockReturnValue(true)
    Object.defineProperty(navigator, 'sendBeacon', {
      configurable: true,
      value: sendBeaconMock,
    })

    const { unmount } = renderHook(() =>
      useLearningHeartbeat('course-hb-1', 'lesson-hb-1', true, 30)
    )

    vi.advanceTimersByTime(12_000)

    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'hidden',
    })
    document.dispatchEvent(new Event('visibilitychange'))

    unmount()
    vi.useRealTimers()

    expect(sendBeaconMock).toHaveBeenCalledTimes(1)
    const [url, blob] = sendBeaconMock.mock.calls[0] as [string, Blob]
    expect(url).toBe('/api/v1/events/track')
    expect(blob).toBeInstanceOf(Blob)

    const body = JSON.parse(await blob.text()) as {
      event_type: string
      course_id: string
      lesson_id: string | null
      duration_seconds: number
    }
    expect(body.event_type).toBe('learning_heartbeat')
    expect(body.course_id).toBe('course-hb-1')
    expect(body.lesson_id).toBe('lesson-hb-1')
    expect(body.duration_seconds).toBe(12)
  })

  it('sends residual learning_heartbeat via navigator.sendBeacon on pagehide', async () => {
    vi.useFakeTimers()
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: 'visible',
    })
    const sendBeaconMock = vi.fn().mockReturnValue(true)
    Object.defineProperty(navigator, 'sendBeacon', {
      configurable: true,
      value: sendBeaconMock,
    })

    const { unmount } = renderHook(() =>
      useLearningHeartbeat('course-hb-2', 'lesson-hb-2', true, 30)
    )

    vi.advanceTimersByTime(15_000)
    window.dispatchEvent(new Event('pagehide'))

    unmount()
    vi.useRealTimers()

    expect(sendBeaconMock).toHaveBeenCalledTimes(1)
    const [url, blob] = sendBeaconMock.mock.calls[0] as [string, Blob]
    expect(url).toBe('/api/v1/events/track')
    const body = JSON.parse(await blob.text()) as {
      event_type: string
      course_id: string
      duration_seconds: number
    }
    expect(body.event_type).toBe('learning_heartbeat')
    expect(body.course_id).toBe('course-hb-2')
    expect(body.duration_seconds).toBe(15)
  })

  it('attaches a consistent session_id and page_path across events in the same session', async () => {
    await trackCourseView('course-sess-1')
    await trackCourseView('course-sess-2')

    expect(api.post).toHaveBeenCalledTimes(2)
    const firstPayload = vi.mocked(api.post).mock.calls[0][1] as {
      metadata?: { session_id?: string; page_path?: string }
    }
    const secondPayload = vi.mocked(api.post).mock.calls[1][1] as {
      metadata?: { session_id?: string; page_path?: string }
    }

    const storedSessionId = sessionStorage.getItem('smartedu_bi_session_id')
    expect(storedSessionId).toBeTruthy()
    expect(firstPayload.metadata?.session_id).toBe(storedSessionId)
    expect(secondPayload.metadata?.session_id).toBe(storedSessionId)
    expect(firstPayload.metadata?.page_path).toBe(window.location.pathname)
    expect(secondPayload.metadata?.page_path).toBe(window.location.pathname)
  })
})