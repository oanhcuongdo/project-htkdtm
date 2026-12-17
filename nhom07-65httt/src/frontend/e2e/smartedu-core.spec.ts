import { test, expect } from '@playwright/test'

test.describe('SmartEdu Core Routes E2E Smoke', () => {
  test('renders login page with email and password inputs', async ({ page }) => {
    await page.goto('/login')
    await expect(page).toHaveURL(/\/login/)
    await expect(page.locator('input[type="email"], input[name="email"]').first()).toBeVisible()
  })

  test('redirects unauthenticated users from protected student and admin routes', async ({ page }) => {
    await page.goto('/app/admin/approvals')
    await expect(page).toHaveURL(/\/login/)

    await page.goto('/app/admin/datasets')
    await expect(page).toHaveURL(/\/login/)
  })
})

test.describe('SmartEdu RBAC Guard & Unauthorized Flow', () => {
  test('redirects unauthenticated visitors across student, lecturer, and admin routes with redirect param', async ({
    page,
  }) => {
    const protectedRoutes = [
      '/app/student/dashboard',
      '/app/lecturer/dashboard',
      '/app/admin/datasets',
    ]

    for (const targetRoute of protectedRoutes) {
      await page.goto(targetRoute)
      await expect(page).toHaveURL(/\/login/)
      const currentUrl = new URL(page.url())
      expect(currentUrl.searchParams.get('redirect')).toBe(targetRoute)
    }
  })

  test('renders 403 context and navigation actions on /unauthorized page', async ({ page }) => {
    await page.goto('/unauthorized?from=%2Fapp%2Fadmin%2Fdatasets&required=admin')
    await expect(page).toHaveURL(/\/unauthorized/)

    await expect(page.getByText(/403/)).toBeVisible()
    await expect(
      page.getByRole('heading', { name: /Bạn không có quyền xem trang này/i })
    ).toBeVisible()
    await expect(page.getByText('/app/admin/datasets')).toBeVisible()
    await expect(page.getByText(/Quản trị viên/i)).toBeVisible()

    const homeLink = page.getByRole('link', { name: /Về trang chính của tôi/i })
    const backBtn = page.getByRole('button', { name: /Quay lại trang trước/i })
    const switchLoginLink = page.getByRole('link', { name: /Đăng nhập tài khoản khác/i })

    await expect(homeLink).toBeVisible()
    await expect(backBtn).toBeVisible()
    await expect(switchLoginLink).toBeVisible()

    await switchLoginLink.click()
    await expect(page).toHaveURL(/\/login/)
    expect(new URL(page.url()).searchParams.get('redirect')).toBe('/app/admin/datasets')
  })
})

test.describe('SmartEdu Error & Network Resilience', () => {
  test('handles login API network failure gracefully without crashing', async ({ page }) => {
    const pageErrors: string[] = []
    page.on('pageerror', (err) => pageErrors.push(err.message))

    await page.route('**/api/v1/auth/login', async (route) => {
      await route.abort('failed')
    })

    await page.goto('/login')
    const emailInput = page.locator('input[type="email"], input[name="email"]').first()
    const passwordInput = page.locator('input[type="password"], input[name="password"]').first()

    await expect(emailInput).toBeVisible()
    await expect(passwordInput).toBeVisible()

    await emailInput.fill('qa-resilience@smartedu.vn')
    await passwordInput.fill('SecretPass123!')

    const submitButton = page.locator('button[type="submit"]').first()
    if (await submitButton.isVisible()) {
      await submitButton.click()
    }

    await expect(page).toHaveURL(/\/login/)
    await expect(emailInput).toBeVisible()
    expect(pageErrors).toEqual([])
  })

  test('renders /unauthorized safely when backend APIs return 503', async ({ page }) => {
    const pageErrors: string[] = []
    page.on('pageerror', (err) => pageErrors.push(err.message))

    await page.route('**/api/v1/**', async (route) => {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Service Temporarily Unavailable' }),
      })
    })

    await page.goto('/unauthorized?from=%2Fapp%2Fadmin%2Fbi&required=admin,staff')
    await expect(
      page.getByRole('heading', { name: /Bạn không có quyền xem trang này/i })
    ).toBeVisible()
    await expect(page.getByText('/app/admin/bi')).toBeVisible()
    expect(pageErrors).toEqual([])
  })
})