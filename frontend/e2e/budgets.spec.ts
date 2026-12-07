import type { Page, Response } from "@playwright/test";
import {
  createRunScopedIdentity,
  expect,
  test,
  type RunScopedIdentity,
} from "./fixtures";

const appBaseURL = "http://localhost:5173";
const testMonth = 4;
const testYear = 2025;
const monthStart = "2025-04-01T00:00:00+05:30";
const monthEnd = "2025-04-30T23:59:59.999999+05:30";

// Keep authenticated requests out of traces and make datetime-local inputs IST-stable.
test.use({ trace: "off", timezoneId: "Asia/Kolkata" });

type TransactionDraft = {
  amount: string;
  transactionType: "income" | "expense";
  category: string;
  description: string;
  date: string;
};

function isTransactionCreateResponse(response: Response): boolean {
  return new URL(response.url()).pathname === "/transactions/" &&
    response.request().method() === "POST";
}

function isBudgetListResponse(response: Response, month?: number, year?: number): boolean {
  const url = new URL(response.url());
  return url.pathname === "/budgets/" &&
    response.request().method() === "GET" &&
    (month === undefined || url.searchParams.get("month") === String(month)) &&
    (year === undefined || url.searchParams.get("year") === String(year));
}

function isBudgetCreateResponse(response: Response): boolean {
  return new URL(response.url()).pathname === "/budgets/" &&
    response.request().method() === "POST";
}

function isBudgetUpdateResponse(response: Response): boolean {
  const pathname = new URL(response.url()).pathname;
  return pathname.startsWith("/budgets/") &&
    pathname !== "/budgets/" &&
    response.request().method() === "PUT";
}

function isBudgetDeleteResponse(response: Response): boolean {
  const pathname = new URL(response.url()).pathname;
  return pathname.startsWith("/budgets/") &&
    pathname !== "/budgets/" &&
    response.request().method() === "DELETE";
}

function isTransactionListForPeriod(response: Response): boolean {
  const url = new URL(response.url());
  return url.pathname === "/transactions/" &&
    response.request().method() === "GET" &&
    url.searchParams.get("start_date") === monthStart &&
    url.searchParams.get("end_date") === monthEnd &&
    url.searchParams.get("transaction_type") === "expense";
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

  const transactionType = page
    .getByRole("combobox")
    .filter({ has: page.getByRole("option", { name: "Expense", exact: true }) });
  await transactionType.selectOption(draft.transactionType);
  await page.getByLabel("Amount (₹)").fill(draft.amount);
  await page.getByLabel("Category").fill(draft.category);
  await page.getByLabel("Description").fill(draft.description);
  await page.getByLabel("Transaction date").fill(draft.date);

  const responsePromise = page.waitForResponse(isTransactionCreateResponse);
  await page.getByRole("button", { name: "Save transaction" }).click();
  const response = await responsePromise;
  expect(response.status()).toBe(201);
}

async function openBudgetsForApril(page: Page) {
  await page.goto("/budgets");
  await expect(page.getByRole("heading", { name: "Budgets", exact: true })).toBeVisible();
  await page.getByLabel("Select month").selectOption(String(testMonth));

  const budgetResponsePromise = page.waitForResponse((response) =>
    isBudgetListResponse(response, testMonth, testYear),
  );
  const transactionResponsePromise = page.waitForResponse(isTransactionListForPeriod);
  await page.getByLabel("Select year").selectOption(String(testYear));

  expect((await budgetResponsePromise).status()).toBe(200);
  expect((await transactionResponsePromise).status()).toBe(200);
  await expect(page.getByText(/budgets? for April 2025/)).toBeVisible();
}

async function createBudget(
  page: Page,
  category: string,
  amount: string,
): Promise<Response> {
  await page.getByRole("button", { name: "Create budget" }).click();
  await expect(page.getByRole("heading", { name: "Create budget" })).toBeVisible();
  const form = page.locator("form");
  await form.getByLabel("Category").fill(category);
  await form.getByLabel("Budget amount (₹)").fill(amount);
  await form.getByRole("combobox").selectOption(String(testMonth));
  await form.getByLabel("Year").fill(String(testYear));

  const responsePromise = page.waitForResponse(isBudgetCreateResponse);
  await form.getByRole("button", { name: "Create budget", exact: true }).click();
  return responsePromise;
}

