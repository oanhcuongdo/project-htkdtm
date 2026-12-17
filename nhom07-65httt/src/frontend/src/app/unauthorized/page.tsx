'use client'

import { Suspense } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { ArrowLeft, Home, LogIn, ShieldAlert } from 'lucide-react'
import { useAppStore } from '@/stores/appStore'
import { getDefaultDashboardByRole, normalizeRole } from '@/components/auth/ProtectedRoute'

const ROLE_LABELS: Record<string, string> = {
  admin: 'Quản trị viên (Admin)',
  staff: 'Nhân sự vận hành (Staff)',
  lecturer: 'Giảng viên',
  student: 'Học viên',
}

function formatRoleLabel(role?: string | null): string {
  const normalized = normalizeRole(role)
  if (!normalized) return 'Chưa xác định'
  return ROLE_LABELS[normalized] ?? normalized
}

function sanitizeInternalPath(rawPath?: string | null): string | null {
  const trimmed = rawPath?.trim() ?? ''
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.startsWith('/\\')) {
    return null
  }
  return trimmed
}

function UnauthorizedContent() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const user = useAppStore((s) => s.auth.user)
  const isAuthenticated = useAppStore((s) => s.auth.isAuthenticated)

  const safeFrom = sanitizeInternalPath(searchParams?.get('from'))
  const rawRequired = searchParams?.get('required')?.trim() ?? ''
  const requiredRoles = Array.from(
    new Set(
      rawRequired
        .split(',')
        .map((r) => normalizeRole(r))
        .filter(Boolean)
    )
  )

  const hasSession = Boolean(isAuthenticated && user)
  const currentRoleLabel = hasSession ? formatRoleLabel(user?.role) : 'Chưa đăng nhập'
  const dashboardHref = getDefaultDashboardByRole(hasSession ? user?.role : null)
  const switchAccountHref = safeFrom ? `/login?redirect=${encodeURIComponent(safeFrom)}` : '/login'

  return (
    <main className="min-h-screen bg-background text-foreground flex items-center justify-center px-4 py-12">
      <div className="max-w-lg w-full rounded-2xl border border-border bg-surface-elevated p-6 sm:p-8 text-center shadow-soft space-y-6">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-destructive/10 text-destructive">
          <ShieldAlert className="h-7 w-7" />
        </div>

        <div className="space-y-2">
          <p className="text-xs font-bold uppercase tracking-widest text-destructive">
            403 · Không có quyền truy cập
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Bạn không có quyền xem trang này
          </h1>
          <p className="text-sm text-muted-foreground leading-relaxed">
            Tài khoản hiện tại không thuộc vai trò được phép truy cập khu vực này. Vui lòng chọn một hướng điều hướng bên dưới.
          </p>
        </div>

        <div className="rounded-xl border border-border/80 bg-muted/40 p-4 text-left text-xs space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-muted-foreground font-medium">Vai trò hiện tại:</span>
            <span className="font-semibold text-foreground">{currentRoleLabel}</span>
          </div>
          {requiredRoles.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-muted-foreground font-medium">Vai trò được phép:</span>
              <span className="font-semibold text-primary">
                {requiredRoles.map((r) => formatRoleLabel(r)).join(', ')}
              </span>
            </div>
          )}
          {safeFrom && (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-muted-foreground font-medium">Đường dẫn vừa truy cập:</span>
              <code className="rounded bg-background px-2 py-0.5 font-mono text-[11px] text-foreground border border-border/60 break-all">
                {safeFrom}
              </code>
            </div>
          )}
        </div>

        <div className="flex flex-col sm:flex-row flex-wrap items-center justify-center gap-2.5 pt-1">
          <Link
            href={dashboardHref}
            className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground shadow-sm hover:opacity-95 transition"
          >
            <Home className="h-4 w-4" />
            <span>Về trang chính của tôi</span>
          </Link>
          <button
            type="button"
            onClick={() => router.back()}
            className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl border border-border bg-background px-4 py-2.5 text-sm font-semibold text-foreground hover:bg-muted transition"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>Quay lại trang trước</span>
          </button>
          <Link
            href={switchAccountHref}
            className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl border border-border bg-background px-4 py-2.5 text-sm font-semibold text-foreground hover:bg-muted transition"
          >
            <LogIn className="h-4 w-4" />
            <span>Đăng nhập tài khoản khác</span>
          </Link>
        </div>
      </div>
    </main>
  )
}

export default function UnauthorizedRoutePage() {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-background flex items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        </main>
      }
    >
      <UnauthorizedContent />
    </Suspense>
  )
}
