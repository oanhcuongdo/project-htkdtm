'use client'

import { useEffect, useState } from 'react'
import { useRouter, usePathname } from 'next/navigation'
import { dashboardApi } from '../../services/api'
import {
  Home,
  BookOpen,
  FileText,
  Layers,
  Compass,
  GraduationCap,
  Flame,
  MessagesSquare,
  Sparkles,
  ChevronDown,
  ChevronRight,
  FileCheck2,
  ClipboardCheck,
  Wand2,
} from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import { Avatar } from '../ui/Avatar'
import { cn } from '../../utils/cn'

interface NavItem {
  id: string
  label: string
  icon: typeof Home
  path: string
}

const primaryNavItems: NavItem[] = [
  { id: 'dashboard', label: 'Tổng quan', icon: Home, path: '/app/student/dashboard' },
  { id: 'courses', label: 'Khóa học của tôi', icon: BookOpen, path: '/app/student/courses' },
  { id: 'browse', label: 'Khám phá', icon: Compass, path: '/app/student/browse' },
  { id: 'friends-chat', label: 'Trò chuyện', icon: MessagesSquare, path: '/app/student/friends-chat' },
]

const roadmapNavItems: NavItem[] = [
  { id: 'intake-test', label: 'Kiểm tra đầu vào', icon: ClipboardCheck, path: '/app/student/intake-test' },
  { id: 'recommendations', label: 'Gợi ý khóa học', icon: Sparkles, path: '/app/student/recommendations' },
  { id: 'roadmap', label: 'Lộ trình kỹ năng', icon: GraduationCap, path: '/app/student/roadmap' },
]

const aiToolNavItems: NavItem[] = [
  { id: 'quiz', label: 'Trắc nghiệm AI', icon: BookOpen, path: '/app/student/quiz' },
  { id: 'flashcards', label: 'Thẻ ghi nhớ', icon: Layers, path: '/app/student/flashcards' },
  { id: 'essay', label: 'Chấm bài luận', icon: FileCheck2, path: '/app/student/essay' },
  { id: 'documents', label: 'Tài liệu', icon: FileText, path: '/app/student/documents' },
]