function budgetCard(page: Page, category: string) {
  return page.locator("article").filter({ hasText: category });
}

async function expectSpent(page: Page, category: string, amount: string) {
  const spentLine = budgetCard(page, category).getByText("Spent", { exact: true }).locator("..");
  await expect(spentLine).toContainText(amount);
}

async function expectRemaining(page: Page, category: string, amount: string) {
  const card = budgetCard(page, category);
  await expect(card.getByText(`${amount} remaining`, { exact: true })).toBeVisible();
}

test.describe("budget workflows", () => {
  test("creates a budget for a selected IST month and displays its amount and period", async ({
    page,
    runScopedIdentity,
  }) => {
    const category = `E2E ${runScopedIdentity.username} create`;
    await registerAccount(page, runScopedIdentity);
    await openBudgetsForApril(page);

    const response = await createBudget(page, category, "250.75");
    expect(response.status()).toBe(201);
    const created = await response.json() as {
      category: string;
      amount: string;
      month: number;
      year: number;
    };
    expect(created).toMatchObject({
      category,
      amount: "250.75",
      month: testMonth,
      year: testYear,
    });

    const card = budgetCard(page, category);
    await expect(card).toHaveCount(1);
    await expect(card).toContainText("₹250.75");
    await expect(card).toContainText("April 2025");
    await expect(page.getByText("1 budget for April 2025", { exact: true })).toBeVisible();
  });

  test("calculates April spending from matching category expenses only", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username} spend`;
    const category = `${marker} groceries`;
    await registerAccount(page, runScopedIdentity);

    await createTransaction(page, {
      amount: "10.10",
      transactionType: "expense",
      category,
      description: `${marker} April expense one`,
      date: "2025-04-01T00:00",
    });
    await createTransaction(page, {
      amount: "2.25",
      transactionType: "expense",
      category,
      description: `${marker} April expense two`,
      date: "2025-04-30T23:59",
    });
    await createTransaction(page, {
      amount: "100.00",
      transactionType: "income",
      category,
      description: `${marker} income excluded`,
      date: "2025-04-15T12:00",
    });
    await createTransaction(page, {
      amount: "50.00",
      transactionType: "expense",
      category: `${marker} transport`,
      description: `${marker} other category excluded`,
      date: "2025-04-16T12:00",
    });
    await createTransaction(page, {
      amount: "20.00",
      transactionType: "expense",
      category,
      description: `${marker} previous month excluded`,
      date: "2025-03-31T23:59",
    });
    await createTransaction(page, {
      amount: "30.00",
      transactionType: "expense",
      category,
      description: `${marker} next month excluded`,
      date: "2025-05-01T00:00",
    });

    await openBudgetsForApril(page);
    const response = await createBudget(page, category, "100.00");
    expect(response.status()).toBe(201);

    await expectSpent(page, category, "₹12.35");
    await expectRemaining(page, category, "₹87.65");
    await expect(budgetCard(page, category).getByText("12.4% used", { exact: true })).toBeVisible();
  });

  test("updates the limit and presents the real duplicate-period conflict", async ({
    page,
    runScopedIdentity,
  }) => {
    const category = `E2E ${runScopedIdentity.username} update`;
    await registerAccount(page, runScopedIdentity);
    await createTransaction(page, {
      amount: "40.00",
      transactionType: "expense",
      category,
      description: `E2E ${runScopedIdentity.username} update spending`,
      date: "2025-04-20T10:00",
    });
    await openBudgetsForApril(page);
    const createResponse = await createBudget(page, category, "100.00");
    expect(createResponse.status()).toBe(201);

    const card = budgetCard(page, category);
    await card.getByRole("button", { name: "Edit" }).click();
    await expect(page.getByRole("heading", { name: "Edit budget" })).toBeVisible();
    await page.getByLabel("Budget amount (₹)").fill("175.00");
    const updateResponsePromise = page.waitForResponse(isBudgetUpdateResponse);
    await page.getByRole("button", { name: "Update budget" }).click();
    expect((await updateResponsePromise).status()).toBe(200);

    await expect(card).toContainText("₹175.00");
    await expectSpent(page, category, "₹40.00");
    await expectRemaining(page, category, "₹135.00");
    await expect(card.getByText("22.9% used", { exact: true })).toBeVisible();

    const duplicateResponse = await createBudget(page, category, "999.00");
    expect(duplicateResponse.status()).toBe(409);
    await expect(page.getByText(
      "A budget already exists for this category and period",
      { exact: true },
    )).toBeVisible();
    await expect(budgetCard(page, category)).toHaveCount(1);
    await expect(budgetCard(page, category)).toContainText("₹175.00");
    await expect(page.getByText("1 budget for April 2025", { exact: true })).toBeVisible();
  });

  test("deletes a budget without deleting its transactions", async ({ page, runScopedIdentity }) => {
    const category = `E2E ${runScopedIdentity.username} delete`;
    const description = `E2E ${runScopedIdentity.username} retained transaction`;
    await registerAccount(page, runScopedIdentity);
    await createTransaction(page, {
      amount: "31.45",
      transactionType: "expense",
      category,
      description,
      date: "2025-04-12T14:30",
    });
    await openBudgetsForApril(page);
    const createResponse = await createBudget(page, category, "80.00");
    expect(createResponse.status()).toBe(201);

    page.once("dialog", (dialog) => dialog.accept());
    const deleteResponsePromise = page.waitForResponse(isBudgetDeleteResponse);
    await budgetCard(page, category).getByRole("button", { name: "Delete" }).click();
    expect((await deleteResponsePromise).status()).toBe(204);
    await expect(budgetCard(page, category)).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "No budgets for this period" })).toBeVisible();

    await page.goto("/transactions");
    const transactionRow = page.getByRole("row").filter({ hasText: description });
    await expect(transactionRow).toHaveCount(1);
    await expect(transactionRow).toContainText("₹31.45");
  });

  test("isolates budgets and matching-category spending between users", async ({
    page,
    runScopedIdentity,
  }, testInfo) => {
    const otherIdentity = createRunScopedIdentity(`${testInfo.testId}-budget-user-b`);
    const category = `E2E shared ${runScopedIdentity.runId} groceries`;

    await registerAccount(page, runScopedIdentity);
    await createTransaction(page, {
      amount: "11.00",
      transactionType: "expense",
      category,
      description: `E2E ${runScopedIdentity.username} own expense`,
      date: "2025-04-04T09:00",
    });
    await openBudgetsForApril(page);
    const firstBudget = await createBudget(page, category, "100.00");
    expect(firstBudget.status()).toBe(201);
    await expectSpent(page, category, "₹11.00");
    await expect(page.getByText("1 budget for April 2025", { exact: true })).toBeVisible();

    await signOut(page);
    await registerAccount(page, otherIdentity);
    await createTransaction(page, {
      amount: "22.00",
      transactionType: "expense",
      category,
      description: `E2E ${otherIdentity.username} own expense`,
      date: "2025-04-05T10:00",
    });
    await openBudgetsForApril(page);
    const secondBudget = await createBudget(page, category, "80.00");
    expect(secondBudget.status()).toBe(201);
    await expectSpent(page, category, "₹22.00");
    await expectRemaining(page, category, "₹58.00");
    await expect(budgetCard(page, category)).toHaveCount(1);
    await expect(page.getByText("1 budget for April 2025", { exact: true })).toBeVisible();

    await signOut(page);
    await login(page, runScopedIdentity);
    await openBudgetsForApril(page);
    await expectSpent(page, category, "₹11.00");
    await expectRemaining(page, category, "₹89.00");
    await expect(budgetCard(page, category)).toHaveCount(1);
    await expect(page.getByText("1 budget for April 2025", { exact: true })).toBeVisible();
  });
});
