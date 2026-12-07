import type { Page, Response } from "@playwright/test";
import {
  createRunScopedIdentity,
  expect,
  test,
  type RunScopedIdentity,
} from "./fixtures";
import type {
  CategoryAnalyticsResponse,
  MonthlyAnalyticsResponse,
} from "../src/types/analytics";

const appBaseURL = "http://localhost:5173";
const reportMonth = 4;
const reportYear = 2025;

// Use the canonical financial timezone and keep auth tokens out of traces.
test.use({ trace: "off", timezoneId: "Asia/Kolkata" });

type TransactionDraft = {
  amount: string;
  type: "income" | "expense";
  category: string;
  description: string;
  date: string;
};

function isTransactionCreateResponse(response: Response): boolean {
  return new URL(response.url()).pathname === "/transactions/" &&
    response.request().method() === "POST";
}

function isMonthlyResponse(response: Response, year: number): boolean {
  const url = new URL(response.url());
  return url.pathname === "/analytics/monthly" &&
    response.request().method() === "GET" &&
    url.searchParams.get("year") === String(year);
}

function isCategoryResponse(response: Response, month: number, year: number): boolean {
  const url = new URL(response.url());
  return url.pathname === "/analytics/categories" &&
    response.request().method() === "GET" &&
    url.searchParams.get("month") === String(month) &&
    url.searchParams.get("year") === String(year);
}

async function registerAccount(page: Page, identity: RunScopedIdentity) {
  await page.goto("/register");
  await page.getByLabel("Username").fill(identity.username);
  await page.getByLabel("Email address").fill(identity.email);
  await page.getByLabel("Password").fill(identity.password);
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(page).toHaveURL(`${appBaseURL}/`);
  await expect(page.getByText(identity.email, { exact: true })).toBeVisible();
}

async function signOut(page: Page) {
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
}

