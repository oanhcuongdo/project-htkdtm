'use client'

import { useEffect, useRef, useState } from 'react'
import { api } from '../../services/api'
import { PageHeader } from '../../components/ui/PageHeader'
import { Card } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { cn } from '../../utils/cn'

const DASHBOARDS = [
  { key: 'd1', label: 'Dataset & Nguồn cung' },
  { key: 'd2', label: 'Kinh doanh & Vận hành' },
  { key: 'd3', label: 'Đào tạo & AI' },
] as const

interface EmbedInfo {
  superset_url: string
  dashboard_id: string
  guest_token: string
}

type DashboardKey = (typeof DASHBOARDS)[number]['key']

export function AdminBI() {
  const [active, setActive] = useState<DashboardKey>('d1')
  const [reloadKey, setReloadKey] = useState(0)
  const requestKey = `${active}:${reloadKey}`
  const [requestState, setRequestState] = useState<{ key: string; error: string | null }>({
    key: '',
    error: null,
  })
  const [supersetUrl, setSupersetUrl] = useState<string | null>(null)
  const currentState = requestState.key === requestKey ? requestState : null
  const loading = currentState === null
  const error = currentState?.error ?? null
  const mountRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    if (mountRef.current) mountRef.current.innerHTML = ''

    void (async () => {
      try {
        const response = await api.get<EmbedInfo>(`/admin/bi/embed?dashboard=${active}`)
        if (cancelled || !mountRef.current) return
        setSupersetUrl(response.data.superset_url)

        const { embedDashboard } = await import('@superset-ui/embedded-sdk')
        if (cancelled || !mountRef.current) return
        await embedDashboard({
          id: response.data.dashboard_id,
          supersetDomain: response.data.superset_url,
          mountPoint: mountRef.current,
          fetchGuestToken: async () => response.data.guest_token,
          dashboardUiConfig: { hideTitle: true, hideChartControls: false },
        })

        const iframe = mountRef.current.querySelector('iframe')
        if (iframe) {
          iframe.style.width = '100%'
          iframe.style.height = '100%'
          iframe.style.minHeight = '75vh'
          iframe.style.border = '0'
        }
        if (!cancelled) setRequestState({ key: requestKey, error: null })
      } catch (cause: unknown) {
        if (cancelled) return
        if (mountRef.current) mountRef.current.innerHTML = ''

        const response = (cause as {
          response?: { status?: number; data?: { detail?: string } }
        })?.response
        const detail = response?.data?.detail
        const message = response?.status === 503
          ? detail || 'Superset chưa được cấu hình hoặc chưa khởi động trên máy chủ.'
          : response?.status === 502
            ? 'API không kết nối được tới Superset. Kiểm tra dịch vụ Superset và cấu hình SUPERSET_URL.'
            : response?.status === 404
              ? 'Không tìm thấy dashboard trong Superset. Kiểm tra bước khởi tạo dashboard D1, D2, D3.'
              : detail || 'Không thể tải dashboard Superset. Hãy kiểm tra trạng thái Superset rồi thử tải lại.'
        setRequestState({ key: requestKey, error: message })
      }
    })()

    return () => {
      cancelled = true
    }
  }, [active, reloadKey, requestKey])

  return (
    <div className="space-y-4">
      <PageHeader title="BI Analytics" description="Dashboard phân tích dữ liệu (chỉ dành cho quản trị viên)" />
      <div className="flex flex-wrap gap-2">
        {DASHBOARDS.map((dashboard) => (
          <Button
            key={dashboard.key}
            size="sm"
            variant={active === dashboard.key ? 'primary' : 'secondary'}
            onClick={() => setActive(dashboard.key)}
          >
            {dashboard.label}
          </Button>
        ))}
        <Button size="sm" variant="ghost" onClick={() => setReloadKey((key) => key + 1)}>
          Tải lại
        </Button>
        {supersetUrl && (
          <a
            href={supersetUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-muted"
          >
            Mở Superset ↗
          </a>
        )}
      </div>
      <Card className="relative min-h-[75vh] overflow-hidden p-0">
        {loading && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-background/80 backdrop-blur-xs">
            <p className="text-sm text-muted-foreground">Đang kết nối tới Superset...</p>
          </div>
        )}
        {error && <p role="alert" className="p-6 text-sm text-red-500">{error}</p>}
        <div ref={mountRef} className={cn('h-[75vh] w-full', error && 'hidden')} />
      </Card>
    </div>
  )
}