export function StudentSidebar() {
  const router = useRouter()
  const pathname = usePathname() ?? ''
  const user = useAppStore((s) => s.auth.user)!
  const [stats, setStats] = useState<{ streak_days?: number; daily_goal_percent?: number } | null>(null)

  const isInGroup = (items: NavItem[]) =>
    items.some((item) => pathname === item.path || pathname.startsWith(`${item.path}/`))

  const [roadmapOpen, setRoadmapOpen] = useState(() => isInGroup(roadmapNavItems))
  const [toolsOpen, setToolsOpen] = useState(() => isInGroup(aiToolNavItems))

  useEffect(() => {
    let isMounted = true
    dashboardApi.getMyDashboard()
      .then((res) => {
        if (isMounted && res.data?.stats) {
          setStats(res.data.stats)
        }
      })
      .catch(() => {
        // Silently fallback if not available
      })
    return () => {
      isMounted = false
    }
  }, [])

  const renderNavButton = (item: NavItem, compact = false) => {
    const active = pathname === item.path || pathname.startsWith(`${item.path}/`)
    const Icon = item.icon
    return (
      <button
        key={item.id}
        type="button"
        onClick={() => router.push(item.path)}
        className={cn(
          'group relative flex items-center gap-2.5 rounded-xl text-left text-sm font-medium transition-colors duration-150',
          compact ? 'px-3 py-2 text-[13px]' : 'px-3 py-2.5',
          active
            ? 'bg-primary/10 text-primary font-semibold'
            : 'text-foreground/80 dark:text-slate-200 hover:bg-muted/80 hover:text-foreground'
        )}
      >
        {active && (
          <span className="absolute left-0 top-1/2 -translate-y-1/2 h-4 w-1 rounded-r-full bg-primary" />
        )}
        <Icon
          className={cn(
            'shrink-0 transition-colors',
            compact ? 'h-3.5 w-3.5' : 'h-4 w-4',
            active ? 'text-primary' : 'text-muted-foreground group-hover:text-foreground'
          )}
        />
        <span className="flex-1 truncate">{item.label}</span>
      </button>
    )
  }

  const renderAccordion = (
    label: string,
    Icon: typeof Sparkles,
    items: NavItem[],
    open: boolean,
    toggle: () => void,
  ) => {
    const groupActive = isInGroup(items)
    const expanded = open || groupActive
    return (
      <div className="flex flex-col gap-0.5">
        <button
          type="button"
          onClick={toggle}
          aria-expanded={expanded}
          className={cn(
            'flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors duration-150',
            groupActive
              ? 'text-primary font-semibold bg-primary/5'
              : 'text-foreground/80 dark:text-slate-200 hover:bg-muted/80 hover:text-foreground'
          )}
        >
          <Icon className={cn('h-4 w-4 shrink-0', groupActive ? 'text-primary' : 'text-muted-foreground')} />
          <span className="flex-1 truncate">{label}</span>
          <ChevronDown
            className={cn(
              'h-3.5 w-3.5 text-muted-foreground transition-transform duration-200',
              expanded && 'rotate-180'
            )}
          />
        </button>
        {expanded && (
          <div className="ml-3 flex flex-col gap-0.5 border-l border-border/70 pl-2.5 py-0.5">
            {items.map((item) => renderNavButton(item, true))}
          </div>
        )}
      </div>
    )
  }

  const streakDays = stats?.streak_days ?? 1
  const goalPercent = stats?.daily_goal_percent ?? 50

  return (
    <div className="flex h-full flex-col gap-4 font-body">
      {/* Compact Profile Row */}
      <button
        type="button"
        onClick={() => router.push('/app/student/profile')}
        className="group flex items-center gap-3 rounded-2xl border border-border/70 bg-surface-elevated p-2.5 text-left hover:border-primary/40 transition-colors"
      >
        <Avatar src={user.avatar_url ?? undefined} fallback={user.initials} size="sm" status="online" />
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-foreground truncate group-hover:text-primary transition-colors">
            {user.name}
          </p>
          <p className="text-2xs text-muted-foreground">Học viên</p>
        </div>
      </button>

      {/* Simplified Navigation */}
      <nav className="flex-1 flex flex-col gap-1 overflow-y-auto scrollbar-thin pr-0.5">
        {primaryNavItems.map((item) => renderNavButton(item))}

        <div className="my-2 border-t border-border/60" />

        {renderAccordion('Lộ trình AI', Sparkles, roadmapNavItems, roadmapOpen, () => setRoadmapOpen((v) => !v))}
        {renderAccordion('Công cụ học AI', Wand2, aiToolNavItems, toolsOpen, () => setToolsOpen((v) => !v))}
      </nav>

      {/* Clickable Personal Streak Card -> Leaderboard */}
      <button
        type="button"
        onClick={() => router.push('/app/student/streak')}
        className={cn(
          'group w-full rounded-2xl border px-3.5 py-3 text-left space-y-2 transition-all duration-150',
          pathname.startsWith('/app/student/streak')
            ? 'border-amber-500/60 bg-amber-500/10 shadow-xs'
            : 'border-border/70 bg-gradient-to-br from-amber-500/[0.06] via-orange-500/[0.04] to-surface-elevated hover:border-amber-500/50 hover:shadow-xs'
        )}
      >
        <div className="flex items-center justify-between text-xs">
          <span className="inline-flex items-center gap-1.5 font-bold text-amber-600 dark:text-amber-400">
            <Flame className="h-4 w-4 text-amber-500" />
            {`Chuỗi ${streakDays} ngày`}
          </span>
          <span className="text-2xs font-semibold text-muted-foreground">{`${goalPercent}%`}</span>
        </div>
        <div className="h-1.5 w-full bg-muted rounded-full overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-amber-500 to-primary rounded-full transition-all duration-500"
            style={{ width: `${Math.min(100, Math.max(5, goalPercent))}%` }}
          />
        </div>
        <div className="flex items-center justify-between text-2xs text-muted-foreground">
          <span>Bảng xếp hạng học tập</span>
          <ChevronRight className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400 transition-transform group-hover:translate-x-0.5" />
        </div>
      </button>
    </div>
  )
}
