'use client'

/* eslint-disable react-hooks/set-state-in-effect */
import { useCallback, useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import {
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Copy,
  History,
  Loader2,
  Receipt,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from 'lucide-react'
import api from '../../services/api'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Badge } from '../../components/ui/Badge'
import {
  getSandboxOrderHistory,
  saveSandboxOrderToHistory,
  type SandboxOrderRecord,
} from './cartStore'

type VerifyStatus = 'verifying' | 'success' | 'failed'

export interface SandboxReceiptInput {
  txnRef: string
  status: VerifyStatus
  amountVnd: number
  method?: string
  timestampIso?: string
  message?: string
}

function getReceiptStatusLabel(status: VerifyStatus): string {
  switch (status) {
    case 'success':
      return 'Thành công'
    case 'failed':
      return 'Thất bại / Chưa xác nhận'
    default:
      return 'Đang xác minh'
  }
}

export function formatSandboxReceiptText(input: SandboxReceiptInput): string {
  const safeTxn = input.txnRef.trim() || 'Không có mã'
  const safeMethod = (input.method || 'sandbox').trim().toUpperCase()
  const safeAmount = Number.isFinite(input.amountVnd) && input.amountVnd > 0 ? Math.round(input.amountVnd) : 0
  const formattedAmount = `${new Intl.NumberFormat('vi-VN').format(safeAmount)}đ`
  const formattedTime = input.timestampIso
    ? new Date(input.timestampIso).toLocaleString('vi-VN')
    : 'Chưa ghi nhận'

  const lines = [
    'BIÊN LAI THANH TOÁN SANDBOX - SMARTEDU',
    `Mã giao dịch: ${safeTxn}`,
    `Trạng thái: ${getReceiptStatusLabel(input.status)}`,
    `Cổng thanh toán: ${safeMethod}`,
    `Số tiền: ${formattedAmount}`,
    `Thời gian: ${formattedTime}`,
  ]

  if (input.message?.trim()) {
    lines.push(`Ghi chú: ${input.message.trim()}`)
  }

  return lines.join('\n')
}

export function PaymentResult() {
  const [status, setStatus] = useState<VerifyStatus>('verifying')
  const [txnRef, setTxnRef] = useState<string>('')
  const [amount, setAmount] = useState<number>(0)
  const [method, setMethod] = useState<string>('sandbox')
  const [verifiedAt, setVerifiedAt] = useState<string>('')
  const [copied, setCopied] = useState(false)
  const [recentOrders, setRecentOrders] = useState<SandboxOrderRecord[]>(() =>
    getSandboxOrderHistory()
  )
  const [historyExpanded, setHistoryExpanded] = useState(false)
  const [message, setMessage] = useState<string>(
    'Hệ thống đang gọi máy chủ SmartEdu để xác minh trạng thái giao dịch cuối cùng...'
  )
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) clearTimeout(copyTimerRef.current)
    }
  }, [])

  const verifyWithBackend = useCallback(
    async (transactionId: string, payMethod = 'sandbox', fallbackAmount = 0) => {
      setStatus('verifying')
      setMessage('Đang xác minh giao dịch với máy chủ Backend...')

      if (!transactionId) {
        const nowIso = new Date().toISOString()
        setStatus('failed')
        setVerifiedAt(nowIso)
        setMessage('Thiếu mã giao dịch để xác minh. Vui lòng kiểm tra lại đơn hàng.')
        return
      }

      let finalAmount = Number.isFinite(fallbackAmount) && fallbackAmount >= 0 ? fallbackAmount : 0

      try {
        // Always verify final status with backend instead of trusting redirect query params
        const res = await api.get(`/payments/verify`, {
          params: { txn_ref: transactionId },
        })
        const payload = res.data as {
          status?: string
          verified?: boolean
          amount_vnd?: number
          message?: string
        }

        if (typeof payload?.amount_vnd === 'number' && Number.isFinite(payload.amount_vnd)) {
          finalAmount = payload.amount_vnd
          setAmount(payload.amount_vnd)
        }

        const nowIso = new Date().toISOString()
        setVerifiedAt(nowIso)

        const normalized = (payload?.status || '').toLowerCase()
        if (payload?.verified === true || normalized === 'paid' || normalized === 'success') {
          setStatus('success')
          setMessage(
            payload?.message ||
              'Thanh toán đã được Backend xác nhận thành công. Khóa học đã sẵn sàng.'
          )
          setRecentOrders(
            saveSandboxOrderToHistory({
              txn_ref: transactionId,
              amount_vnd: finalAmount,
              method: payMethod,
              status: 'success',
              created_at: nowIso,
            })
          )
        } else {
          setStatus('failed')
          setMessage(
            payload?.message ||
              'Giao dịch chưa được Backend xác nhận thành công. Vui lòng thử lại.'
          )
          setRecentOrders(
            saveSandboxOrderToHistory({
              txn_ref: transactionId,
              amount_vnd: finalAmount,
              method: payMethod,
              status: 'failed',
              created_at: nowIso,
            })
          )
        }
      } catch {
        // Never fake success when backend callback has not confirmed
        const nowIso = new Date().toISOString()
        setVerifiedAt(nowIso)
        setStatus('failed')
        setMessage(
          'Chưa nhận được xác nhận thành công từ Backend cho giao dịch này (UI không tự báo thành công giả). Vui lòng thử xác minh lại hoặc thanh toán lại.'
        )
        setRecentOrders(
          saveSandboxOrderToHistory({
            txn_ref: transactionId,
            amount_vnd: finalAmount,
            method: payMethod,
            status: 'failed',
            created_at: nowIso,
          })
        )
      }
    },
    []
  )

  useEffect(() => {
    if (typeof window === 'undefined') return
    const sp = new URLSearchParams(window.location.search)
    const ref = sp.get('txn_ref') || sp.get('vnp_TxnRef') || sp.get('orderId') || ''
    const rawAmount = Number(sp.get('amount') || 0)
    const safeAmount = Number.isFinite(rawAmount) ? rawAmount : 0
    const payMethod = sp.get('method') || 'sandbox'

    setTxnRef(ref)
    setAmount(safeAmount)
    setMethod(payMethod)
    verifyWithBackend(ref, payMethod, safeAmount)
  }, [verifyWithBackend])

  const formatPrice = (price: number) => new Intl.NumberFormat('vi-VN').format(price)

  const handleCopyReceipt = async () => {
    const receiptText = formatSandboxReceiptText({
      txnRef,
      status,
      amountVnd: amount,
      method,
      timestampIso: verifiedAt || undefined,
      message,
    })

    let success = false
    try {
      if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(receiptText)
        success = true
      }
    } catch {
      success = false
    }

    if (!success && typeof document !== 'undefined') {
      try {
        const textarea = document.createElement('textarea')
        textarea.value = receiptText
        textarea.setAttribute('readonly', '')
        textarea.style.position = 'fixed'
        textarea.style.opacity = '0'
        document.body.appendChild(textarea)
        textarea.select()
        success = document.execCommand('copy')
        document.body.removeChild(textarea)
      } catch {
        success = false
      }
    }

    if (success) {
      setCopied(true)
      if (copyTimerRef.current) clearTimeout(copyTimerRef.current)
      copyTimerRef.current = setTimeout(() => setCopied(false), 2000)
    }
  }

  return (
    <div className="max-w-xl mx-auto py-8 animate-fade-in font-body">
      <Card padding="responsive" className="space-y-6 text-center">
        {/* Status Icon & Title */}
        <div className="space-y-3">
          {status === 'verifying' && (
            <>
              <div className="flex h-16 w-16 mx-auto items-center justify-center rounded-2xl bg-primary/10 text-primary">
                <Loader2 className="h-8 w-8 animate-spin" />
              </div>
              <Badge variant="primary" label="Đang xác minh" />
              <h1 className="text-xl font-extrabold text-foreground">
                Đang xác minh thanh toán...
              </h1>
            </>
          )}

          {status === 'success' && (
            <>
              <div className="flex h-16 w-16 mx-auto items-center justify-center rounded-2xl bg-emerald-500/15 text-emerald-600">
                <CheckCircle2 className="h-9 w-9" />
              </div>
              <Badge variant="success" label="Thành công" />
              <h1 className="text-xl font-extrabold text-foreground">
                Thanh toán thành công!
              </h1>
            </>
          )}

          {status === 'failed' && (
            <>
              <div className="flex h-16 w-16 mx-auto items-center justify-center rounded-2xl bg-destructive/15 text-destructive">
                <XCircle className="h-9 w-9" />
              </div>
              <Badge variant="warning" label="Thất bại / Chưa xác nhận" />
              <h1 className="text-xl font-extrabold text-foreground">
                Giao dịch chưa hoàn tất
              </h1>
            </>
          )}

          <p className="text-xs text-muted-foreground max-w-md mx-auto">{message}</p>
        </div>

        {/* Detailed Receipt Card */}
        <div className="rounded-2xl border border-border bg-muted/40 p-4 text-left space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 pb-2.5">
            <span className="inline-flex items-center gap-1.5 font-bold text-foreground">
              <Receipt className="h-4 w-4 text-primary" />
              Biên lai thanh toán Sandbox
            </span>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={handleCopyReceipt}
              icon={copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
            >
              {copied ? 'Đã sao chép' : 'Sao chép mã/biên lai'}
            </Button>
          </div>

          <div className="space-y-2">
            <div className="flex justify-between gap-2">
              <span className="text-muted-foreground">Mã giao dịch:</span>
              <span className="font-mono font-bold text-foreground">
                {txnRef || 'Không có mã'}
              </span>
            </div>
            <div className="flex justify-between gap-2 items-center">
              <span className="text-muted-foreground">Trạng thái:</span>
              <Badge
                variant={
                  status === 'success' ? 'success' : status === 'failed' ? 'warning' : 'primary'
                }
                label={getReceiptStatusLabel(status)}
              />
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-muted-foreground">Cổng thanh toán:</span>
              <span className="font-semibold text-foreground uppercase">{method}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-muted-foreground">Số tiền:</span>
              <span className="font-bold text-primary tabular-nums">{formatPrice(amount)}đ</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-muted-foreground inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                Thời gian:
              </span>
              <span className="font-medium text-foreground tabular-nums">
                {verifiedAt ? new Date(verifiedAt).toLocaleString('vi-VN') : 'Đang cập nhật...'}
              </span>
            </div>
          </div>
        </div>

        {/* Security Notice */}
        <div className="flex items-start gap-2 rounded-xl border border-border/70 bg-background p-3 text-left text-3xs text-muted-foreground">
          <ShieldAlert className="h-4 w-4 text-primary shrink-0 mt-0.5" />
          <span>
            Bảo mật thanh toán: SmartEdu chỉ kích hoạt ghi danh sau khi API Backend xác nhận chữ ký callback hợp lệ từ cổng thanh toán.
          </span>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          {status === 'success' ? (
            <>
              <Link href="/app/student/courses">
                <Button size="lg">Vào học ngay</Button>
              </Link>
              <Link href="/app/student/cart">
                <Button variant="outline">Quay lại giỏ hàng</Button>
              </Link>
            </>
          ) : status === 'failed' ? (
            <>
              <Button
                variant="outline"
                onClick={() => verifyWithBackend(txnRef, method, amount)}
                icon={<RefreshCw className="h-4 w-4" />}
              >
                Kiểm tra lại trạng thái
              </Button>
              <Link href="/app/student/cart">
                <Button>Quay lại giỏ hàng thử lại</Button>
              </Link>
            </>
          ) : null}
        </div>

        {/* Collapsible Recent Sandbox Orders */}
        {recentOrders.length > 0 && (
          <div className="rounded-2xl border border-border/80 bg-background text-left overflow-hidden">
            <button
              type="button"
              onClick={() => setHistoryExpanded((prev) => !prev)}
              className="flex w-full items-center justify-between gap-2 px-4 py-3 text-xs font-semibold text-foreground hover:bg-muted/40 transition-colors"
            >
              <span className="inline-flex items-center gap-2">
                <History className="h-4 w-4 text-primary" />
                Giao dịch sandbox gần đây ({recentOrders.length})
              </span>
              {historyExpanded ? (
                <ChevronUp className="h-4 w-4 text-muted-foreground" />
              ) : (
                <ChevronDown className="h-4 w-4 text-muted-foreground" />
              )}
            </button>

            {historyExpanded && (
              <div className="divide-y divide-border/70 border-t border-border/70">
                {recentOrders.map((order) => (
                  <div
                    key={order.txn_ref}
                    className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-semibold text-foreground truncate">
                          {order.txn_ref}
                        </span>
                        <Badge
                          variant={order.status === 'success' ? 'success' : 'warning'}
                          label={order.status === 'success' ? 'Thành công' : 'Thất bại'}
                        />
                      </div>
                      <div className="text-[11px] text-muted-foreground">
                        {order.method.toUpperCase()} ·{' '}
                        {new Date(order.created_at).toLocaleString('vi-VN')}
                      </div>
                    </div>
                    <span className="font-bold text-primary tabular-nums">
                      {formatPrice(order.amount_vnd)}đ
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  )
}