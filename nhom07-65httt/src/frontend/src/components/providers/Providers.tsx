'use client'

import dynamic from 'next/dynamic'
import { usePathname } from 'next/navigation'
import { useEffect, type ReactNode } from 'react'
import { ErrorBoundary } from '../common/ErrorBoundary'
import { ThemeProvider } from '../ui/ThemeProvider'
import { ToastContainer } from '../ui/Toast'
import { useAppStore } from '../../stores/appStore'
import { setRateLimitListener } from '../../services/api'

const FloatingAiBot = dynamic(
  () => import('../ai/FloatingAiBot').then((module) => module.FloatingAiBot),
  { ssr: false }
)

function AppFloatingAiBot() {
  const pathname = usePathname() ?? ''
  const user = useAppStore((state) => state.auth.user)

  if (!user || !pathname.startsWith('/app') || pathname.startsWith('/app/student/chat')) {
    return null
  }

  return <FloatingAiBot />
}

export function Providers({ children }: { children: ReactNode }) {
  const restoreSession = useAppStore((s) => s.auth.restoreSession)

  useEffect(() => {
    setRateLimitListener((msg) => {
      useAppStore.getState().toasts.add({
        type: 'error',
        title: 'Rate Limited',
        message: msg,
      })
    })
    restoreSession()
  }, [restoreSession])

  const appContent = (
    <ThemeProvider>
      <ErrorBoundary>
        {children}
        <AppFloatingAiBot />
        <ToastContainer />
      </ErrorBoundary>
    </ThemeProvider>
  )

  return appContent
}
