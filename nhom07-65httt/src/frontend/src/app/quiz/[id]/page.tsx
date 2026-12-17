'use client'

import { ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { QuizTaking } from '@/views/QuizTaking'

export default function QuizTakingRoutePage() {
  return (
    <ProtectedRoute>
      <QuizTaking />
    </ProtectedRoute>
  )
}
