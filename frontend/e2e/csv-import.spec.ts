import type { Page, Response } from "@playwright/test";
import {
  createRunScopedIdentity,
  expect,
  test,
  type RunScopedIdentity,
} from "./fixtures";
import type { TransactionImportResponse } from "../src/types/transaction";

const appBaseURL = "http://localhost:5173";
const csvHeader =
  "Date,Transaction Date,Description / Particulars,Cheque No,Debit (Dr),Credit (Cr),Balance,Branch";

// Keep token-bearing auth traffic out of traces and render imported IST dates consistently.
test.use({ trace: "off", timezoneId: "Asia/Kolkata" });

type CsvRow = {
  date: string;
  description: string;
  cheque: string;
  debit?: string;
  credit?: string;
  balance?: string;
};

type CsvFile = {
  name: string;
  mimeType: string;
  buffer: Buffer;
};

function csvCell(value: string): string {
  return `"${value.replace(/"/g, '""')}"`;
}

function unionBankCsv(rows: CsvRow[]): string {
  return [
    csvHeader,
    ...rows.map((row) => [
      row.date,
      row.date,
      row.description,
      row.cheque,
      row.debit ?? "",
      row.credit ?? "",
      row.balance ?? "1000.00",
      "HYDERABAD",
    ].map(csvCell).join(",")),
  ].join("\n");
}

function csvFile(name: string, content: string, mimeType = "text/csv"): CsvFile {
  return { name, mimeType, buffer: Buffer.from(content, "utf8") };
}

function isTransactionListResponse(response: Response): boolean {
  return new URL(response.url()).pathname === "/transactions/" &&
    response.request().method() === "GET";
}

function isImportResponse(response: Response): boolean {
  return new URL(response.url()).pathname === "/transactions/import" &&
    response.request().method() === "POST";
}

