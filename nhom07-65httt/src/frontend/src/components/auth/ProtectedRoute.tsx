'use client'

import { useEffect, type ReactNode } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { useAppStore } from '../../stores/appStore'

interface ProtectedRouteProps {
  children: ReactNode
  allowedRoles?: string[]
}

export type RouteAccessDecision =
  | 'loading'
  | 'allow'
  | 'redirect_login'
  | 'redirect_unauthorized'

export interface RouteAccessInput {
  isAuthenticated: boolean
  isLoading: boolean
  userRole?: string | null
  allowedRoles?: string[]
  currentPath?: string | null
}

export interface RouteAccessResult {
  decision: RouteAccessDecision
  redirectTo: string | null
}

/** Chuẩn hóa tên vai trò giữa Backend SmartEdu (STUDENT/INSTRUCTOR/ADMIN/STAFF) và FE cũ */
export function normalizeRole(role?: string | null): string {
  const normalized = role?.trim().toLowerCase() ?? ''
  if (normalized === 'instructor') return 'lecturer'
  return normalized
}

export function getDefaultDashboardByRole(role?: string | null): string {
  const normalized = normalizeRole(role)
  if (normalized === 'admin' || normalized === 'staff') {
    return '/app/admin'
  }
  if (normalized === 'lecturer') {
    return '/app/lecturer/dashboard'
  }
  if (normalized === 'student') {
    return '/app/student/dashboard'
  }
  return '/login'
}

function sanitizeInternalPath(path?: string | null): string | null {
  const trimmed = path?.trim() ?? ''
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.startsWith('/\\')) {
    return null
  }
  return trimmed
}

export function evaluateRouteAccess(input: RouteAccessInput): RouteAccessResult {
  if (input.isLoading) {
    return { decision: 'loading', redirectTo: null }
  }

  const safePath = sanitizeInternalPath(input.currentPath)

  if (!input.isAuthenticated) {
    const redirectTo =
      safePath && !safePath.startsWith('/login')
        ? `/login?redirect=${encodeURIComponent(safePath)}`
        : '/login'
    return { decision: 'redirect_login', redirectTo }
  }

  const normalizedAllowed = Array.from(
    new Set((input.allowedRoles ?? []).map((r) => normalizeRole(r)).filter(Boolean))
  )

  if (normalizedAllowed.length === 0) {
    return { decision: 'allow', redirectTo: null }
  }

  const currentRole = normalizeRole(input.userRole)
  if (!currentRole || !normalizedAllowed.includes(currentRole)) {
    const params = new URLSearchParams()
    if (safePath && !safePath.startsWith('/unauthorized')) {
      params.set('from', safePath)
    }
    params.set('required', normalizedAllowed.join(','))
    return {
      decision: 'redirect_unauthorized',
      redirectTo: `/unauthorized?${params.toString()}`,
    }
  }

  return { decision: 'allow', redirectTo: null }
}

function RouteGuardLoading({ message }: { message: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex h-screen w-screen items-center justify-center bg-background"
    >
      <div className="flex flex-col items-center gap-3">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        <p className="text-xs text-muted-foreground animate-pulse">{message}</p>
      </div>
    </div>
  )
}

export function ProtectedRoute({ children, allowedRoles }: ProtectedRouteProps) {
  const isAuthenticated = useAppStore((s) => s.auth.isAuthenticated)
  const isLoadingUser = useAppStore((s) => s.auth.isLoadingUser)
  const user = useAppStore((s) => s.auth.user)
  const router = useRouter()
  const pathname = usePathname()

  const { decision, redirectTo } = evaluateRouteAccess({
    isAuthenticated: Boolean(isAuthenticated && user),
    isLoading: isLoadingUser,
    userRole: user?.role,
    allowedRoles,
    currentPath: pathname,
  })

  useEffect(() => {
    if ((decision === 'redirect_login' || decision === 'redirect_unauthorized') && redirectTo) {
      router.replace(redirectTo)
    }
  }, [decision, redirectTo, router])

  if (decision !== 'allow') {
    return (
      <RouteGuardLoading
        message={
          decision === 'loading'
            ? 'Đang kiểm tra quyền truy cập...'
            : 'Đang chuyển hướng đến trang phù hợp...'
        }
      />
    )
  }

  return <>{children}</>
}

export function RoleRoute({ children, allowedRoles }: ProtectedRouteProps) {
  const isAuthenticated = useAppStore((s) => s.auth.isAuthenticated)
  const isLoadingUser = useAppStore((s) => s.auth.isLoadingUser)
  const user = useAppStore((s) => s.auth.user)
  const router = useRouter()
  const pathname = usePathname()

  const { decision, redirectTo } = evaluateRouteAccess({
    isAuthenticated: Boolean(isAuthenticated && user),
    isLoading: isLoadingUser,
    userRole: user?.role,
    allowedRoles,
    currentPath: pathname,
  })

  useEffect(() => {
    if ((decision === 'redirect_login' || decision === 'redirect_unauthorized') && redirectTo) {
      router.replace(redirectTo)
    }
  }, [decision, redirectTo, router])

  if (decision !== 'allow') {
    return (
      <RouteGuardLoading
        message={
          decision === 'loading'
            ? 'Đang tải không gian làm việc...'
            : 'Đang chuyển hướng đến trang phù hợp...'
        }
      />
    )
  }

  return <>{children}</>
}
