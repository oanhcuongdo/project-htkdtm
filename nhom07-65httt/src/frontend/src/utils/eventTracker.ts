import { useEffect } from 'react'
import api from '../services/api'

export type TrackingEventType =
  | 'course_view'
  | 'recommendation_impression'
  | 'recommendation_click'
  | 'learning_heartbeat'

export interface TrackingEventPayload {
  event_type: TrackingEventType
  course_id: string
  lesson_id?: string | null
  run_id?: string | null
  rank?: number | null
  model_version?: string | null
  duration_seconds?: number | null
  metadata?: Record<string, unknown>
}

export interface QueuedTrackingEvent extends TrackingEventPayload {
  occurred_at: string
}

const EVENT_QUEUE_STORAGE_KEY = 'smartedu_bi_event_queue'
const MAX_QUEUE_SIZE = 50
const BEACON_TRACK_URL = '/api/v1/events/track'
const MIN_HEARTBEAT_FLUSH_SECONDS = 5
const SESSION_ID_STORAGE_KEY = 'smartedu_bi_session_id'
const MAX_DEBOUNCE_CACHE_SIZE = 200
const DEBOUNCE_ENTRY_TTL_MS = 60_000

// Bộ nhớ tạm chống spam request giống nhau trong khoảng debounceMs
const recentEventTimestamps = new Map<string, number>()
let isFlushing = false
let onlineListenerAttached = false
let memorySessionId: string | null = null

function readEventQueue(): QueuedTrackingEvent[] {
  if (typeof localStorage === 'undefined') return []
  try {
    const raw = localStorage.getItem(EVENT_QUEUE_STORAGE_KEY)
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed as QueuedTrackingEvent[]
  } catch {
    return []
  }
}

function writeEventQueue(queue: QueuedTrackingEvent[]): void {
  if (typeof localStorage === 'undefined') return
  try {
    const trimmed = queue.slice(-MAX_QUEUE_SIZE)
    if (trimmed.length === 0) {
      localStorage.removeItem(EVENT_QUEUE_STORAGE_KEY)
    } else {
      localStorage.setItem(EVENT_QUEUE_STORAGE_KEY, JSON.stringify(trimmed))
    }
  } catch {
    // Im lặng bỏ qua nếu localStorage bị khóa hoặc hết dung lượng
  }
}

function enqueueEvent(event: QueuedTrackingEvent): void {
  const queue = readEventQueue()
  queue.push(event)
  writeEventQueue(queue)
}

export function getPendingEventCount(): number {
  return readEventQueue().length
}

export function clearEventQueue(): void {
  if (typeof localStorage === 'undefined') return
  try {
    localStorage.removeItem(EVENT_QUEUE_STORAGE_KEY)
  } catch {
    // Im lặng bỏ qua nếu localStorage bị khóa
  }
}

export async function flushPendingEvents(): Promise<number> {
  if (isFlushing) return 0
  const snapshot = readEventQueue()
  if (snapshot.length === 0) return 0

  isFlushing = true
  let flushedCount = 0
  try {
    for (const item of snapshot) {
      try {
        await api.post('/events/track', item)
        flushedCount += 1
        writeEventQueue(readEventQueue().slice(1))
      } catch {
        break
      }
    }
  } finally {
    isFlushing = false
  }
  return flushedCount
}

function ensureOnlineFlushListener(): void {
  if (onlineListenerAttached || typeof window === 'undefined') return
  onlineListenerAttached = true
  window.addEventListener('online', () => {
    void flushPendingEvents()
  })
}

ensureOnlineFlushListener()

function generateSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `sess_${crypto.randomUUID()}`
  }
  return `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`
}

export function getSessionId(): string {
  if (typeof sessionStorage !== 'undefined') {
    try {
      const existing = sessionStorage.getItem(SESSION_ID_STORAGE_KEY)
      if (existing) {
        memorySessionId = existing
        return existing
      }
      const nextId = memorySessionId || generateSessionId()
      sessionStorage.setItem(SESSION_ID_STORAGE_KEY, nextId)
      memorySessionId = nextId
      return nextId
    } catch {
      // Fallback sang memorySessionId nếu sessionStorage bị khóa
    }
  }
  if (!memorySessionId) {
    memorySessionId = generateSessionId()
  }
  return memorySessionId
}

export function resetTrackerState(): void {
  recentEventTimestamps.clear()
  clearEventQueue()
  memorySessionId = null
  isFlushing = false
  if (typeof sessionStorage !== 'undefined') {
    try {
      sessionStorage.removeItem(SESSION_ID_STORAGE_KEY)
    } catch {
      // Im lặng bỏ qua nếu sessionStorage bị khóa
    }
  }
}

function pruneRecentEventTimestamps(now: number): void {
  if (recentEventTimestamps.size <= MAX_DEBOUNCE_CACHE_SIZE) return

  for (const [entryKey, ts] of recentEventTimestamps.entries()) {
    if (now - ts > DEBOUNCE_ENTRY_TTL_MS) {
      recentEventTimestamps.delete(entryKey)
    }
  }

  while (recentEventTimestamps.size > MAX_DEBOUNCE_CACHE_SIZE) {
    const oldestKey = recentEventTimestamps.keys().next().value
    if (oldestKey === undefined) break
    recentEventTimestamps.delete(oldestKey)
  }
}