function transactionRow(page: Page, description: string) {
  return page.getByRole("row").filter({ hasText: description });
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

async function openImportModal(page: Page) {
  await page.getByRole("button", { name: "Import CSV", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Import transactions" })).toBeVisible();
}

async function selectCsvFile(page: Page, file: CsvFile) {
  const chooserPromise = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: /Select your CSV file/ }).click();
  const chooser = await chooserPromise;
  await chooser.setFiles(file);
}

function importButton(page: Page) {
  // The page action and modal submit share this accessible name; the modal button follows it in the UI.
  return page.getByRole("button", { name: "Import CSV", exact: true }).last();
}

async function expectImportCount(page: Page, label: string, count: number) {
  const resultCell = page.getByText(label, { exact: true }).locator("xpath=..");
  await expect(resultCell).toContainText(String(count));
}

async function completeImport(
  page: Page,
  file: CsvFile,
): Promise<TransactionImportResponse> {
  await selectCsvFile(page, file);
  await expect(page.getByText(file.name, { exact: true })).toBeVisible();

  const importResponsePromise = page.waitForResponse(isImportResponse);
  const listRefreshPromise = page.waitForResponse(isTransactionListResponse);
  await importButton(page).click();

  const importResponse = await importResponsePromise;
  expect(importResponse.status()).toBe(200);
  const result = (await importResponse.json()) as TransactionImportResponse;

  await expect(page.getByRole("heading", { name: "Import completed" })).toBeVisible();
  await expectImportCount(page, "Total rows", result.total_rows);
  await expectImportCount(page, "Inserted", result.inserted_count);
  await expectImportCount(page, "Duplicates", result.duplicate_count);
  await expectImportCount(page, "Rejected", result.rejected_count);
  for (const rejection of result.rejected_rows) {
    await expect(page.getByText(`Row ${rejection.row_number}`, { exact: true })).toBeVisible();
    await expect(page.getByText(rejection.reason, { exact: true })).toBeVisible();
  }

  expect((await listRefreshPromise).status()).toBe(200);
  await page.getByRole("button", { name: "Done" }).click();
  await expect(page.getByRole("heading", { name: "Import transactions" })).toHaveCount(0);

  return result;
}

test.describe("CSV transaction import workflows", () => {
  test("imports debit expenses and credit income and refreshes persisted rows", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username}`;
    const debitDescription = `${marker} CSV debit expense`;
    const creditDescription = `${marker} CSV credit income`;
    const file = csvFile(
      `${runScopedIdentity.username}-statement.csv`,
      unionBankCsv([
        {
          date: "2026-10-05",
          description: debitDescription,
          cheque: `${runScopedIdentity.username}-debit`,
          debit: "23.45",
        },
        {
          date: "2026-10-06",
          description: creditDescription,
          cheque: `${runScopedIdentity.username}-credit`,
          credit: "987.65",
        },
      ]),
    );

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await openImportModal(page);
    const result = await completeImport(page, file);

    expect(result).toMatchObject({
      total_rows: 2,
      successful_count: 2,
      rejected_count: 0,
      inserted_count: 2,
      duplicate_count: 0,
      rejected_rows: [],
    });

    const debitRow = transactionRow(page, debitDescription);
    await expect(debitRow).toHaveCount(1);
    await expect(debitRow).toContainText("expense");
    await expect(debitRow).toContainText("Uncategorized");
    await expect(debitRow).toContainText("₹23.45");
    await expect(debitRow).toContainText("05 Oct 2026");

    const creditRow = transactionRow(page, creditDescription);
    await expect(creditRow).toHaveCount(1);
    await expect(creditRow).toContainText("income");
    await expect(creditRow).toContainText("Uncategorized");
    await expect(creditRow).toContainText("₹987.65");
    await expect(creditRow).toContainText("06 Oct 2026");

    await page.reload();
    await expect(transactionRow(page, debitDescription)).toHaveCount(1);
    await expect(transactionRow(page, creditDescription)).toHaveCount(1);
  });

  test("reports identical re-imports as duplicates without inserting twice", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username} duplicate`;
    const description = `${marker} recurring debit`;
    const file = csvFile(
      `${runScopedIdentity.username}-duplicate.csv`,
      unionBankCsv([{
        date: "2026-09-14",
        description,
        cheque: `${runScopedIdentity.username}-duplicate-ref`,
        debit: "64.20",
      }]),
    );

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await openImportModal(page);
    const firstResult = await completeImport(page, file);
    expect(firstResult.inserted_count).toBe(1);
    expect(firstResult.duplicate_count).toBe(0);
    await expect(transactionRow(page, description)).toHaveCount(1);

    await openImportModal(page);
    const secondResult = await completeImport(page, file);
    expect(secondResult.total_rows).toBe(1);
    expect(secondResult.successful_count).toBe(1);
    expect(secondResult.inserted_count).toBe(0);
    expect(secondResult.duplicate_count).toBe(1);
    await expect(transactionRow(page, description)).toHaveCount(1);
    await expect(page.getByText("1 transactions", { exact: true })).toBeVisible();
  });

  test("reports inserted, duplicate and rejected rows for a mixed CSV", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username} mixed`;
    const duplicateDescription = `${marker} original row`;
    const newDescription = `${marker} new valid row`;
    const invalidDescription = `${marker} invalid date row`;
    const seedFile = csvFile(
      `${runScopedIdentity.username}-seed.csv`,
      unionBankCsv([{
        date: "2026-08-20",
        description: duplicateDescription,
        cheque: `${runScopedIdentity.username}-seed-ref`,
        debit: "12.50",
      }]),
    );
    const mixedFile = csvFile(
      `${runScopedIdentity.username}-mixed.csv`,
      unionBankCsv([
        {
          date: "2026-08-20",
          description: duplicateDescription,
          cheque: `${runScopedIdentity.username}-seed-ref`,
          debit: "12.50",
        },
        {
          date: "2026-08-21",
          description: newDescription,
          cheque: `${runScopedIdentity.username}-new-ref`,
          credit: "210.00",
        },
        {
          date: "2026/08/22",
          description: invalidDescription,
          cheque: `${runScopedIdentity.username}-invalid-ref`,
          debit: "5.00",
        },
      ]),
    );

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await openImportModal(page);
    await completeImport(page, seedFile);

    await openImportModal(page);
    const result = await completeImport(page, mixedFile);
    expect(result).toMatchObject({
      total_rows: 3,
      successful_count: 2,
      rejected_count: 1,
      inserted_count: 1,
      duplicate_count: 1,
      rejected_rows: [{
        row_number: 4,
        reason: "Invalid or missing Transaction Date. Expected YYYY-MM-DD",
      }],
    });

    await expect(transactionRow(page, duplicateDescription)).toHaveCount(1);
    await expect(transactionRow(page, newDescription)).toHaveCount(1);
    await expect(transactionRow(page, invalidDescription)).toHaveCount(0);
    await expect(page.getByRole("row")).toHaveCount(3);
  });

  test("validates empty, unsupported and oversized files before submission", async ({
    page,
    runScopedIdentity,
  }) => {
    const marker = `E2E ${runScopedIdentity.username}`;
    const importRequests: string[] = [];
    page.on("request", (request) => {
      if (new URL(request.url()).pathname === "/transactions/import") {
        importRequests.push("submitted");
      }
    });

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await openImportModal(page);

    await selectCsvFile(page, csvFile(`${marker}-empty.csv`, ""));
    await expect(page.getByText("The selected file is empty.", { exact: true })).toBeVisible();
    await expect(importButton(page)).toBeDisabled();

    await selectCsvFile(page, csvFile(`${marker}.txt`, "not a CSV", "text/plain"));
    await expect(page.getByText("Please select a CSV file.", { exact: true })).toBeVisible();
    await expect(importButton(page)).toBeDisabled();

    await selectCsvFile(page, {
      name: `${marker}-oversized.csv`,
      mimeType: "text/csv",
      buffer: Buffer.alloc(5 * 1024 * 1024 + 1, 0x61),
    });
    await expect(page.getByText("File size must not exceed 5 MB.", { exact: true })).toBeVisible();
    await expect(importButton(page)).toBeDisabled();
    expect(importRequests).toEqual([]);
  });

  test("accepts a header-only CSV and reports zero imported rows", async ({
    page,
    runScopedIdentity,
  }) => {
    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await openImportModal(page);

    const result = await completeImport(
      page,
      csvFile(`${runScopedIdentity.username}-headers.csv`, csvHeader),
    );
    expect(result).toMatchObject({
      total_rows: 0,
      successful_count: 0,
      rejected_count: 0,
      inserted_count: 0,
      duplicate_count: 0,
      rejected_rows: [],
    });
    await expect(page.getByRole("heading", { name: "No transactions found" })).toBeVisible();
  });

  test("shows rejection details and persists no transaction for a malformed row", async ({
    page,
    runScopedIdentity,
  }) => {
    const description = `E2E ${runScopedIdentity.username} truncated row`;
    const malformedCsv = [
      csvHeader,
      ["2026-07-15", "2026-07-15", description, `${runScopedIdentity.username}-ref`]
        .map(csvCell)
        .join(","),
    ].join("\n");

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await openImportModal(page);
    const result = await completeImport(
      page,
      csvFile(`${runScopedIdentity.username}-malformed-row.csv`, malformedCsv),
    );

    expect(result).toMatchObject({
      total_rows: 1,
      successful_count: 0,
      rejected_count: 1,
      inserted_count: 0,
      duplicate_count: 0,
      rejected_rows: [{
        row_number: 2,
        reason: "A transaction must have either a debit or credit amount",
      }],
    });
    await expect(transactionRow(page, description)).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "No transactions found" })).toBeVisible();
  });

  test("keeps imported records private to the importing user", async ({
    page,
    runScopedIdentity,
  }, testInfo) => {
    const otherIdentity = createRunScopedIdentity(`${testInfo.testId}-other-user`);
    const description = `E2E ${runScopedIdentity.username} private CSV expense`;
    const file = csvFile(
      `${runScopedIdentity.username}-private.csv`,
      unionBankCsv([{
        date: "2026-06-11",
        description,
        cheque: `${runScopedIdentity.username}-private-ref`,
        debit: "73.10",
      }]),
    );

    await registerAccount(page, runScopedIdentity);
    await openTransactions(page);
    await openImportModal(page);
    await completeImport(page, file);
    await expect(transactionRow(page, description)).toHaveCount(1);

    await signOut(page);
    await registerAccount(page, otherIdentity);
    await openTransactions(page);

    await expect(transactionRow(page, description)).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "No transactions found" })).toBeVisible();
  });
});
