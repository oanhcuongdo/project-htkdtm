'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import {
  BookOpen,
  FileText,
  Sparkles,
  ArrowRight,
  Clock,
  PlayCircle,
  TrendingUp,
  Compass,
  BrainCircuit,
  Flame,
  ClipboardCheck,
} from 'lucide-react'
import { useAppStore } from '../../stores/appStore'
import { useStudentDashboard } from '../../hooks/useStudentDashboard'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Skeleton } from '../../components/ui/Skeleton'
import { WeaknessRemediationWidget } from './WeaknessRemediationWidget'

function formatRelativeTime(dateStr: string, nowMs: number) {
  const diffMs = nowMs - new Date(dateStr).getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMins / 60)
  const diffDays = Math.floor(diffHours / 24)

  if (diffMins < 60) return `${Math.max(1, diffMins)} phút trước`
  if (diffHours < 24) return `${diffHours} giờ trước`
  if (diffDays < 7) return `${diffDays} ngày trước`
  return new Date(dateStr).toLocaleDateString('vi-VN')
}

export function StudentDashboard() {
  const router = useRouter()
  const user = useAppStore((s) => s.auth.user)
  const { courses, stats, recentActivity, loading, fetchDashboard } = useStudentDashboard()
  const [nowMs] = useState(() => Date.now())

  useEffect(() => {
    fetchDashboard()
  }, [fetchDashboard])

  const getGreeting = () => {
    const hr = new Date(nowMs).getHours()
    if (hr < 12) return 'Chào buổi sáng'
    if (hr < 18) return 'Chào buổi chiều'
    return 'Chào buổi tối'
  }

  const continueCourse = courses.find((c) => c.completion_percent < 100) || courses[0]
  const otherCourses = courses.filter((c) => c.course_id !== continueCourse?.course_id).slice(0, 3)

  const avgProgress = courses.length
    ? Math.round(courses.reduce((sum, c) => sum + (c.completion_percent ?? 0), 0) / courses.length)
    : 0

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-16 font-body animate-fade-in">
      {/* Block 1: Compact Greeting + 3 Key Metrics */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            {getGreeting()}, {user?.name?.split(' ')[0] || 'bạn'}
          </h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Tiếp tục lộ trình học tập của bạn hôm nay.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {continueCourse ? (
            <Button onClick={() => router.push(`/app/student/courses/${continueCourse.course_id}/learn`)}>
              <PlayCircle className="mr-2 h-4 w-4" />
              Tiếp tục học
            </Button>
          ) : (
            <Button onClick={() => router.push('/app/student/browse')}>
              <Compass className="mr-2 h-4 w-4" />
              Khám phá khóa học
            </Button>
          )}
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Card className="flex items-center gap-3.5 p-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <BookOpen className="h-5 w-5" />
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Khóa đang học</p>
            <p className="text-xl font-bold text-foreground">{stats?.total_enrolled ?? courses.length}</p>
          </div>
        </Card>

        <Card className="flex items-center gap-3.5 p-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
            <TrendingUp className="h-5 w-5" />
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Tiến độ trung bình</p>
            <p className="text-xl font-bold text-foreground">{avgProgress}%</p>
          </div>
        </Card>

        <Card className="flex items-center gap-3.5 p-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-500/10 text-amber-600 dark:text-amber-400">
            <Flame className="h-5 w-5" />
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Chuỗi học tập</p>
            <p className="text-xl font-bold text-foreground">{stats?.streak_days ?? 1} ngày</p>
          </div>
        </Card>
      </div>

      {/* Block 2: Main Learning Area (2/3 Courses + 1/3 Focus & Activity) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left: My Learning */}
        <div className="space-y-4 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-foreground">Khóa học của tôi</h2>
            {courses.length > 0 && (
              <button
                type="button"
                onClick={() => router.push('/app/student/courses')}
                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
              >
                Xem tất cả
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {loading ? (
            <Card className="p-5 space-y-3">
              <Skeleton className="h-5 w-2/3" />
              <Skeleton className="h-3 w-full" />
              <Skeleton className="h-9 w-36" />
            </Card>
          ) : continueCourse ? (
            <div className="space-y-3">
              {/* Featured Continue Course */}
              <Card className="p-5 border-primary/25 bg-gradient-to-br from-surface-elevated to-primary/[0.03]">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0 flex-1 space-y-2">
                    <span className="inline-block rounded-full bg-primary/10 px-2.5 py-0.5 text-2xs font-semibold text-primary">
                      Đang học gần nhất
                    </span>
                    <h3 className="text-lg font-bold text-foreground line-clamp-1">
                      {continueCourse.course_title}
                    </h3>
                    <div className="flex items-center gap-3">
                      <div className="h-2 flex-1 max-w-xs overflow-hidden rounded-full bg-muted">
                        <div
                          className="h-full rounded-full bg-primary transition-all duration-500"
                          style={{ width: `${Math.min(100, continueCourse.completion_percent)}%` }}
                        />
                      </div>
                      <span className="text-xs font-semibold text-muted-foreground">
                        {Math.round(continueCourse.completion_percent)}%
                      </span>
                    </div>
                  </div>
                  <Button
                    size="sm"
                    onClick={() => router.push(`/app/student/courses/${continueCourse.course_id}/learn`)}
                    className="shrink-0"
                  >
                    <PlayCircle className="mr-1.5 h-4 w-4" />
                    Vào học
                  </Button>
                </div>
              </Card>

              {/* Other Enrolled Courses (max 3) */}
              {otherCourses.length > 0 && (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {otherCourses.map((course) => (
                    <Card
                      key={course.course_id}
                      onClick={() => router.push(`/app/student/courses/${course.course_id}/learn`)}
                      className="cursor-pointer p-4 hover:border-primary/40 transition-colors"
                    >
                      <p className="font-semibold text-sm text-foreground line-clamp-1">
                        {course.course_title}
                      </p>
                      <div className="mt-2.5 flex items-center gap-2">
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                          <div
                            className="h-full rounded-full bg-primary"
                            style={{ width: `${Math.min(100, course.completion_percent)}%` }}
                          />
                        </div>
                        <span className="text-2xs font-medium text-muted-foreground">
                          {Math.round(course.completion_percent)}%
                        </span>
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <Card className="flex flex-col items-center justify-center p-8 text-center">
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                <BookOpen className="h-6 w-6" />
              </div>
              <h3 className="text-base font-semibold text-foreground">Bạn chưa đăng ký khóa học nào</h3>
              <p className="mt-1 max-w-sm text-sm text-muted-foreground">
                Khám phá danh mục khóa học hoặc làm bài kiểm tra đầu vào để AI gợi ý lộ trình phù hợp.
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                <Button size="sm" onClick={() => router.push('/app/student/browse')}>
                  <Compass className="mr-1.5 h-4 w-4" />
                  Khám phá khóa học
                </Button>
                <Button size="sm" variant="outline" onClick={() => router.push('/app/student/intake-test')}>
                  <ClipboardCheck className="mr-1.5 h-4 w-4" />
                  Kiểm tra đầu vào
                </Button>
              </div>
            </Card>
          )}
        </div>

        {/* Right: Focus & Recent Activity */}
        <div className="space-y-4">
          <WeaknessRemediationWidget />

          <Card className="p-4">
            <h3 className="text-sm font-semibold text-foreground">Hoạt động gần đây</h3>
            {recentActivity.length === 0 ? (
              <p className="mt-3 text-xs text-muted-foreground">
                Chưa có hoạt động nào. Hãy bắt đầu bài học đầu tiên của bạn!
              </p>
            ) : (
              <ul className="mt-3 space-y-2.5">
                {recentActivity.slice(0, 3).map((act, idx) => (
                  <li key={idx} className="flex items-start gap-2.5 text-xs">
                    <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                    <div className="min-w-0 flex-1">
                      <p className="text-foreground line-clamp-1">{act.title}</p>
                      <p className="text-2xs text-muted-foreground">{formatRelativeTime(act.created_at, nowMs)}</p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>

      {/* Block 3: 3 Clean Quick Shortcuts */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Card
          onClick={() => router.push('/app/student/recommendations')}
          className="group cursor-pointer p-4 hover:border-primary/40 transition-colors"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/10 text-purple-600 dark:text-purple-400">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground group-hover:text-primary transition-colors">
                  Gợi ý khóa học AI
                </p>
                <p className="text-xs text-muted-foreground">Khớp kỹ năng & mục tiêu</p>
              </div>
            </div>
            <ArrowRight className="h-4 w-4 text-muted-foreground group-hover:translate-x-0.5 transition-transform" />
          </div>
        </Card>

        <Card
          onClick={() => router.push('/app/student/quiz')}
          className="group cursor-pointer p-4 hover:border-primary/40 transition-colors"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/10 text-primary">
                <BrainCircuit className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground group-hover:text-primary transition-colors">
                  Luyện tập với AI
                </p>
                <p className="text-xs text-muted-foreground">Trắc nghiệm, Flashcards, Luận</p>
              </div>
            </div>
            <ArrowRight className="h-4 w-4 text-muted-foreground group-hover:translate-x-0.5 transition-transform" />
          </div>
        </Card>

        <Card
          onClick={() => router.push('/app/student/documents')}
          className="group cursor-pointer p-4 hover:border-primary/40 transition-colors"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-500/10 text-sky-600 dark:text-sky-400">
                <FileText className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground group-hover:text-primary transition-colors">
                  Tài liệu học tập
                </p>
                <p className="text-xs text-muted-foreground">Upload & hỏi đáp PDF cùng AI</p>
              </div>
            </div>
            <ArrowRight className="h-4 w-4 text-muted-foreground group-hover:translate-x-0.5 transition-transform" />
          </div>
        </Card>
      </div>
    </div>
  )
}
