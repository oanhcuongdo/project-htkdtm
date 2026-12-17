'use client'

import { useEffect, useState } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { enrollmentsApi, paymentsApi } from '../services/api'
import { Spinner } from '../components/ui/Spinner'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { useAppStore } from '../stores/appStore'

export function PaymentReturn() {
  const searchParams = useSearchParams()
  const router = useRouter()
  const user = useAppStore((state) => state.auth.user)
  const [status, setStatus] = useState<'loading' | 'success' | 'failed' | 'pending'>('loading')
  const [message, setMessage] = useState('')
  const [courseId, setCourseId] = useState<string | null>(null)

  const myCoursesPath = user?.role === 'lecturer' ? '/app/lecturer/courses' : '/app/student/courses'
  const browsePath = user?.role === 'lecturer' ? '/app/lecturer/dashboard' : '/app/student/browse'

  useEffect(() => {
    const paymentId = searchParams?.get('payment_id') || searchParams?.get('vnp_TxnRef') || searchParams?.get('orderId')
    const paymentData: Record<string, string> = {}
    searchParams?.forEach((value, key) => { paymentData[key] = value })

    const verifyPayment = async () => {
      if (!paymentId) {
        setStatus('failed')
        setMessage('Không tìm thấy thông tin thanh toán')
        return
      }

      try {
        const current = await paymentsApi.getStatus(paymentId)
        const courseIdFromPayment = current.data.course_id
        if (courseIdFromPayment) setCourseId(courseIdFromPayment)

        const paymentMethod = paymentData.vnp_SecureHash
          ? 'vnpay'
          : paymentData.signature
            ? 'momo'
            : null

        // The browser return URL is only a notification. Verify its signed
        // payload on the API before granting course access.
        if (paymentMethod && courseIdFromPayment) {
          try {
            await enrollmentsApi.confirmGatewayPayment(courseIdFromPayment, {
              transaction_id: paymentId,
              payment_method: paymentMethod,
              payment_data: paymentData,
            })
          } catch {
            // IPN may already have recorded success, or the signed callback
            // may represent a declined/cancelled payment. Read the DB state below.
          }
        }

        const latest = await paymentsApi.getStatus(paymentId)
        if (latest.data.course_id) setCourseId(latest.data.course_id)

        if (latest.data.status === 'paid' || latest.data.status === 'completed') {
          setStatus('success')
          setMessage('Thanh toán thành công! Bạn có thể bắt đầu học ngay.')
        } else if (latest.data.status === 'failed' || latest.data.status === 'cancelled') {
          setStatus('failed')
          setMessage('Giao dịch chưa thành công. Bạn có thể quay lại và thử thanh toán lại.')
        } else {
          setStatus('pending')
          setMessage('Đang chờ cổng thanh toán xác nhận. Vui lòng đợi một chút rồi kiểm tra lại; đừng thanh toán lần nữa khi giao dịch còn đang xử lý.')
        }
      } catch (err) {
        const axiosErr = err as { response?: { data?: { detail?: string } } }
        setStatus('pending')
        setMessage(axiosErr?.response?.data?.detail || 'Chưa thể xác minh trạng thái giao dịch. Hệ thống sẽ chỉ mở khóa học sau khi nhận xác nhận hợp lệ từ cổng thanh toán.')
      }
    }

    verifyPayment()
  }, [searchParams])

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-slate-50 dark:bg-slate-900">
      <Card className="max-w-md w-full p-8 text-center shadow-lg border">
        {status === 'loading' && (
          <>
            <Spinner className="w-12 h-12 mx-auto mb-4" />
            <h2 className="text-xl font-semibold mb-2">Đang xác minh thanh toán...</h2>
            <p className="text-muted-foreground">Vui lòng đợi trong giây lát</p>
          </>
        )}

        {status === 'success' && (
          <>
            <div className="w-16 h-16 rounded-full bg-green-100 dark:bg-green-950 text-green-600 flex items-center justify-center mx-auto mb-4">
              <span className="text-3xl">✓</span>
            </div>
            <h2 className="text-xl font-semibold mb-2 text-green-600">Thanh toán thành công!</h2>
            <p className="text-muted-foreground mb-6">{message}</p>
            <div className="flex flex-col sm:flex-row gap-3 justify-center">
              {courseId ? (
                <Button onClick={() => router.push(`/app/student/courses/${courseId}/learn`)}>
                  Vào học ngay
                </Button>
              ) : null}
              <Button
                variant={courseId ? 'outline' : 'primary'}
                onClick={() => router.push(myCoursesPath)}
              >
                Khóa học của tôi
              </Button>
              <Button variant="outline" onClick={() => router.push(browsePath)}>
                Khám phá thêm
              </Button>
            </div>
          </>
        )}

        {status === 'failed' && (
          <>
            <div className="w-16 h-16 rounded-full bg-red-100 dark:bg-red-950 text-red-600 flex items-center justify-center mx-auto mb-4">
              <span className="text-3xl">✗</span>
            </div>
            <h2 className="text-xl font-semibold mb-2 text-red-600">Thanh toán chưa hoàn tất</h2>
            <p className="text-muted-foreground mb-6">{message}</p>
            <div className="flex flex-col sm:flex-row gap-3 justify-center">
              <Button variant="outline" onClick={() => router.push(browsePath)}>
                Quay lại danh mục
              </Button>
              <Button onClick={() => router.push(myCoursesPath)}>
                Khóa học của tôi
              </Button>
            </div>
          </>
        )}

        {status === 'pending' && (
          <>
            <div className="w-16 h-16 rounded-full bg-amber-100 dark:bg-amber-950 text-amber-600 flex items-center justify-center mx-auto mb-4">
              <span className="text-3xl">…</span>
            </div>
            <h2 className="text-xl font-semibold mb-2">Đang chờ xác nhận thanh toán</h2>
            <p className="text-muted-foreground mb-6">{message}</p>
            <div className="flex flex-col sm:flex-row gap-3 justify-center">
              <Button onClick={() => window.location.reload()}>Kiểm tra lại</Button>
              <Button variant="outline" onClick={() => router.push(myCoursesPath)}>Khóa học của tôi</Button>
            </div>
          </>
        )}
      </Card>
    </div>
  )
}
