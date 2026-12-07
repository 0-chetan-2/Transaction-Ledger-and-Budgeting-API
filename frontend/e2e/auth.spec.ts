import {
  test,
  expect,
  createRunScopedIdentity,
  type RunScopedIdentity,
} from "./fixtures";
import type { Page } from "@playwright/test";

const appBaseURL = "http://localhost:5173";

// Auth requests contain credentials and responses contain JWTs; keep them out of failure traces.
test.use({ trace: "off" });

async function fillRegistrationForm(page: Page, identity: RunScopedIdentity) {
  await page.getByLabel("Username").fill(identity.username);
  await page.getByLabel("Email address").fill(identity.email);
  await page.getByLabel("Password").fill(identity.password);
}

async function registerAccount(page: Page, identity: RunScopedIdentity) {
  await page.goto("/register");
  await fillRegistrationForm(page, identity);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(`${appBaseURL}/`);
  await expect(page.getByText(identity.email, { exact: true })).toBeVisible();
}

async function signOut(page: Page) {
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
}

test.describe("authentication workflows", () => {
  test("registers, restores the session after reload, accesses a protected route, and logs out", async ({
    page,
    runScopedIdentity,
  }) => {
    await registerAccount(page, runScopedIdentity);

    const hasAccessToken = await page.evaluate(() =>
      Boolean(localStorage.getItem("access_token")),
    );
    expect(hasAccessToken).toBe(true);

    await page.reload();
    await expect(page.getByText(runScopedIdentity.email, { exact: true })).toBeVisible();

    await page.goto("/transactions");
    await expect(page).toHaveURL(/\/transactions$/);
    await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
    await expect(page.getByText(runScopedIdentity.email, { exact: true })).toBeVisible();

    await signOut(page);
    const tokenRemainsAfterLogout = await page.evaluate(() =>
      Boolean(localStorage.getItem("access_token")),
    );
    expect(tokenRemainsAfterLogout).toBe(false);

    await page.goto("/transactions");
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  });

  test("rejects an invalid email through native form validation", async ({ page }) => {
    const identity = createRunScopedIdentity("invalid-email");
    await page.goto("/register");
    await page.getByLabel("Username").fill(identity.username);
    const email = page.getByLabel("Email address");
    await email.fill("not-an-email");
    await page.getByLabel("Password").fill(identity.password);
    await page.getByRole("button", { name: "Create account" }).click();

    const emailHasTypeMismatch = await email.evaluate(
      (input: HTMLInputElement) => input.validity.typeMismatch,
    );
    expect(emailHasTypeMismatch).toBe(true);
    await expect(page).toHaveURL(/\/register$/);
  });

  test("requires all registration fields", async ({ page }) => {
    await page.goto("/register");
    await page.getByRole("button", { name: "Create account" }).click();

    for (const label of ["Username", "Email address", "Password"]) {
      const fieldIsMissing = await page.getByLabel(label).evaluate(
        (input: HTMLInputElement) => input.validity.valueMissing,
      );
      expect(fieldIsMissing, `${label} should be required`).toBe(true);
    }
    await expect(page).toHaveURL(/\/register$/);
  });

  test("rejects a password shorter than the registration minimum", async ({ page }) => {
    const identity = createRunScopedIdentity("short-password");
    await page.goto("/register");
    await page.getByLabel("Username").fill(identity.username);
    await page.getByLabel("Email address").fill(identity.email);
    const password = page.getByLabel("Password");
    await password.fill("short");
    await page.getByRole("button", { name: "Create account" }).click();

    const passwordIsTooShort = await password.evaluate(
      (input: HTMLInputElement) => input.validity.tooShort,
    );
    expect(passwordIsTooShort).toBe(true);
    await expect(page).toHaveURL(/\/register$/);
  });

  test("rejects duplicate email registration", async ({ page, runScopedIdentity }) => {
    await registerAccount(page, runScopedIdentity);
    await signOut(page);

    await page.goto("/register");
    await page.getByLabel("Username").fill(`${runScopedIdentity.username}_second`);
    await page.getByLabel("Email address").fill(runScopedIdentity.email);
    await page.getByLabel("Password").fill(runScopedIdentity.password);
    await page.getByRole("button", { name: "Create account" }).click();

    await expect(page.getByText("Email already registered", { exact: true })).toBeVisible();
    await expect(page).toHaveURL(/\/register$/);
  });

  test("requires email and password on login", async ({ page }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: "Sign in" }).click();

    for (const label of ["Email address", "Password"]) {
      const fieldIsMissing = await page.getByLabel(label).evaluate(
        (input: HTMLInputElement) => input.validity.valueMissing,
      );
      expect(fieldIsMissing, `${label} should be required`).toBe(true);
    }
    await expect(page).toHaveURL(/\/login$/);
  });

  test("shows the API's invalid-credentials response", async ({ page, runScopedIdentity }) => {
    await page.goto("/login");
    await page.getByLabel("Email address").fill(runScopedIdentity.email);
    await page.getByLabel("Password").fill(runScopedIdentity.password);
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page.getByText("Email or password is invalid", { exact: true })).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
  });

  test("logs in with a registered account and navigates to the dashboard", async ({
    page,
    runScopedIdentity,
  }) => {
    await registerAccount(page, runScopedIdentity);
    await signOut(page);

    await page.getByLabel("Email address").fill(runScopedIdentity.email);
    await page.getByLabel("Password").fill(runScopedIdentity.password);
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page).toHaveURL(`${appBaseURL}/`);
    await expect(page.getByText(runScopedIdentity.email, { exact: true })).toBeVisible();
  });

  test("keeps two registered users' sessions independent", async ({ browser }, testInfo) => {
    const identityA = createRunScopedIdentity(`${testInfo.testId}-user-a`);
    const identityB = createRunScopedIdentity(`${testInfo.testId}-user-b`);
    const contextA = await browser.newContext({ baseURL: appBaseURL });
    const contextB = await browser.newContext({ baseURL: appBaseURL });
    const pageA = await contextA.newPage();
    const pageB = await contextB.newPage();

    try {
      await registerAccount(pageA, identityA);
      await registerAccount(pageB, identityB);

      await signOut(pageA);
      await expect(pageB.getByText(identityB.email, { exact: true })).toBeVisible();

      await pageB.reload();
      await expect(pageB.getByText(identityB.email, { exact: true })).toBeVisible();

      await pageA.goto("/budgets");
      await expect(pageA).toHaveURL(/\/login$/);
    } finally {
      await Promise.all([contextA.close(), contextB.close()]);
    }
  });
});
