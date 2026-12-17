import { describe, it, expect, beforeEach } from 'vitest'
import {
  calculateSandboxDiscount,
  clearSandboxOrderHistory,
  getSandboxOrderHistory,
  getSandboxOrderHistoryStorageKey,
  saveSandboxOrderToHistory,
} from '../student/cartStore'
import { formatSandboxReceiptText } from '../student/PaymentResult'

describe('CartStore Sandbox Coupon & Order History', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('calculates percent and fixed sandbox coupons accurately', () => {
    const percent10 = calculateSandboxDiscount(500_000, 'SMARTEDU10')
    expect(percent10.valid).toBe(true)
    expect(percent10.normalizedCode).toBe('SMARTEDU10')
    expect(percent10.discountAmount).toBe(50_000)
    expect(percent10.finalTotal).toBe(450_000)
    expect(percent10.errorMessage).toBeNull()

    const percent20 = calculateSandboxDiscount(500_000, 'STUDENT20')
    expect(percent20.valid).toBe(true)
    expect(percent20.discountAmount).toBe(100_000)
    expect(percent20.finalTotal).toBe(400_000)

    const fixed50k = calculateSandboxDiscount(200_000, 'FREE50K')
    expect(fixed50k.valid).toBe(true)
    expect(fixed50k.discountAmount).toBe(50_000)
    expect(fixed50k.finalTotal).toBe(150_000)
  })

  it('normalizes whitespace/lowercase, handles invalid codes, and never returns negative total', () => {
    const normalized = calculateSandboxDiscount(400_000, '  student20  ')
    expect(normalized.valid).toBe(true)
    expect(normalized.normalizedCode).toBe('STUDENT20')
    expect(normalized.discountAmount).toBe(80_000)
    expect(normalized.finalTotal).toBe(320_000)

    const fixedNormalized = calculateSandboxDiscount(100_000, ' free50k ')
    expect(fixedNormalized.valid).toBe(true)
    expect(fixedNormalized.discountAmount).toBe(50_000)
    expect(fixedNormalized.finalTotal).toBe(50_000)

    const invalid = calculateSandboxDiscount(300_000, 'INVALID99')
    expect(invalid.valid).toBe(false)
    expect(invalid.discountAmount).toBe(0)
    expect(invalid.finalTotal).toBe(300_000)
    expect(invalid.errorMessage).toBeTruthy()

    const empty = calculateSandboxDiscount(300_000, '   ')
    expect(empty.valid).toBe(false)
    expect(empty.normalizedCode).toBeNull()
    expect(empty.discountAmount).toBe(0)
    expect(empty.finalTotal).toBe(300_000)
    expect(empty.errorMessage).toBeNull()

    // Fixed discount exceeding subtotal must clamp discount and keep finalTotal >= 0
    const exceeded = calculateSandboxDiscount(30_000, 'FREE50K')
    expect(exceeded.valid).toBe(true)
    expect(exceeded.discountAmount).toBe(30_000)
    expect(exceeded.finalTotal).toBe(0)
  })

  it('saves, reads, deduplicates, and caps sandbox order history at 10 items', () => {
    for (let i = 1; i <= 15; i += 1) {
      saveSandboxOrderToHistory({
        txn_ref: `SE-TXN-${i}`,
        amount_vnd: 100_000 * i,
        method: i % 2 === 0 ? 'momo' : 'vnpay',
        status: i % 3 === 0 ? 'failed' : 'success',
        created_at: `2026-12-${String(i).padStart(2, '0')}T10:00:00Z`,
      })
    }

    const history = getSandboxOrderHistory()
    expect(history).toHaveLength(10)
    expect(history[0].txn_ref).toBe('SE-TXN-15')
    expect(history[9].txn_ref).toBe('SE-TXN-6')

    // Deduplicate existing txn_ref and move it to the top
    saveSandboxOrderToHistory({
      txn_ref: 'SE-TXN-6',
      amount_vnd: 600_000,
      method: 'vnpay',
      status: 'success',
      created_at: '2026-12-16T12:00:00Z',
    })
    const deduped = getSandboxOrderHistory()
    expect(deduped).toHaveLength(10)
    expect(deduped[0].txn_ref).toBe('SE-TXN-6')

    clearSandboxOrderHistory()
    expect(getSandboxOrderHistory()).toEqual([])
  })

  it('returns empty array safely when sandbox order history JSON is corrupted', () => {
    localStorage.setItem(getSandboxOrderHistoryStorageKey(), '{corrupted-json')

    expect(() => getSandboxOrderHistory()).not.toThrow()
    expect(getSandboxOrderHistory()).toEqual([])
  })
})

describe('PaymentResult Sandbox Receipt Formatter', () => {
  it('formats success and failed sandbox receipts cleanly', () => {
    const successText = formatSandboxReceiptText({
      txnRef: 'SE-OK-2026',
      status: 'success',
      amountVnd: 450_000,
      method: 'vnpay',
      timestampIso: '2026-12-16T10:00:00Z',
      message: 'Thanh toán đã được xác nhận.',
    })

    expect(successText).toContain('SE-OK-2026')
    expect(successText).toContain('Thành công')
    expect(successText).toContain('VNPAY')
    expect(successText).toContain('450.000đ')
    expect(successText).toContain('Thanh toán đã được xác nhận.')

    const failedText = formatSandboxReceiptText({
      txnRef: 'SE-FAIL-2026',
      status: 'failed',
      amountVnd: 200_000,
      method: 'momo',
      timestampIso: '2026-12-16T10:05:00Z',
      message: 'Giao dịch chưa được xác nhận.',
    })

    expect(failedText).toContain('SE-FAIL-2026')
    expect(failedText).toContain('Thất bại / Chưa xác nhận')
    expect(failedText).toContain('MOMO')
    expect(failedText).toContain('200.000đ')
    expect(failedText).toContain('Giao dịch chưa được xác nhận.')
  })
})
