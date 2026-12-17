import { Suspense } from 'react'
import { MobilePaymentConfirm } from '@/views/MobilePaymentConfirm'

export default function MobilePaymentConfirmPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <MobilePaymentConfirm />
    </Suspense>
  )
}
