import { describe, expect, it } from 'vitest'
import {
  evaluateRouteAccess,
  getDefaultDashboardByRole,
  normalizeRole,
} from '../ProtectedRoute'

describe('ProtectedRoute RBAC helpers', () => {
  describe('getDefaultDashboardByRole', () => {
    it('returns the expected dashboard path for each valid role and falls back to /login', () => {
      expect(getDefaultDashboardByRole('admin')).toBe('/app/admin')
      expect(getDefaultDashboardByRole('staff')).toBe('/app/admin')
      expect(getDefaultDashboardByRole('lecturer')).toBe('/app/lecturer/dashboard')
      expect(getDefaultDashboardByRole('instructor')).toBe('/app/lecturer/dashboard')
      expect(getDefaultDashboardByRole('student')).toBe('/app/student/dashboard')

      expect(getDefaultDashboardByRole(undefined)).toBe('/login')
      expect(getDefaultDashboardByRole(null)).toBe('/login')
      expect(getDefaultDashboardByRole('')).toBe('/login')
      expect(getDefaultDashboardByRole('guest')).toBe('/login')
    })
  })

  describe('evaluateRouteAccess', () => {
    it('1) returns loading decision when authentication state is still loading', () => {
      expect(
        evaluateRouteAccess({
          isAuthenticated: false,
          isLoading: true,
          userRole: null,
          allowedRoles: ['admin'],
          currentPath: '/app/admin/datasets',
        })
      ).toEqual({
        decision: 'loading',
        redirectTo: null,
      })
    })

    it('2) returns redirect_login with encoded redirect path when unauthenticated', () => {
      expect(
        evaluateRouteAccess({
          isAuthenticated: false,
          isLoading: false,
          userRole: null,
          allowedRoles: ['admin'],
          currentPath: '/app/admin/datasets',
        })
      ).toEqual({
        decision: 'redirect_login',
        redirectTo: '/login?redirect=%2Fapp%2Fadmin%2Fdatasets',
      })

      // Unsafe or missing currentPath safely falls back to /login
      expect(
        evaluateRouteAccess({
          isAuthenticated: false,
          isLoading: false,
          currentPath: '//evil.example.com',
        })
      ).toEqual({
        decision: 'redirect_login',
        redirectTo: '/login',
      })

      expect(
        evaluateRouteAccess({
          isAuthenticated: false,
          isLoading: false,
          currentPath: '/login',
        })
      ).toEqual({
        decision: 'redirect_login',
        redirectTo: '/login',
      })
    })

    it('3) returns redirect_unauthorized with from and required query params on role mismatch', () => {
      const result = evaluateRouteAccess({
        isAuthenticated: true,
        isLoading: false,
        userRole: 'student',
        allowedRoles: ['admin', 'staff'],
        currentPath: '/app/admin/datasets',
      })

      expect(result.decision).toBe('redirect_unauthorized')
      expect(result.redirectTo).toBe('/unauthorized?from=%2Fapp%2Fadmin%2Fdatasets&required=admin%2Cstaff')
    })

    it('4) returns allow when authenticated user matches allowedRoles', () => {
      expect(
        evaluateRouteAccess({
          isAuthenticated: true,
          isLoading: false,
          userRole: 'admin',
          allowedRoles: ['admin', 'staff'],
          currentPath: '/app/admin/datasets',
        })
      ).toEqual({
        decision: 'allow',
        redirectTo: null,
      })
    })

    it('5) returns allow when allowedRoles is empty or omitted', () => {
      expect(
        evaluateRouteAccess({
          isAuthenticated: true,
          isLoading: false,
          userRole: 'student',
          allowedRoles: [],
          currentPath: '/app/student/profile',
        })
      ).toEqual({
        decision: 'allow',
        redirectTo: null,
      })

      expect(
        evaluateRouteAccess({
          isAuthenticated: true,
          isLoading: false,
          userRole: 'lecturer',
          currentPath: '/app/lecturer/dashboard',
        })
      ).toEqual({
        decision: 'allow',
        redirectTo: null,
      })
    })
  })

  describe('role normalization (case & whitespace)', () => {
    it('normalizes uppercase, mixed-case, and whitespace-padded roles safely', () => {
      expect(normalizeRole('  ADMIN  ')).toBe('admin')
      expect(normalizeRole('  InStRuCtOr ')).toBe('lecturer')
      expect(normalizeRole('  Student\t')).toBe('student')

      expect(getDefaultDashboardByRole('  ADMIN ')).toBe('/app/admin')
      expect(getDefaultDashboardByRole(' InStRuCtOr ')).toBe('/app/lecturer/dashboard')
      expect(getDefaultDashboardByRole('  STUDENT  ')).toBe('/app/student/dashboard')

      expect(
        evaluateRouteAccess({
          isAuthenticated: true,
          isLoading: false,
          userRole: '  INSTRUCTOR  ',
          allowedRoles: [' LECTURER '],
          currentPath: '/app/lecturer/courses',
        })
      ).toEqual({
        decision: 'allow',
        redirectTo: null,
      })
    })
  })
})
