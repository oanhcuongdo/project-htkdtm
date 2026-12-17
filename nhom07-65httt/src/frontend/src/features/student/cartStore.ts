import type { Course } from '../../services/api'
import { normalizeCourseMeta } from '../courses/courseMeta'

export interface CartItem {
  course_id: string
  title: string
  thumbnail_url?: string | null
  lecturer_name: string
  locked_unit_price: number
  added_at: string
}

const CART_STORAGE_KEY = 'smartedu_internal_cart_v1'

export function getCartItems(): CartItem[] {
  if (typeof window === 'undefined') return []
  try {
    const raw = localStorage.getItem(CART_STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? (parsed as CartItem[]) : []
  } catch {
    return []
  }
}

export function saveCartItems(items: CartItem[]): void {
  if (typeof window === 'undefined') return
  localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(items))
}

export function addCourseToCart(course: Course): { ok: boolean; message: string } {
  const meta = normalizeCourseMeta(course)
  if (meta.isExternal) {
    return {
      ok: false,
      message: 'Không thể thêm khóa tham khảo ngoài vào giỏ hàng SmartEdu.',
    }
  }
  if (!meta.isApprovedInternal) {
    return {
      ok: false,
      message: 'Khóa học nội bộ này chưa được duyệt mở bán.',
    }
  }

  const current = getCartItems()
  if (current.some((item) => item.course_id === course.id)) {
    return { ok: true, message: 'Khóa học đã có trong giỏ hàng.' }
  }

  const nextItem: CartItem = {
    course_id: course.id,
    title: course.title,
    thumbnail_url: course.thumbnail_url,
    lecturer_name: course.lecturer?.full_name || 'Giảng viên SmartEdu',
    locked_unit_price: course.price,
    added_at: new Date().toISOString(),
  }

  saveCartItems([...current, nextItem])
  return { ok: true, message: 'Đã thêm khóa học vào giỏ hàng.' }
}

export function removeCourseFromCart(courseId: string): CartItem[] {
  const next = getCartItems().filter((item) => item.course_id !== courseId)
  saveCartItems(next)
  return next
}

export function clearCart(): void {
  saveCartItems([])
}

export interface SandboxCouponDefinition {
  code: string
  type: 'percent' | 'fixed'
  value: number
  label: string
}

export const SANDBOX_COUPONS: readonly SandboxCouponDefinition[] = [
  { code: 'SMARTEDU10', type: 'percent', value: 10, label: 'Giảm 10%' },
  { code: 'STUDENT20', type: 'percent', value: 20, label: 'Giảm 20%' },
  { code: 'SV2026', type: 'percent', value: 20, label: 'Giảm 20%' },
  { code: 'FREE50K', type: 'fixed', value: 50_000, label: 'Giảm 50.000đ' },
]

export interface SandboxCouponCalculation {
  valid: boolean
  normalizedCode: string | null
  coupon: SandboxCouponDefinition | null
  subtotal: number
  discountAmount: number
  finalTotal: number
  errorMessage: string | null
}

export function calculateSandboxDiscount(
  subtotal: number,
  rawCode?: string | null
): SandboxCouponCalculation {
  const safeSubtotal = Number.isFinite(subtotal) && subtotal > 0 ? Math.round(subtotal) : 0
  const normalizedCode = typeof rawCode === 'string' ? rawCode.trim().toUpperCase() : ''

  if (!normalizedCode) {
    return {
      valid: false,
      normalizedCode: null,
      coupon: null,
      subtotal: safeSubtotal,
      discountAmount: 0,
      finalTotal: safeSubtotal,
      errorMessage: null,
    }
  }

  const coupon = SANDBOX_COUPONS.find((item) => item.code === normalizedCode) || null
  if (!coupon) {
    return {
      valid: false,
      normalizedCode,
      coupon: null,
      subtotal: safeSubtotal,
      discountAmount: 0,
      finalTotal: safeSubtotal,
      errorMessage: 'Mã giảm giá không hợp lệ. Thử: SMARTEDU10, STUDENT20 hoặc FREE50K.',
    }
  }

  const rawDiscount =
    coupon.type === 'percent' ? Math.round((safeSubtotal * coupon.value) / 100) : coupon.value
  const discountAmount = Math.min(safeSubtotal, Math.max(0, rawDiscount))
  const finalTotal = Math.max(0, safeSubtotal - discountAmount)

  return {
    valid: true,
    normalizedCode,
    coupon,
    subtotal: safeSubtotal,
    discountAmount,
    finalTotal,
    errorMessage: null,
  }
}

export type SandboxOrderStatus = 'success' | 'failed'

export interface SandboxOrderRecord {
  txn_ref: string
  amount_vnd: number
  method: string
  status: SandboxOrderStatus
  created_at: string
  coupon_code?: string | null
  course_count?: number
}

const SANDBOX_ORDER_HISTORY_KEY = 'smartedu_sandbox_order_history_v1'
const MAX_SANDBOX_ORDER_HISTORY = 10

export function getSandboxOrderHistoryStorageKey(): string {
  return SANDBOX_ORDER_HISTORY_KEY
}

function getSafeLocalStorage(): Storage | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return null
    return window.localStorage
  } catch {
    return null
  }
}

export function getSandboxOrderHistory(): SandboxOrderRecord[] {
  const storage = getSafeLocalStorage()
  if (!storage) return []
  try {
    const raw = storage.getItem(SANDBOX_ORDER_HISTORY_KEY)
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed
      .filter(
        (item): item is SandboxOrderRecord =>
          Boolean(item) &&
          typeof item === 'object' &&
          typeof (item as SandboxOrderRecord).txn_ref === 'string' &&
          typeof (item as SandboxOrderRecord).amount_vnd === 'number' &&
          typeof (item as SandboxOrderRecord).method === 'string' &&
          ((item as SandboxOrderRecord).status === 'success' ||
            (item as SandboxOrderRecord).status === 'failed') &&
          typeof (item as SandboxOrderRecord).created_at === 'string'
      )
      .slice(0, MAX_SANDBOX_ORDER_HISTORY)
  } catch {
    return []
  }
}

export function saveSandboxOrderToHistory(record: SandboxOrderRecord): SandboxOrderRecord[] {
  if (!record.txn_ref) return getSandboxOrderHistory()
  const existing = getSandboxOrderHistory().filter((item) => item.txn_ref !== record.txn_ref)
  const next = [record, ...existing].slice(0, MAX_SANDBOX_ORDER_HISTORY)
  const storage = getSafeLocalStorage()
  if (storage) {
    try {
      storage.setItem(SANDBOX_ORDER_HISTORY_KEY, JSON.stringify(next))
    } catch {
      // Bỏ qua khi localStorage bị khóa hoặc đầy dung lượng
    }
  }
  return next
}

export function clearSandboxOrderHistory(): void {
  const storage = getSafeLocalStorage()
  if (!storage) return
  try {
    storage.removeItem(SANDBOX_ORDER_HISTORY_KEY)
  } catch {
    // Bỏ qua khi localStorage bị khóa
  }
}