async function login(page: Page, identity: RunScopedIdentity) {
  await page.goto("/login");
  await page.getByLabel("Email address").fill(identity.email);
  await page.getByLabel("Password").fill(identity.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(`${appBaseURL}/`);
  await expect(page.getByText(identity.email, { exact: true })).toBeVisible();
}

async function createTransaction(page: Page, draft: TransactionDraft) {
  await page.goto("/transactions");
  await page.getByRole("button", { name: "Add transaction" }).click();
  await expect(page.getByRole("heading", { name: "Add transaction" })).toBeVisible();

  const typeSelect = page
    .getByRole("combobox")
    .filter({ has: page.getByRole("option", { name: "Expense", exact: true }) });
  await typeSelect.selectOption(draft.type);
  await page.getByLabel("Amount (₹)").fill(draft.amount);
  await page.getByLabel("Category").fill(draft.category);
  await page.getByLabel("Description").fill(draft.description);
  await page.getByLabel("Transaction date").fill(draft.date);

  const responsePromise = page.waitForResponse(isTransactionCreateResponse);
  await page.getByRole("button", { name: "Save transaction" }).click();
  const response = await responsePromise;
  expect(response.status()).toBe(201);
}

async function openAnalyticsForReportPeriod(page: Page) {
  await page.goto("/analytics");
  await expect(page.getByRole("heading", { name: "Financial Analytics" })).toBeVisible();

  await page.getByLabel("Select month").selectOption(String(reportMonth));
  const monthlyResponsePromise = page.waitForResponse((response) =>
    isMonthlyResponse(response, reportYear),
  );
  const categoryResponsePromise = page.waitForResponse((response) =>
    isCategoryResponse(response, reportMonth, reportYear),
  );
  await page.getByLabel("Select year").selectOption(String(reportYear));

  const [monthlyResponse, categoryResponse] = await Promise.all([
    monthlyResponsePromise,
    categoryResponsePromise,
  ]);
  expect(monthlyResponse.status()).toBe(200);
  expect(categoryResponse.status()).toBe(200);
  await expect(page.getByText("Monthly financial activity for 2025", { exact: true })).toBeVisible();
  await expect(page.getByText("Expense distribution for April 2025", { exact: true })).toBeVisible();

  return {
    monthly: await monthlyResponse.json() as MonthlyAnalyticsResponse,
    categories: await categoryResponse.json() as CategoryAnalyticsResponse,
  };
}

function monthlySection(page: Page) {
  return page.locator("section").filter({
    has: page.getByRole("heading", { name: "Income vs. Expenses" }),
  });
}

function categorySection(page: Page) {
  return page.locator("section").filter({
    has: page.getByRole("heading", { name: "Spending by Category" }),
  });
}

async function expectMonthlyTooltipForApril(page: Page, income: string, expenses: string) {
  const section = monthlySection(page);
  const chart = section.getByRole("application");
  await expect(chart).toBeVisible();

  // Recharts exposes keyboard-accessible data points; move from March to April.
  await chart.focus();
  await chart.press("ArrowRight");
  const tooltip = section.getByRole("status");
  await expect(tooltip).toContainText("April");
  await expect(tooltip).toContainText(`Income : ${income}`);
  await expect(tooltip).toContainText(`Expenses : ${expenses}`);
}

test.describe("analytics reporting", () => {
  test("loads the authenticated analytics page and shows empty reporting states", async ({
    page,
    runScopedIdentity,
  }) => {
    await registerAccount(page, runScopedIdentity);
    const result = await openAnalyticsForReportPeriod(page);

    expect(result.monthly).toEqual({ year: reportYear, months: [] });
    expect(result.categories).toEqual({
      month: reportMonth,
      year: reportYear,
      categories: [],
    });
    await expect(page.getByText("No monthly analytics available for 2025.")).toBeVisible();
    await expect(page.getByText("No category spending found for this period.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  });

  test("shows April IST totals and expense categories at both month boundaries", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username} analytics`;
    const food = `${marker} Food`;
    const travel = `${marker} Travel`;
    const salary = `${marker} Salary`;
    await registerAccount(page, runScopedIdentity);

    const transactions: TransactionDraft[] = [
      {
        amount: "900.00",
        type: "expense",
        category: `${marker} March boundary`,
        description: `${marker} before April IST boundary`,
        date: "2025-03-31T23:59",
      },
      {
        amount: "1000.00",
        type: "income",
        category: salary,
        description: `${marker} April first instant income`,
        date: "2025-04-01T00:00",
      },
      {
        amount: "100.00",
        type: "expense",
        category: food,
        description: `${marker} April final minute food`,
        date: "2025-04-30T23:59",
      },
      {
        amount: "50.00",
        type: "expense",
        category: travel,
        description: `${marker} April final minute travel`,
        date: "2025-04-30T23:59",
      },
      {
        amount: "300.00",
        type: "income",
        category: salary,
        description: `${marker} April final minute income`,
        date: "2025-04-30T23:59",
      },
      {
        amount: "700.00",
        type: "expense",
        category: `${marker} May boundary`,
        description: `${marker} after April IST boundary`,
        date: "2025-05-01T00:00",
      },
    ];

    for (const transaction of transactions) {
      await createTransaction(page, transaction);
    }

    const result = await openAnalyticsForReportPeriod(page);
    expect(result.monthly).toEqual({
      year: reportYear,
      months: [
        { month: 3, income: "0.00", expenses: "900.00", balance: "-900.00" },
        { month: 4, income: "1300.00", expenses: "150.00", balance: "1150.00" },
        { month: 5, income: "0.00", expenses: "700.00", balance: "-700.00" },
      ],
    });
    expect(result.categories).toEqual({
      month: reportMonth,
      year: reportYear,
      categories: [
        { category: food, total: "100.00" },
        { category: travel, total: "50.00" },
      ],
    });

    await expectMonthlyTooltipForApril(page, "₹1,300", "₹150");

    const categoryView = categorySection(page);
    await expect(categoryView.getByText(food, { exact: true })).toBeVisible();
    await expect(categoryView.getByText("₹100", { exact: true })).toBeVisible();
    await expect(categoryView.getByText(travel, { exact: true })).toBeVisible();
    await expect(categoryView.getByText("₹50", { exact: true })).toBeVisible();
    await expect(categoryView.getByText("₹150", { exact: true })).toBeVisible();
    await expect(categoryView.getByText(salary, { exact: true })).toHaveCount(0);
  });

  test("keeps monthly and category analytics isolated between users", async ({
    page,
    runScopedIdentity,
  }, testInfo) => {
    const secondIdentity = createRunScopedIdentity(`${testInfo.testId}-analytics-user-b`);
    const category = `E2E shared ${runScopedIdentity.runId} analytics category`;

    await registerAccount(page, runScopedIdentity);
    await createTransaction(page, {
      amount: "80.00",
      type: "expense",
      category,
      description: `E2E ${runScopedIdentity.username} private analytics transaction`,
      date: "2025-04-12T12:00",
    });
    const firstUserResult = await openAnalyticsForReportPeriod(page);
    expect(firstUserResult.monthly.months).toEqual([
      { month: 4, income: "0.00", expenses: "80.00", balance: "-80.00" },
    ]);
    expect(firstUserResult.categories.categories).toEqual([
      { category, total: "80.00" },
    ]);

    await signOut(page);
    await registerAccount(page, secondIdentity);
    await createTransaction(page, {
      amount: "30.00",
      type: "expense",
      category,
      description: `E2E ${secondIdentity.username} own analytics transaction`,
      date: "2025-04-15T12:00",
    });
    const secondUserResult = await openAnalyticsForReportPeriod(page);
    expect(secondUserResult.monthly.months).toEqual([
      { month: 4, income: "0.00", expenses: "30.00", balance: "-30.00" },
    ]);
    expect(secondUserResult.categories.categories).toEqual([
      { category, total: "30.00" },
    ]);
    await expect(categorySection(page).getByText("₹30", { exact: true })).toHaveCount(2);
    await expect(categorySection(page).getByText("₹80", { exact: true })).toHaveCount(0);

    await signOut(page);
    await login(page, runScopedIdentity);
    const restoredFirstUserResult = await openAnalyticsForReportPeriod(page);
    expect(restoredFirstUserResult.monthly.months).toEqual([
      { month: 4, income: "0.00", expenses: "80.00", balance: "-80.00" },
    ]);
    expect(restoredFirstUserResult.categories.categories).toEqual([
      { category, total: "80.00" },
    ]);
    await expect(categorySection(page).getByText("₹80", { exact: true })).toHaveCount(2);
    await expect(categorySection(page).getByText("₹30", { exact: true })).toHaveCount(0);
  });
});