function buildEventBody(payload: TrackingEventPayload): QueuedTrackingEvent {
  const metadata: Record<string, unknown> = {
    ...(payload.metadata ?? {}),
    session_id: getSessionId(),
  }

  if (typeof window !== 'undefined' && window.location?.pathname) {
    metadata.page_path = window.location.pathname
  }

  return {
    ...payload,
    metadata,
    occurred_at: new Date().toISOString(),
  }
}

function getDebounceKey(payload: TrackingEventPayload): string {
  return [
    payload.event_type,
    payload.course_id,
    payload.lesson_id || '',
    payload.run_id || '',
    payload.rank ?? '',
  ].join(':')
}

export async function trackEvent(
  payload: TrackingEventPayload,
  debounceMs = 2000
): Promise<void> {
  if (!payload.course_id) return

  const key = getDebounceKey(payload)
  const now = Date.now()
  const lastSent = recentEventTimestamps.get(key)

  if (lastSent && now - lastSent < debounceMs) {
    return
  }
  recentEventTimestamps.set(key, now)
  pruneRecentEventTimestamps(now)

  const eventBody = buildEventBody(payload)

  try {
    await api.post('/events/track', eventBody)
    if (getPendingEventCount() > 0) {
      void flushPendingEvents()
    }
  } catch {
    // Lưu vào hàng đợi offline để tự động gửi lại khi mạng khôi phục
    enqueueEvent(eventBody)
  }
}

export function sendEventBeacon(payload: TrackingEventPayload): boolean {
  if (!payload.course_id) return false

  const eventBody = buildEventBody(payload)

  if (typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
    try {
      const blob = new Blob([JSON.stringify(eventBody)], { type: 'application/json' })
      if (navigator.sendBeacon(BEACON_TRACK_URL, blob)) {
        return true
      }
    } catch {
      // Fallback sang hàng đợi offline nếu sendBeacon gặp lỗi
    }
  }

  enqueueEvent(eventBody)
  return false
}

export function trackCourseView(courseId: string) {
  return trackEvent(
    {
      event_type: 'course_view',
      course_id: courseId,
    },
    5000
  )
}

export function trackRecommendationImpression(params: {
  courseId: string
  runId?: string | null
  rank?: number | null
  modelVersion?: string | null
}) {
  return trackEvent(
    {
      event_type: 'recommendation_impression',
      course_id: params.courseId,
      run_id: params.runId ?? null,
      rank: params.rank ?? null,
      model_version: params.modelVersion ?? null,
    },
    10000
  )
}

export function trackRecommendationClick(params: {
  courseId: string
  runId?: string | null
  rank?: number | null
  modelVersion?: string | null
}) {
  return trackEvent(
    {
      event_type: 'recommendation_click',
      course_id: params.courseId,
      run_id: params.runId ?? null,
      rank: params.rank ?? null,
      model_version: params.modelVersion ?? null,
    },
    1500
  )
}

/**
 * Gửi heartbeat thời lượng học hợp lệ mỗi intervalSeconds (mặc định 30s)
 * Chỉ tính thời gian khi tab trình duyệt đang hiển thị (document.visibilityState === 'visible').
 */
export function useLearningHeartbeat(
  courseId: string | undefined,
  lessonId: string | undefined,
  enabled = true,
  intervalSeconds = 30
) {
  useEffect(() => {
    if (!courseId || !enabled) return

    let lastReportedAt = Date.now()

    const flushResidualHeartbeat = () => {
      const elapsedSeconds = Math.floor((Date.now() - lastReportedAt) / 1000)
      if (elapsedSeconds < MIN_HEARTBEAT_FLUSH_SECONDS) return

      lastReportedAt = Date.now()
      sendEventBeacon({
        event_type: 'learning_heartbeat',
        course_id: courseId,
        lesson_id: lessonId ?? null,
        duration_seconds: elapsedSeconds,
      })
    }

    const timer = setInterval(() => {
      if (typeof document !== 'undefined' && document.visibilityState !== 'visible') {
        return
      }

      lastReportedAt = Date.now()
      void trackEvent(
        {
          event_type: 'learning_heartbeat',
          course_id: courseId,
          lesson_id: lessonId ?? null,
          duration_seconds: intervalSeconds,
        },
        Math.max(5000, (intervalSeconds - 5) * 1000)
      )
    }, intervalSeconds * 1000)

    const handleVisibilityChange = () => {
      if (typeof document === 'undefined') return
      if (document.visibilityState === 'hidden') {
        flushResidualHeartbeat()
      } else {
        lastReportedAt = Date.now()
      }
    }

    const handlePageHide = () => {
      flushResidualHeartbeat()
    }

    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', handleVisibilityChange)
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('pagehide', handlePageHide)
    }

    return () => {
      clearInterval(timer)
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', handleVisibilityChange)
      }
      if (typeof window !== 'undefined') {
        window.removeEventListener('pagehide', handlePageHide)
      }
    }
  }, [courseId, lessonId, enabled, intervalSeconds])
}