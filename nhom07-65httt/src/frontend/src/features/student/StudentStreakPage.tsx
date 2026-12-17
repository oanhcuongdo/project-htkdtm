'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  Flame,
  Trophy,
  Award,
  Users,
  Globe,
  CheckCircle2,
  BookOpen,
  Crown,
  Sparkles,
} from 'lucide-react'
import { dashboardApi, type StreakLeaderboardResponse, type StreakLeaderboardEntry } from '../../services/api'
import { Card } from '../../components/ui/Card'
import { Button } from '../../components/ui/Button'
import { Avatar } from '../../components/ui/Avatar'
import { Skeleton } from '../../components/ui/Skeleton'
import { cn } from '../../utils/cn'

function getInitials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('') || 'HV'
}

export function StudentStreakPage() {
  const router = useRouter()
  const [scope, setScope] = useState<'global' | 'friends'>('global')
  const [reloadKey, setReloadKey] = useState(0)
  const requestKey = `${scope}:${reloadKey}`
  const [requestState, setRequestState] = useState<{
    key: string
    data: StreakLeaderboardResponse | null
    error: string | null
  }>({
    key: '',
    data: null,
    error: null,
  })
  const loading = requestState.key !== requestKey
  const data = requestState.data
  const error = loading ? null : requestState.error

  useEffect(() => {
    let cancelled = false
    dashboardApi
      .getStreakLeaderboard(scope, 20)
      .then((res) => {
        if (!cancelled) {
          setRequestState({ key: requestKey, data: res.data, error: null })
        }
      })
      .catch(() => {
        if (!cancelled) {
          setRequestState((prev) => ({
            key: requestKey,
            data: prev.data,
            error: 'Không thể tải bảng xếp hạng chuỗi học tập. Vui lòng thử lại.',
          }))
        }
      })
    return () => {
      cancelled = true
    }
  }, [scope, requestKey])

  const me = data?.me
  const leaderboard = data?.leaderboard ?? []
  const top3 = leaderboard.slice(0, 3)
  const rest = leaderboard.slice(3)
  const isMeInTopList = leaderboard.some((entry) => entry.is_current_user)

  const renderPodiumCard = (entry: StreakLeaderboardEntry, medal: 'gold' | 'silver' | 'bronze') => {
    const styles = {
      gold: {
        ring: 'border-amber-400/60 bg-gradient-to-b from-amber-500/10 to-surface-elevated',
        badge: 'bg-amber-500 text-white',
        icon: 'text-amber-500',
      },
      silver: {
        ring: 'border-slate-400/50 bg-gradient-to-b from-slate-400/10 to-surface-elevated',
        badge: 'bg-slate-500 text-white',
        icon: 'text-slate-400',
      },
      bronze: {
        ring: 'border-orange-500/50 bg-gradient-to-b from-orange-500/10 to-surface-elevated',
        badge: 'bg-orange-600 text-white',
        icon: 'text-orange-500',
      },
    }[medal]

    return (
      <Card
        key={entry.user_id}
        className={cn(
          'relative flex flex-col items-center p-4 text-center transition-all',
          styles.ring,
          entry.is_current_user && 'ring-2 ring-primary/60'
        )}
      >
        <div className="mb-2 flex items-center gap-1">
          {medal === 'gold' && <Crown className={cn('h-4 w-4', styles.icon)} />}
          <span className={cn('rounded-full px-2 py-0.5 text-2xs font-bold', styles.badge)}>
            #{entry.rank}
          </span>
        </div>
        <Avatar
          src={entry.avatar_url ?? undefined}
          fallback={getInitials(entry.full_name)}
          size="md"
        />
        <p className="mt-2 max-w-full truncate text-sm font-bold text-foreground">
          {entry.full_name}
          {entry.is_current_user && <span className="ml-1 text-2xs text-primary">(Bạn)</span>}
        </p>
        <div className="mt-1.5 inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-xs font-bold text-amber-600 dark:text-amber-400">
          <Flame className="h-3.5 w-3.5 text-amber-500" />
          {entry.current_streak} ngày
        </div>
        <p className="mt-1 text-2xs text-muted-foreground">
          {entry.weekly_activities} hoạt động / 7 ngày
        </p>
      </Card>
    )
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 pb-16 font-body animate-fade-in">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Chuỗi học tập & Bảng xếp hạng
          </h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Duy trì ít nhất 1 hoạt động học mỗi ngày (theo giờ Việt Nam) để giữ lửa và leo hạng.
          </p>
        </div>
        <Button size="sm" onClick={() => router.push('/app/student/courses')}>
          <BookOpen className="mr-1.5 h-4 w-4" />
          Vào học hôm nay
        </Button>
      </div>

      {error && (
        <Card className="border-destructive/40 bg-destructive/5 p-4 text-sm text-destructive flex items-center justify-between">
          <span>{error}</span>
          <Button size="sm" variant="outline" onClick={() => setReloadKey((k) => k + 1)}>
            Thử lại
          </Button>
        </Card>
      )}

      {/* Block 1: Personal Streak & 7-day Calendar */}
      {loading && !data ? (
        <Card className="p-6 space-y-4">
          <Skeleton className="h-8 w-48" />
          <div className="grid grid-cols-7 gap-2">
            {Array.from({ length: 7 }).map((_, i) => (
              <Skeleton key={i} className="h-16 rounded-xl" />
            ))}
          </div>
        </Card>
      ) : me && data ? (
        <Card className="p-5 sm:p-6 border-amber-500/25 bg-gradient-to-br from-amber-500/[0.06] via-surface-elevated to-surface">
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex items-center gap-4">
              <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-amber-500 to-orange-500 text-white shadow-md">
                <Flame className="h-8 w-8" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-3xl font-extrabold text-foreground">
                    {me.current_streak} ngày
                  </span>
                  {me.active_today ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Đã giữ lửa hôm nay
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-600 dark:text-amber-400">
                      <Sparkles className="h-3.5 w-3.5" />
                      Chưa học hôm nay
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  Kỷ lục dài nhất: <strong className="text-foreground">{me.longest_streak} ngày</strong>
                  {' · '}Hạng hiện tại: <strong className="text-foreground">#{me.rank} / {data.total_students}</strong>
                  {' · '}{me.weekly_activities} hoạt động tuần này
                </p>
              </div>
            </div>

            {/* 7-day calendar */}
            <div className="grid grid-cols-7 gap-2">
              {data.week_days.map((day) => (
                <div
                  key={day.date}
                  className={cn(
                    'flex flex-col items-center justify-center rounded-xl border px-2.5 py-2 text-center transition-colors',
                    day.active
                      ? 'border-amber-500/40 bg-amber-500/15 text-amber-700 dark:text-amber-300'
                      : 'border-border/70 bg-muted/30 text-muted-foreground',
                    day.is_today && 'ring-2 ring-primary/50'
                  )}
                >
                  <span className="text-2xs font-semibold">{day.label}</span>
                  <Flame
                    className={cn(
                      'mt-1 h-4 w-4',
                      day.active ? 'text-amber-500 fill-amber-500' : 'text-muted-foreground/30'
                    )}
                  />
                </div>
              ))}
            </div>
          </div>
        </Card>
      ) : null}

      {/* Block 2: Leaderboard (Global / Friends) */}
      <div className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <Trophy className="h-5 w-5 text-amber-500" />
            <h2 className="text-lg font-bold text-foreground">Bảng xếp hạng học viên</h2>
          </div>

          <div className="inline-flex rounded-xl border border-border bg-muted/40 p-1">
            <button
              type="button"
              onClick={() => setScope('global')}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors',
                scope === 'global'
                  ? 'bg-background text-foreground shadow-xs'
                  : 'text-muted-foreground hover:text-foreground'
              )}
            >
              <Globe className="h-3.5 w-3.5" />
              Toàn hệ thống
            </button>
            <button
              type="button"
              onClick={() => setScope('friends')}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors',
                scope === 'friends'
                  ? 'bg-background text-foreground shadow-xs'
                  : 'text-muted-foreground hover:text-foreground'
              )}
            >
              <Users className="h-3.5 w-3.5" />
              Bạn bè
            </button>
          </div>
        </div>

        {loading && !data ? (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-40 rounded-2xl" />
            ))}
          </div>
        ) : leaderboard.length === 0 ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">
            Chưa có dữ liệu bảng xếp hạng.
          </Card>
        ) : (
          <>
            {/* Top 3 Podium */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {top3[0] && renderPodiumCard(top3[0], 'gold')}
              {top3[1] && renderPodiumCard(top3[1], 'silver')}
              {top3[2] && renderPodiumCard(top3[2], 'bronze')}
            </div>

            {/* Ranks 4..20 */}
            {rest.length > 0 && (
              <Card className="divide-y divide-border/60 overflow-hidden">
                {rest.map((entry) => (
                  <div
                    key={entry.user_id}
                    className={cn(
                      'flex items-center justify-between gap-3 px-4 py-3 text-sm',
                      entry.is_current_user && 'bg-primary/5 font-semibold'
                    )}
                  >
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="w-7 text-center text-xs font-bold text-muted-foreground">
                        #{entry.rank}
                      </span>
                      <Avatar
                        src={entry.avatar_url ?? undefined}
                        fallback={getInitials(entry.full_name)}
                        size="sm"
                      />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-foreground">
                          {entry.full_name}
                          {entry.is_current_user && (
                            <span className="ml-1.5 text-2xs font-semibold text-primary">(Bạn)</span>
                          )}
                        </p>
                        <p className="text-2xs text-muted-foreground">
                          Kỷ lục {entry.longest_streak} ngày · {entry.weekly_activities} hoạt động tuần này
                        </p>
                      </div>
                    </div>
                    <div className="inline-flex shrink-0 items-center gap-1 rounded-full bg-amber-500/10 px-2.5 py-1 text-xs font-bold text-amber-600 dark:text-amber-400">
                      <Flame className="h-3.5 w-3.5 text-amber-500" />
                      {entry.current_streak} ngày
                    </div>
                  </div>
                ))}
              </Card>
            )}

            {/* Pinned self row if outside Top 20 */}
            {me && !isMeInTopList && (
              <Card className="border-primary/40 bg-primary/5 px-4 py-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="w-8 text-center text-xs font-bold text-primary">#{me.rank}</span>
                  <Avatar
                    src={me.avatar_url ?? undefined}
                    fallback={getInitials(me.full_name)}
                    size="sm"
                  />
                  <div>
                    <p className="text-sm font-semibold text-foreground">{me.full_name} (Bạn)</p>
                    <p className="text-2xs text-muted-foreground">
                      Kỷ lục {me.longest_streak} ngày · {me.weekly_activities} hoạt động tuần này
                    </p>
                  </div>
                </div>
                <div className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-1 text-xs font-bold text-amber-600 dark:text-amber-400">
                  <Flame className="h-3.5 w-3.5 text-amber-500" />
                  {me.current_streak} ngày
                </div>
              </Card>
            )}

            {scope === 'friends' && leaderboard.length <= 1 && (
              <p className="text-center text-xs text-muted-foreground">
                Kết nối thêm bạn bè trong mục{' '}
                <button
                  type="button"
                  onClick={() => router.push('/app/student/friends-chat')}
                  className="font-semibold text-primary hover:underline"
                >
                  Trò chuyện
                </button>{' '}
                để cùng nhau đua chuỗi học tập!
              </p>
            )}
          </>
        )}
      </div>

      {/* Block 3: Milestone Badges */}
      {data && (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <Award className="h-5 w-5 text-primary" />
            <h2 className="text-lg font-bold text-foreground">Huy hiệu cột mốc</h2>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {data.milestones.map((m) => (
              <Card
                key={m.days}
                className={cn(
                  'p-4 space-y-2.5 transition-all',
                  m.unlocked
                    ? 'border-amber-500/40 bg-gradient-to-br from-amber-500/10 to-surface-elevated'
                    : 'opacity-75'
                )}
              >
                <div className="flex items-center justify-between">
                  <div
                    className={cn(
                      'flex h-9 w-9 items-center justify-center rounded-xl',
                      m.unlocked
                        ? 'bg-amber-500 text-white shadow-xs'
                        : 'bg-muted text-muted-foreground'
                    )}
                  >
                    <Flame className="h-4 w-4" />
                  </div>
                  <span className="text-xs font-bold text-foreground">{m.days} ngày</span>
                </div>
                <div>
                  <p className="text-xs font-semibold text-foreground">{m.title}</p>
                  <p className="text-2xs text-muted-foreground">
                    {m.unlocked ? 'Đã mở khóa' : `Tiến độ ${m.progress_percent}%`}
                  </p>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className={cn(
                      'h-full rounded-full transition-all duration-500',
                      m.unlocked ? 'bg-amber-500' : 'bg-primary/60'
                    )}
                    style={{ width: `${m.progress_percent}%` }}
                  />
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
