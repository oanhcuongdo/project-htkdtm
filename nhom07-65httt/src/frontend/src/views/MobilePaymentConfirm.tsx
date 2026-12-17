'use client'

import { useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { CheckCircle2, XCircle, ShieldCheck, Smartphone } from 'lucide-react'
import { paymentsApi } from '../services/api'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Spinner } from '../components/ui/Spinner'
import { formatCurrency } from '../utils/formatCurrency'

export function MobilePaymentConfirm() {
  const searchParams = useSearchParams()
  const transactionId = searchParams?.get('transaction_id') || ''
  const urlMethod = (searchParams?.get('method') || 'vnpay').toLowerCase()
  const urlAmount = parseInt(searchParams?.get('amount') || '0', 10) || 0
  const orderInfo = searchParams?.get('order_info') || 'Thanh toán khóa học SmartEdu'
  const mockToken = searchParams?.get('token') || ''

  const missingParams = !transactionId || !mockToken
  const [loading, setLoading] = useState(!missingParams)
  const [submitting, setSubmitting] = useState<'success' | 'cancel' | null>(null)
  const [error, setError] = useState<string | null>(
    missingParams ? 'Mã QR không hợp lệ hoặc thiếu chữ ký xác thực.' : null
  )
  const [doneState, setDoneState] = useState<'completed' | 'failed' | null>(null)
  const [info, setInfo] = useState<{
    amount_vnd: number
    payment_method: string
    course_title?: string | null
    status: string
  } | null>(null)

  useEffect(() => {
    if (missingParams) return
    let active = true
    paymentsApi
      .getMockInfo(transactionId, mockToken)
      .then((res) => {
        if (!active) return
        setInfo(res.data)
        if (res.data.status === 'paid' || res.data.status === 'completed') {
          setDoneState('completed')
        } else if (res.data.status === 'failed' || res.data.status === 'cancelled') {
          setDoneState('failed')
        }
      })
      .catch(() => {
        if (!active) return
        setError('Không thể xác thực giao dịch này. Vui lòng kiểm tra lại mã QR.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [missingParams, transactionId, mockToken])

  const method = (info?.payment_method || urlMethod).toLowerCase()
  const isMoMo = method === 'momo'
  const brandName = isMoMo ? 'Ví MoMo' : 'VNPAY-QR'
  const displayAmount = info?.amount_vnd ?? urlAmount

  const handleConfirm = async (action: 'success' | 'cancel') => {
    setSubmitting(action)
    setError(null)
    try {
      const res = await paymentsApi.mobileConfirm({
        transaction_id: transactionId,
        action,
        mock_token: mockToken,
      })
      setDoneState(res.data.status === 'completed' ? 'completed' : 'failed')
    } catch {
      setError('Xác nhận thanh toán thất bại. Vui lòng thử lại.')
    } finally {
      setSubmitting(null)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 px-4 py-8 flex items-center justify-center">
      <Card className="w-full max-w-md overflow-hidden border-border/80 shadow-xl">
        {/* Brand Banner */}
        <div
          className={`px-5 py-4 text-white flex items-center justify-between ${
            isMoMo ? 'bg-pink-600' : 'bg-blue-600'
          }`}
        >
          <div className="flex items-center gap-2.5">
            <Smartphone className="h-5 w-5" />
            <div>
              <p className="text-xs opacity-90">Xác nhận trên điện thoại</p>
              <p className="text-base font-bold tracking-tight">{brandName}</p>
            </div>
          </div>
          <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-[11px] font-semibold">
            Sandbox QR
          </span>
        </div>

        <div className="p-5 space-y-5">
          {loading ? (
            <div className="py-10 flex flex-col items-center gap-3">
              <Spinner size="lg" />
              <p className="text-sm text-muted-foreground">Đang xác thực giao dịch...</p>
            </div>
          ) : error ? (
            <div className="py-6 text-center space-y-3">
              <XCircle className="h-12 w-12 text-destructive mx-auto" />
              <p className="text-sm font-medium text-destructive">{error}</p>
            </div>
          ) : doneState === 'completed' ? (
            <div className="py-6 text-center space-y-3">
              <CheckCircle2 className="h-14 w-14 text-emerald-500 mx-auto" />
              <h2 className="text-lg font-bold text-foreground">Thanh toán thành công!</h2>
              <p className="text-sm text-muted-foreground">
                Giao dịch <strong>{formatCurrency(displayAmount)}</strong> đã được xác nhận. Màn hình máy tính của bạn sẽ tự động mở khóa học trong giây lát.
              </p>
            </div>
          ) : doneState === 'failed' ? (
            <div className="py-6 text-center space-y-3">
              <XCircle className="h-14 w-14 text-rose-500 mx-auto" />
              <h2 className="text-lg font-bold text-foreground">Giao dịch đã hủy</h2>
              <p className="text-sm text-muted-foreground">
                Giao dịch đã được hủy trên thiết bị di động.
              </p>
            </div>
          ) : (
            <>
              <div className="rounded-2xl bg-muted/50 p-4 space-y-2.5 text-sm">
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Đơn hàng</span>
                  <span className="font-semibold text-right text-foreground">
                    {info?.course_title || orderInfo}
                  </span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-muted-foreground">Mã giao dịch</span>
                  <span className="font-mono text-xs text-foreground">{transactionId}</span>
                </div>
                <div className="border-t border-border/70 pt-2.5 flex justify-between items-center">
                  <span className="font-medium text-foreground">Số tiền thanh toán</span>
                  <span className="text-xl font-extrabold text-primary tabular-nums">
                    {formatCurrency(displayAmount)}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-2 text-xs text-muted-foreground bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 rounded-xl px-3 py-2">
                <ShieldCheck className="h-4 w-4 shrink-0" />
                <span>Giao dịch đã được ký xác thực HMAC-SHA256.</span>
              </div>

              <div className="space-y-2.5">
                <Button
                  className="w-full h-12 text-base font-bold"
                  onClick={() => handleConfirm('success')}
                  disabled={submitting !== null}
                >
                  {submitting === 'success' ? 'Đang xác nhận...' : 'Xác nhận thanh toán'}
                </Button>
                <Button
                  variant="outline"
                  className="w-full h-11"
                  onClick={() => handleConfirm('cancel')}
                  disabled={submitting !== null}
                >
                  {submitting === 'cancel' ? 'Đang hủy...' : 'Hủy giao dịch'}
                </Button>
              </div>
            </>
          )}
        </div>
      </Card>
    </div>
  )
}
