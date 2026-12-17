'use client'

import { useCallback, useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, RefreshCw, ScrollText, Search } from 'lucide-react'
import { adminApi } from '../../services/api'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { EmptyState } from '../../components/ui/EmptyState'
import { Input } from '../../components/ui/Input'
import { PageHeader } from '../../components/ui/PageHeader'
import { Skeleton } from '../../components/ui/Skeleton'
import { useToast } from '../../components/ui/useToast'

interface AuditLogItem {
  id: string
  actor_id: string | null
  actor_role: string | null
  action: string
  target_type: string
  target_id: string | null
  before_state: Record<string, unknown> | null
  after_state: Record<string, unknown> | null
  reason: string | null
  ip_address: string | null
  created_at: string | null
}

export function AdminAuditLogs() {
  const toast = useToast()
  const [items, setItems] = useState<AuditLogItem[]>([])
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [actionFilter, setActionFilter] = useState('')
  const [targetTypeFilter, setTargetTypeFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const pageSize = 20

  const fetchLogs = useCallback(async () => {
    setLoading(true)
    try {
      const res = await adminApi.listAuditLogs({
        page,
        page_size: pageSize,
        ...(actionFilter.trim() ? { action: actionFilter.trim() } : {}),
        ...(targetTypeFilter.trim() ? { target_type: targetTypeFilter.trim() } : {}),
      })
      const payload = res.data as {
        items?: AuditLogItem[]
        pagination?: { total?: number; total_pages?: number }
      }
      setItems(payload.items ?? [])
      setTotal(payload.pagination?.total ?? 0)
      setTotalPages(Math.max(1, payload.pagination?.total_pages ?? 1))
    } catch {
      toast({ type: 'error', title: 'Không thể tải nhật ký hệ thống (Audit Logs)' })
    } finally {
      setLoading(false)
    }
  }, [page, actionFilter, targetTypeFilter, toast])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void fetchLogs()
    }, actionFilter || targetTypeFilter ? 250 : 0)
    return () => window.clearTimeout(timer)
  }, [fetchLogs, actionFilter, targetTypeFilter])

  return (
    <div className="space-y-6 font-body">
      <PageHeader
        title="Nhật ký hệ thống (Audit Logs)"
        description="Truy vết toàn bộ thao tác quản trị, phân quyền, duyệt khóa học và phát hành dữ liệu."
        icon={<ScrollText className="text-primary" />}
        actions={
          <Button
            variant="outline"
            size="sm"
            loading={loading}
            onClick={() => void fetchLogs()}
            icon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Làm mới
          </Button>
        }
      />

      <Card padding="responsive" className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="flex-1 max-w-xs">
            <Input
              placeholder="Lọc theo hành động (VD: course.approve)..."
              value={actionFilter}
              onChange={(val) => {
                setActionFilter(val)
                setPage(1)
              }}
              prefixIcon={<Search className="h-4 w-4" />}
            />
          </div>
          <div className="flex-1 max-w-xs">
            <Input
              placeholder="Lọc đối tượng (VD: user, course, dataset)..."
              value={targetTypeFilter}
              onChange={(val) => {
                setTargetTypeFilter(val)
                setPage(1)
              }}
            />
          </div>
          <span className="text-xs text-muted-foreground sm:ml-auto">
            Tổng cộng: <strong className="text-foreground">{total}</strong> bản ghi
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/30 text-2xs font-semibold uppercase tracking-wider text-muted-foreground">
                <th className="py-2.5 px-4">Thời gian</th>
                <th className="py-2.5 px-4">Hành động</th>
                <th className="py-2.5 px-4">Đối tượng</th>
                <th className="py-2.5 px-4">Vai trò / IP</th>
                <th className="py-2.5 px-4">Lý do / Thay đổi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {loading ? (
                Array.from({ length: 5 }).map((_, idx) => (
                  <tr key={idx}>
                    <td className="py-3 px-4"><Skeleton width={110} height={14} /></td>
                    <td className="py-3 px-4"><Skeleton width={120} height={20} /></td>
                    <td className="py-3 px-4"><Skeleton width={90} height={14} /></td>
                    <td className="py-3 px-4"><Skeleton width={90} height={14} /></td>
                    <td className="py-3 px-4"><Skeleton width={180} height={14} /></td>
                  </tr>
                ))
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-10">
                    <EmptyState
                      icon={<ScrollText />}
                      title="Chưa có nhật ký nào khớp bộ lọc"
                      description="Các thao tác duyệt khóa học, phát hành dataset và thay đổi người dùng sẽ được tự động ghi nhận tại đây."
                    />
                  </td>
                </tr>
              ) : (
                items.map((log) => (
                  <tr key={log.id} className="hover:bg-muted/20 align-top">
                    <td className="py-3 px-4 whitespace-nowrap text-xs text-muted-foreground">
                      {log.created_at ? new Date(log.created_at).toLocaleString('vi-VN') : '—'}
                    </td>
                    <td className="py-3 px-4 whitespace-nowrap">
                      <Badge variant="primary" label={log.action} />
                    </td>
                    <td className="py-3 px-4 text-xs">
                      <div className="font-medium text-foreground">{log.target_type}</div>
                      {log.target_id && (
                        <div className="font-mono text-[11px] text-muted-foreground truncate max-w-[160px]" title={log.target_id}>
                          {log.target_id}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-4 text-xs">
                      <div className="uppercase font-medium text-foreground">{log.actor_role || 'system'}</div>
                      {log.ip_address && <div className="text-[11px] text-muted-foreground">{log.ip_address}</div>}
                    </td>
                    <td className="py-3 px-4 text-xs text-muted-foreground max-w-md">
                      {log.reason && <p className="text-foreground mb-1">{log.reason}</p>}
                      {log.after_state && (
                        <code className="block rounded bg-muted/60 px-2 py-1 text-[11px] break-all">
                          {JSON.stringify(log.after_state)}
                        </code>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-border pt-3 text-xs text-muted-foreground">
            <span>
              Trang {page} / {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                icon={<ChevronLeft className="h-4 w-4" />}
              >
                Trước
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                iconRight={<ChevronRight className="h-4 w-4" />}
              >
                Sau
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
