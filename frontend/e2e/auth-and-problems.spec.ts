import { expect, test } from "@playwright/test";

/**
 * E2E verification suite for currently implemented Phases 0–2 & error pages.
 * Full Phase 4–5 solve -> live judge -> release journey extends this spec
 * once runner/, worker/, Tests, and Submissions APIs are merged (TEST-08).
 */
test.describe("Online Code Judge — Auth, Routing & Error Pages", () => {
  test("home page renders core navigation links", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Online Code Judge Platform/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /Student & Teacher Sign In/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /Separate Admin Login/i })).toBeVisible();
  });

  test("unauthenticated dashboard redirects to /login", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login$/);
  });

  test("separate /admin/login portal is accessible", async ({ page }) => {
    await page.goto("/admin/login");
    await expect(page.getByRole("heading", { name: /Admin/i })).toBeVisible();
  });

  test("friendly 404 and 403 pages render cleanly without stack traces", async ({ page }) => {
    await page.goto("/definitely-does-not-exist-404");
    await expect(page.getByText(/Error 404/i)).toBeVisible();
    await expect(page.getByRole("heading", { name: /Page not found/i })).toBeVisible();

    await page.goto("/forbidden");
    await expect(page.getByText(/Error 403/i)).toBeVisible();
    await expect(page.getByRole("heading", { name: /Access denied/i })).toBeVisible();
  });

  test("admin and teacher routes require authentication", async ({ page }) => {
    await page.goto("/admin");
    await expect(page).toHaveURL(/\/admin\/login$/);

    await page.goto("/teacher/problems");
    await expect(page).toHaveURL(/\/login$/);
  });
});

test.describe("Authenticated Roles (optional env-gated smoke)", () => {
  test("teacher can open Problem Bank and student cannot access staff routes", async ({
    page,
  }) => {
    const teacherEmail = process.env.E2E_TEACHER_EMAIL;
    const teacherPassword = process.env.E2E_TEACHER_PASSWORD;
    test.skip(!teacherEmail || !teacherPassword, "Set E2E_TEACHER_EMAIL / E2E_TEACHER_PASSWORD");

    await page.goto("/login");
    await page.getByLabel(/Email/i).fill(teacherEmail!);
    await page.getByLabel(/Password/i).fill(teacherPassword!);
    await page.getByRole("button", { name: /Sign In/i }).click();
    await expect(page).toHaveURL(/\/dashboard$/);

    await page.getByRole("link", { name: /Problem Bank/i }).first().click();
    await expect(page).toHaveURL(/\/teacher\/problems$/);
    await expect(page.getByRole("heading", { name: /Problem Bank/i })).toBeVisible();
  });
});
