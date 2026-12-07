import type { Page, Response } from "@playwright/test";
import {
  createRunScopedIdentity,
  expect,
  test,
  type RunScopedIdentity,
} from "./fixtures";

const appBaseURL = "http://localhost:5173";

// Authenticated requests may carry JWTs; avoid saving them in failure traces.
test.use({ trace: "off" });

type TransactionType = "income" | "expense";

type TransactionDraft = {
  amount: string;
  type: TransactionType;
  category: string;
  description: string;
  date?: string;
};

function isTransactionListResponse(response: Response): boolean {
  return new URL(response.url()).pathname === "/transactions/" &&
    response.request().method() === "GET";
}

function isTransactionCreateResponse(response: Response): boolean {
  return new URL(response.url()).pathname === "/transactions/" &&
    response.request().method() === "POST";
}

function isTransactionUpdateResponse(response: Response): boolean {
  return new URL(response.url()).pathname.startsWith("/transactions/") &&
    new URL(response.url()).pathname !== "/transactions/" &&
    response.request().method() === "PUT";
}

function isTransactionDeleteResponse(response: Response): boolean {
  return new URL(response.url()).pathname.startsWith("/transactions/") &&
    new URL(response.url()).pathname !== "/transactions/" &&
    response.request().method() === "DELETE";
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

async function openTransactions(page: Page) {
  const responsePromise = page.waitForResponse(isTransactionListResponse);
  await page.goto("/transactions");
  const response = await responsePromise;

  expect(response.status()).toBe(200);
  await expect(page.getByRole("heading", { name: "Transactions", exact: true })).toBeVisible();
}

async function createTransaction(page: Page, draft: TransactionDraft) {
  await page.getByRole("button", { name: "Add transaction" }).click();
  await expect(page.getByRole("heading", { name: "Add transaction" })).toBeVisible();
  const transactionTypeSelect = page
    .getByRole("combobox")
    .filter({ has: page.getByRole("option", { name: "Expense", exact: true }) });
  await transactionTypeSelect.selectOption(draft.type);
  await page.getByLabel("Amount (₹)").fill(draft.amount);
  await page.getByLabel("Category").fill(draft.category);
  await page.getByLabel("Description").fill(draft.description);
  if (draft.date) {
    await page.getByLabel("Transaction date").fill(draft.date);
  }

  const responsePromise = page.waitForResponse(isTransactionCreateResponse);
  await page.getByRole("button", { name: "Save transaction" }).click();
  const response = await responsePromise;

  expect(response.status()).toBe(201);
  const row = page.getByRole("row").filter({ hasText: draft.description });
  await expect(row).toHaveCount(1);
  return row;
}

function transactionRow(page: Page, description: string) {
  return page.getByRole("row").filter({ hasText: description });
}

test.describe("transaction CRUD and list workflows", () => {
  test("creates, reads, updates, deletes and verifies persisted transaction data", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username}`;
    const expenseDescription = `${marker} expense purchase`;
    const incomeDescription = `${marker} income payment`;

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);

    const expenseRow = await createTransaction(page, {
      amount: "1234.56",
      type: "expense",
      category: `${marker} Food`,
      description: expenseDescription,
    });
    await expect(expenseRow).toContainText("expense");
    await expect(expenseRow).toContainText(`${marker} Food`);
    await expect(expenseRow).toContainText("1,234.56");

    const incomeRow = await createTransaction(page, {
      amount: "5000.00",
      type: "income",
      category: `${marker} Salary`,
      description: incomeDescription,
    });
    await expect(incomeRow).toContainText("income");
    await expect(incomeRow).toContainText(`${marker} Salary`);
    await expect(incomeRow).toContainText("5,000.00");

    // The table is the supported read view; there is no transaction-details page.
    await page.reload();
    const persistedExpense = transactionRow(page, expenseDescription);
    await expect(persistedExpense).toHaveCount(1);
    await expect(transactionRow(page, incomeDescription)).toHaveCount(1);

    await persistedExpense.getByRole("button", { name: "Edit transaction" }).click();
    await expect(page.getByRole("heading", { name: "Edit transaction" })).toBeVisible();
    await page.getByLabel("Amount (₹)").fill("765.43");
    await page.getByLabel("Category").fill(`${marker} Updated`);
    await page.getByLabel("Description").fill(`${marker} expense revised`);

    const updateResponsePromise = page.waitForResponse(isTransactionUpdateResponse);
    await page.getByRole("button", { name: "Update transaction" }).click();
    const updateResponse = await updateResponsePromise;
    expect(updateResponse.status()).toBe(200);

    const updatedDescription = `${marker} expense revised`;
    const updatedRow = transactionRow(page, updatedDescription);
    await expect(updatedRow).toHaveCount(1);
    await expect(updatedRow).toContainText(`${marker} Updated`);
    await expect(updatedRow).toContainText("765.43");
    await expect(transactionRow(page, expenseDescription)).toHaveCount(0);

    await page.reload();
    await expect(transactionRow(page, updatedDescription)).toHaveCount(1);
    const incomeToDelete = transactionRow(page, incomeDescription);
    page.once("dialog", (dialog) => dialog.accept());
    const deleteResponsePromise = page.waitForResponse(isTransactionDeleteResponse);
    await incomeToDelete.getByRole("button", { name: "Delete transaction" }).click();
    const deleteResponse = await deleteResponsePromise;
    expect(deleteResponse.status()).toBe(204);
    await expect(transactionRow(page, incomeDescription)).toHaveCount(0);

    await page.reload();
    await expect(transactionRow(page, updatedDescription)).toHaveCount(1);
    await expect(transactionRow(page, incomeDescription)).toHaveCount(0);
  });

  test("filters by category, type and date and restores results when cleared", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username}`;
    const foodExpense = `${marker} food expense`;
    const otherExpense = `${marker} other expense`;
    const foodIncome = `${marker} food income`;

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await createTransaction(page, {
      amount: "15.25",
      type: "expense",
      category: `${marker} Food`,
      description: foodExpense,
      date: "2025-04-10T12:00",
    });
    await createTransaction(page, {
      amount: "30.00",
      type: "expense",
      category: `${marker} Home`,
      description: otherExpense,
      date: "2025-04-11T12:00",
    });
    await createTransaction(page, {
      amount: "100.00",
      type: "income",
      category: `${marker} Food`,
      description: foodIncome,
      date: "2025-04-10T15:00",
    });

    await page.getByPlaceholder("Filter by category").fill(`${marker} Food`);
    let listResponse = page.waitForResponse((response) =>
      isTransactionListResponse(response) &&
      new URL(response.url()).searchParams.get("category") === `${marker} Food`,
    );
    await page.getByRole("button", { name: "Apply filters" }).click();
    expect((await listResponse).status()).toBe(200);
    await expect(transactionRow(page, foodExpense)).toHaveCount(1);
    await expect(transactionRow(page, foodIncome)).toHaveCount(1);
    await expect(transactionRow(page, otherExpense)).toHaveCount(0);

    listResponse = page.waitForResponse((response) =>
      isTransactionListResponse(response) &&
      new URL(response.url()).searchParams.get("transaction_type") === "income",
    );
    await page.getByLabel("Filter transaction type").selectOption("income");
    expect((await listResponse).status()).toBe(200);
    await expect(transactionRow(page, foodIncome)).toHaveCount(1);
    await expect(transactionRow(page, foodExpense)).toHaveCount(0);
    await expect(transactionRow(page, otherExpense)).toHaveCount(0);

    listResponse = page.waitForResponse((response) =>
      isTransactionListResponse(response) &&
      new URL(response.url()).searchParams.get("transaction_type") === "expense",
    );
    await page.getByLabel("Filter transaction type").selectOption("expense");
    expect((await listResponse).status()).toBe(200);
    await expect(transactionRow(page, foodExpense)).toHaveCount(1);
    await expect(transactionRow(page, otherExpense)).toHaveCount(0);

    await page.getByLabel("Filter transaction type").selectOption("all");
    listResponse = page.waitForResponse((response) =>
      isTransactionListResponse(response) &&
      new URL(response.url()).searchParams.get("start_date") === "2025-04-10T00:00:00+05:30" &&
      new URL(response.url()).searchParams.get("end_date") === "2025-04-10T23:59:59.999999+05:30",
    );
    await page.getByLabel("Start date").fill("2025-04-10");
    await page.getByLabel("End date").fill("2025-04-10");
    await page.getByRole("button", { name: "Apply filters" }).click();
    expect((await listResponse).status()).toBe(200);
    await expect(transactionRow(page, foodExpense)).toHaveCount(1);
    await expect(transactionRow(page, foodIncome)).toHaveCount(1);
    await expect(transactionRow(page, otherExpense)).toHaveCount(0);

    listResponse = page.waitForResponse((response) =>
      isTransactionListResponse(response) &&
      !new URL(response.url()).searchParams.has("category") &&
      !new URL(response.url()).searchParams.has("transaction_type") &&
      !new URL(response.url()).searchParams.has("start_date") &&
      !new URL(response.url()).searchParams.has("end_date"),
    );
    await page.getByRole("button", { name: "Clear filters" }).click();
    expect((await listResponse).status()).toBe(200);
    await expect(transactionRow(page, foodExpense)).toHaveCount(1);
    await expect(transactionRow(page, otherExpense)).toHaveCount(1);
    await expect(transactionRow(page, foodIncome)).toHaveCount(1);
  });

  test("paginates without duplicating transactions across pages", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username}`;
    const descriptions = Array.from(
      { length: 11 },
      (_, index) => `${marker} pagination ${index + 1}`,
    );

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    for (const description of descriptions) {
      await createTransaction(page, {
        amount: "1.01",
        type: "expense",
        category: `${marker} Pagination`,
        description,
      });
    }

    await expect(page.getByText("Page 1 of 2", { exact: true })).toBeVisible();
    const pageOneRows = await page.getByRole("row").allTextContents();
    expect(pageOneRows.slice(1)).toHaveLength(10);

    const pageTwoResponse = page.waitForResponse((response) =>
      isTransactionListResponse(response) &&
      new URL(response.url()).searchParams.get("page") === "2",
    );
    await page.getByRole("button", { name: "Next page" }).click();
    expect((await pageTwoResponse).status()).toBe(200);
    await expect(page.getByText("Page 2 of 2", { exact: true })).toBeVisible();
    const pageTwoRows = await page.getByRole("row").allTextContents();
    expect(pageTwoRows.slice(1)).toHaveLength(1);

    const pageOneDescriptions = descriptions.filter((description) =>
      pageOneRows.some((row) => row.includes(description)),
    );
    const pageTwoDescriptions = descriptions.filter((description) =>
      pageTwoRows.some((row) => row.includes(description)),
    );
    expect(pageOneDescriptions).toHaveLength(10);
    expect(pageTwoDescriptions).toHaveLength(1);
    expect(pageOneDescriptions.some((description) =>
      pageTwoDescriptions.includes(description),
    )).toBe(false);
    expect(new Set([...pageOneDescriptions, ...pageTwoDescriptions]).size).toBe(11);
  });

  test("redirects unauthenticated users from the transactions route", async ({ page }) => {
    await page.goto("/transactions");

    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  });

  test("isolates transaction records between two users", async ({
    page,
    runScopedIdentity,
  }, testInfo) => {
    const secondIdentity = createRunScopedIdentity(`${testInfo.testId}-second-user`);
    const firstDescription = `E2E ${runScopedIdentity.username} private transaction`;
    const secondDescription = `E2E ${secondIdentity.username} private transaction`;

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await createTransaction(page, {
      amount: "45.67",
      type: "expense",
      category: `E2E ${runScopedIdentity.username} Category`,
      description: firstDescription,
    });

    await signOut(page);
    await registerAccount(page, secondIdentity);
    await openTransactions(page);
    await createTransaction(page, {
      amount: "89.10",
      type: "income",
      category: `E2E ${secondIdentity.username} Category`,
      description: secondDescription,
    });
    await expect(transactionRow(page, firstDescription)).toHaveCount(0);
    await expect(transactionRow(page, secondDescription)).toHaveCount(1);

    await signOut(page);
    await page.getByLabel("Email address").fill(runScopedIdentity.email);
    await page.getByLabel("Password").fill(runScopedIdentity.password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(`${appBaseURL}/`);
    await openTransactions(page);

    await expect(transactionRow(page, firstDescription)).toHaveCount(1);
    await expect(transactionRow(page, secondDescription)).toHaveCount(0);
  });
});
