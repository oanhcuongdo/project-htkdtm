'use client'

import { useState, useEffect, useMemo, useCallback, useRef } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { CheckCircle2, XCircle, RefreshCw } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { paymentsApi } from '../services/api'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Spinner } from '../components/ui/Spinner'
import { useAppStore } from '../stores/appStore'
import { formatCurrency } from '../utils/formatCurrency'

export function MockPaymentGateway() {
  const searchParams = useSearchParams()
  const router = useRouter()

  const method = (searchParams?.get('method') || 'vnpay').toLowerCase()
  const transactionId = searchParams?.get('transaction_id') || ''
  const amountStr = searchParams?.get('amount') || '0'
  const amount = parseInt(amountStr, 10) || 0
  const orderInfo = searchParams?.get('order_info') || 'Thanh toán khóa học'
  const mockToken = searchParams?.get('token') || ''

  const [timeLeft, setTimeLeft] = useState(900) // 15 minutes
  const [copied, setCopied] = useState(false)
  const [activeTab, setActiveTab] = useState<'qr' | 'atm'>('qr')
  const [paymentResult, setPaymentResult] = useState<'waiting' | 'success' | 'failed'>('waiting')
  const [checkingNow, setCheckingNow] = useState(false)
  const hasRedirectedRef = useRef(false)

  const isLoadingUser = useAppStore((s) => s.auth.isLoadingUser)
  const isAuthenticated = useAppStore((s) => s.auth.isAuthenticated)
  const addToast = useAppStore((s) => s.toasts.add)
  const isExpired = timeLeft <= 0

  const isMoMo = method === 'momo'
  const brandName = isMoMo ? 'MoMo' : 'VNPAY-QR'
  const brandColor = isMoMo ? 'text-pink-600' : 'text-blue-600'
  const brandBg = isMoMo ? 'bg-pink-600' : 'bg-blue-600'

  const qrOrigin = useMemo(() => {
    const configured = (process.env.NEXT_PUBLIC_PAYMENT_QR_ORIGIN || '').trim().replace(/\/+$/, '')
    if (configured) return configured
    if (typeof window !== 'undefined') return window.location.origin
    return ''
  }, [])

  const mobileConfirmUrl = useMemo(() => {
    if (!qrOrigin || !transactionId) return ''
    const params = new URLSearchParams({
      transaction_id: transactionId,
      amount: String(amount),
      method,
      order_info: orderInfo,
      token: mockToken,
    })
    return `${qrOrigin}/payment/mobile-confirm?${params.toString()}`
  }, [qrOrigin, transactionId, amount, method, orderInfo, mockToken])

  const redirectToReturn = useCallback(
    (outcome: 'success' | 'cancel' | 'fail') => {
      if (outcome === 'success') {
        const query = new URLSearchParams({
          vnp_ResponseCode: '00',
          resultCode: '0',
          vnp_TxnRef: transactionId,
          orderId: transactionId,
          payment_id: transactionId,
        })
        router.push(`/payment/return?${query.toString()}`)
      } else if (outcome === 'cancel') {
        const query = new URLSearchParams({
          vnp_ResponseCode: '24',
          resultCode: '1006',
          vnp_TxnRef: transactionId,
          orderId: transactionId,
          payment_id: transactionId,
        })
        router.push(`/payment/return?${query.toString()}`)
      } else {
        const query = new URLSearchParams({
          vnp_ResponseCode: '99',
          resultCode: '1005',
          vnp_TxnRef: transactionId,
          orderId: transactionId,
          payment_id: transactionId,
        })
        router.push(`/payment/return?${query.toString()}`)
      }
    },
    [router, transactionId],
  )

  const handleStatusResolution = useCallback(
    (statusValue: string) => {
      if (hasRedirectedRef.current) return
      if (statusValue === 'paid' || statusValue === 'completed') {
        hasRedirectedRef.current = true
        setPaymentResult('success')
        addToast({
          type: 'success',
          title: 'Thanh toán thành công',
          message: 'Đã xác nhận thanh toán. Đang chuyển bạn vào khóa học...',
        })
        redirectToReturn('success')
      } else if (statusValue === 'failed' || statusValue === 'cancelled') {
        hasRedirectedRef.current = true
        setPaymentResult('failed')
        addToast({
          type: 'error',
          title: 'Giao dịch chưa hoàn tất',
          message: 'Giao dịch đã bị hủy hoặc không thành công.',
        })
        redirectToReturn('fail')
      }
    },
    [addToast, redirectToReturn],
  )

  const checkPaymentStatus = useCallback(async () => {
    if (!transactionId || hasRedirectedRef.current) return
    if (isAuthenticated) {
      const res = await paymentsApi.getStatus(transactionId)
      handleStatusResolution(res.data.status)
    } else if (mockToken) {
      const res = await paymentsApi.getMockInfo(transactionId, mockToken)
      handleStatusResolution(res.data.status)
    }
  }, [transactionId, isAuthenticated, mockToken, handleStatusResolution])

  // Poll payment status immediately and every 1.5s once auth hydration completes
  useEffect(() => {
    if (!transactionId || isExpired || isLoadingUser || paymentResult !== 'waiting') return
    if (!isAuthenticated && !mockToken) return
    let active = true
    const poll = async () => {
      if (!active || hasRedirectedRef.current) return
      try {
        await checkPaymentStatus()
      } catch {
        // Ignore transient network errors while polling
      }
    }
    void poll()
    const interval = setInterval(() => {
      void poll()
    }, 1500)
    const handleFocus = () => {
      if (document.visibilityState === 'visible') {
        void poll()
      }
    }
    window.addEventListener('focus', handleFocus)
    document.addEventListener('visibilitychange', handleFocus)
    return () => {
      active = false
      clearInterval(interval)
      window.removeEventListener('focus', handleFocus)
      document.removeEventListener('visibilitychange', handleFocus)
    }
  }, [transactionId, isExpired, isLoadingUser, isAuthenticated, mockToken, paymentResult, checkPaymentStatus])

  const handleManualCheck = async () => {
    setCheckingNow(true)
    try {
      await checkPaymentStatus()
    } catch {
      addToast({
        type: 'error',
        title: 'Không thể kiểm tra',
        message: 'Chưa thể kết nối máy chủ để kiểm tra giao dịch.',
      })
    } finally {
      setCheckingNow(false)
    }
  }

  useEffect(() => {
    if (timeLeft <= 0) return
    const timer = setInterval(() => {
      setTimeLeft((prev) => (prev > 0 ? prev - 1 : 0))
    }, 1000)
    return () => clearInterval(timer)
  }, [timeLeft])

  const formatCountdown = (secs: number) => {
    const m = Math.floor(secs / 60).toString().padStart(2, '0')
    const s = (secs % 60).toString().padStart(2, '0')
    return `${m}:${s}`
  }

  const handleCopyTxn = () => {
    if (!transactionId) return
    navigator.clipboard.writeText(transactionId)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-900 py-10 px-4 sm:px-6 flex flex-col justify-center items-center">
      <div className="max-w-lg w-full">
        {/* Centered Payment Details & QR */}
        <Card className="p-6 border shadow-lg bg-white dark:bg-slate-800 space-y-6">
          {/* Header */}
          <div className="flex items-center justify-between border-b pb-4">
            <div className="flex items-center gap-2">
              <div className={`w-9 h-9 rounded-lg flex items-center justify-center font-bold text-white shadow ${brandBg}`}>
                {isMoMo ? 'M' : 'V'}
              </div>
              <div>
                <h1 className={`font-bold text-lg leading-tight ${brandColor}`}>
                  {brandName}
                </h1>
                <p className="text-xs text-muted-foreground">Cổng thanh toán điện tử mô phỏng</p>
              </div>
            </div>
            <div className="text-right">
              <div className="text-xs text-muted-foreground">Thời gian còn lại</div>
              <div className="font-mono text-sm font-semibold text-rose-600">
                ⏱ {formatCountdown(timeLeft)}
              </div>
            </div>
          </div>

          {/* Amount Box */}
          <div className="bg-slate-100 dark:bg-slate-700/50 p-4 rounded-xl flex items-center justify-between">
            <span className="text-sm font-medium text-slate-600 dark:text-slate-300">Tổng tiền:</span>
            <span className="text-2xl font-black text-slate-900 dark:text-white tabular-nums">
              {formatCurrency(amount)}
            </span>
          </div>

          {/* Method Tabs */}
          <div className="flex rounded-lg bg-slate-100 dark:bg-slate-700/50 p-1 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setActiveTab('qr')}
              className={`flex-1 py-2 text-center rounded-md transition ${
                activeTab === 'qr'
                  ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm'
                  : 'text-slate-500 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              Quét mã QR {brandName}
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('atm')}
              className={`flex-1 py-2 text-center rounded-md transition ${
                activeTab === 'atm'
                  ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm'
                  : 'text-slate-500 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              Thẻ ATM nội địa (NCB Demo)
            </button>
          </div>

          {paymentResult === 'success' ? (
            <div className="py-8 text-center space-y-3">
              <CheckCircle2 className="h-14 w-14 text-emerald-500 mx-auto animate-bounce" />
              <h2 className="text-xl font-bold text-emerald-600 dark:text-emerald-400">
                Thanh toán thành công!
              </h2>
              <p className="text-sm text-muted-foreground">
                Hệ thống đã ghi nhận giao dịch {formatCurrency(amount)}. Đang chuyển sang trang xác nhận...
              </p>
              <Button onClick={() => redirectToReturn('success')} className="mt-2">
                Vào trang xác nhận ngay
              </Button>
            </div>
          ) : paymentResult === 'failed' ? (
            <div className="py-8 text-center space-y-3">
              <XCircle className="h-14 w-14 text-rose-500 mx-auto" />
              <h2 className="text-xl font-bold text-rose-600 dark:text-rose-400">
                Giao dịch đã hủy
              </h2>
              <p className="text-sm text-muted-foreground">
                Đang chuyển về trang kết quả thanh toán...
              </p>
            </div>
          ) : activeTab === 'qr' ? (
            <div className="text-center space-y-4 py-2">
              {/* Real Scannable QR Frame */}
              <div className="relative inline-block p-4 bg-white border-2 border-dashed border-slate-300 rounded-2xl shadow-inner">
                {mobileConfirmUrl ? (
                  <QRCodeSVG
                    value={mobileConfirmUrl}
                    size={192}
                    level="M"
                    bgColor="#ffffff"
                    fgColor={isMoMo ? '#9d174d' : '#1e3a8a'}
                    includeMargin={false}
                  />
                ) : (
                  <div className="w-48 h-48 flex items-center justify-center">
                    <Spinner size="md" />
                  </div>
                )}
                <div
                  className={`absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full px-2.5 py-1 text-[11px] font-bold text-white shadow-md ${brandBg}`}
                >
                  {isMoMo ? 'MoMo' : 'VNPAY'}
                </div>
              </div>
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground max-w-xs mx-auto">
                  Dùng camera điện thoại (cùng Wi-Fi) quét mã QR để mở trang xác nhận {brandName}. Máy tính sẽ tự động chuyển trang sau khi bạn xác nhận.
                </p>
                <div className="flex flex-wrap items-center justify-center gap-3">
                  {mobileConfirmUrl && (
                    <a
                      href={mobileConfirmUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-block text-[11px] font-medium text-primary hover:underline"
                    >
                      Mở trang xác nhận QR trong tab mới ↗
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => void handleManualCheck()}
                    disabled={checkingNow}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600 dark:text-slate-300 hover:text-primary disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3 w-3 ${checkingNow ? 'animate-spin' : ''}`} />
                    {checkingNow ? 'Đang kiểm tra...' : 'Kiểm tra trạng thái'}
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-slate-50 dark:bg-slate-900 border rounded-xl p-4 space-y-3 text-xs">
              <div className="font-semibold text-slate-700 dark:text-slate-200">
                Thông tin thẻ thử nghiệm VNPAY Sandbox:
              </div>
              <div className="grid grid-cols-2 gap-2 text-slate-600 dark:text-slate-400">
                <div>Ngân hàng: <span className="font-medium text-slate-900 dark:text-white">NCB</span></div>
                <div>Tên chủ thẻ: <span className="font-medium text-slate-900 dark:text-white">NGUYEN VAN A</span></div>
                <div>Số thẻ: <span className="font-mono text-slate-900 dark:text-white">9704198526191432198</span></div>
                <div>Ngày phát hành: <span className="font-mono text-slate-900 dark:text-white">07/15</span></div>
                <div>Mã OTP: <span className="font-mono text-slate-900 dark:text-white">123456</span></div>
              </div>
            </div>
          )}

          {/* Order Details Accordion / Summary */}
          <div className="border-t pt-4 space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Nội dung:</span>
              <span className="font-medium text-right max-w-xs truncate">{orderInfo}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-muted-foreground">Mã đơn hàng:</span>
              <button
                type="button"
                onClick={handleCopyTxn}
                className="font-mono text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
              >
                {transactionId ? `${transactionId.slice(0, 16)}...` : 'N/A'}
                <span>{copied ? '✓ Đã chép' : '📋'}</span>
              </button>
            </div>
          </div>

          <div className="border-t pt-4">
            <Button
              type="button"
              variant="ghost"
              className="w-full text-xs text-muted-foreground hover:text-slate-900"
              onClick={() => router.back()}
            >
              ← Quay lại trang trước
            </Button>
          </div>
        </Card>
      </div>
    </div>
  )
}
export default MockPaymentGateway
