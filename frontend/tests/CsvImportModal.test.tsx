import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CsvImportModal from "../src/components/CsvImportModal";
import Transactions from "../src/pages/Transactions";
import { getTransactions, importTransactions } from "../src/api/transactions";
import type { TransactionImportResponse, TransactionListResponse, TransactionResponse } from "../src/types/transaction";

vi.mock("../src/api/transactions", () => ({
    importTransactions: vi.fn(),
    getTransactions: vi.fn(),
    createTransaction: vi.fn(),
    updateTransaction: vi.fn(),
    deleteTransaction: vi.fn(),
}));

const mockImportTransactions = vi.mocked(importTransactions);
const mockGetTransactions = vi.mocked(getTransactions);

const mixedResult: TransactionImportResponse = {
    filename: "statement.csv",
    user_id: "user-1",
    total_rows: 4,
    successful_count: 3,
    rejected_count: 1,
    inserted_count: 2,
    duplicate_count: 1,
    rejected_rows: [{ row_number: 5, reason: "Invalid transaction date" }],
};

const duplicateOnlyResult: TransactionImportResponse = {
    filename: "statement.csv",
    user_id: "user-1",
    total_rows: 2,
    successful_count: 2,
    rejected_count: 0,
    inserted_count: 0,
    duplicate_count: 2,
    rejected_rows: [],
};

const emptyTransactionList: TransactionListResponse = {
    total: 0,
    page: 1,
    limit: 10,
    total_pages: 0,
    transactions: [],
};

const importedTransaction: TransactionResponse = {
    id: "transaction-imported",
    user_id: "user-1",
    amount: "15.50",
    transaction_type: "expense",
    category: "Food",
    description: "Imported lunch",
    transaction_date: "2025-06-15T12:00:00+05:30",
    merchant: "Cafe",
    source: "csv",
    external_reference: "cheque-15",
    created_at: "2025-06-15T12:00:00+05:30",
};

const importedTransactionList: TransactionListResponse = {
    total: 1,
    page: 1,
    limit: 10,
    total_pages: 1,
    transactions: [importedTransaction],
};

function selectFile(container: HTMLElement, file: File) {
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (!input) throw new Error("CSV file input is missing");
    fireEvent.change(input, { target: { files: [file] } });
}

function csvFile(name = "statement.csv", content = "Date,Amount\n2025-01-01,10.00") {
    return new File([content], name, { type: "text/csv" });
}

function renderModal(onImported = vi.fn(), onClose = vi.fn()) {
    const view = render(<CsvImportModal onClose={onClose} onImported={onImported} />);
    return { ...view, onImported, onClose };
}

function expectResultCount(label: string, count: number) {
    expect(screen.getByText(label).previousElementSibling).toHaveTextContent(String(count));
}

describe("CSV import modal", () => {
    beforeEach(() => {
        mockImportTransactions.mockResolvedValue(mixedResult);
        mockGetTransactions.mockResolvedValue(emptyTransactionList);
    });

    afterEach(() => cleanup());

    it("accepts a valid CSV file and enables import", () => {
        const { container } = renderModal();
        const file = csvFile("JUNE.CSV");
        selectFile(container, file);

        expect(screen.getByText("JUNE.CSV")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Import CSV" })).toBeEnabled();
        expect(screen.getByText(`${(file.size / 1024).toFixed(1)} KB`)).toBeInTheDocument();
    });

    it("does not submit when no file has been selected", () => {
        renderModal();

        expect(screen.getByRole("button", { name: "Import CSV" })).toBeDisabled();
        expect(mockImportTransactions).not.toHaveBeenCalled();
    });

    it("rejects an invalid file type and an empty CSV", () => {
        const { container } = renderModal();

        selectFile(container, csvFile("statement.pdf", "document"));
        expect(screen.getByText("Please select a CSV file.")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Import CSV" })).toBeDisabled();

        selectFile(container, csvFile("empty.csv", ""));
        expect(screen.getByText("The selected file is empty.")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Import CSV" })).toBeDisabled();
    });

    it("rejects files exceeding the five-megabyte limit", () => {
        const { container } = renderModal();
        const oversizedFile = new File(
            [new Uint8Array(5 * 1024 * 1024 + 1)],
            "large.csv",
            { type: "text/csv" },
        );
        selectFile(container, oversizedFile);

        expect(screen.getByText("File size must not exceed 5 MB.")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Import CSV" })).toBeDisabled();
    });

    it("uploads a mixed result, displays counts and rejection details, and notifies the parent", async () => {
        const { container, onImported } = renderModal();
        const file = csvFile();
        selectFile(container, file);
        fireEvent.click(screen.getAllByRole("button", { name: "Import CSV" }).at(-1)!);

        expect(await screen.findByRole("heading", { name: "Import completed" })).toBeInTheDocument();
        expect(mockImportTransactions).toHaveBeenCalledWith(file);
        expectResultCount("Total rows", 4);
        expectResultCount("Inserted", 2);
        expectResultCount("Duplicates", 1);
        expectResultCount("Rejected", 1);
        expect(screen.getByText("Row 5")).toBeInTheDocument();
        expect(screen.getByText("Invalid transaction date")).toBeInTheDocument();
        expect(onImported).toHaveBeenCalledTimes(1);
    });

    it("renders a duplicate-only result and invokes the existing refresh callback", async () => {
        mockImportTransactions.mockResolvedValue(duplicateOnlyResult);
        const { container, onImported } = renderModal();
        selectFile(container, csvFile());
        fireEvent.click(screen.getByRole("button", { name: "Import CSV" }));

        expect(await screen.findByRole("heading", { name: "Import completed" })).toBeInTheDocument();
        expectResultCount("Total rows", 2);
        expectResultCount("Inserted", 0);
        expectResultCount("Duplicates", 2);
        expectResultCount("Rejected", 0);
        expect(onImported).toHaveBeenCalledTimes(1);
        expect(screen.queryByText("Rejected rows")).not.toBeInTheDocument();
    });

    it("handles an empty successful response using the existing response fields", async () => {
        mockImportTransactions.mockResolvedValue({
            ...duplicateOnlyResult,
            total_rows: 0,
            successful_count: 0,
            rejected_count: 0,
            inserted_count: 0,
            duplicate_count: 0,
        });
        const { container } = renderModal();
        selectFile(container, csvFile());
        fireEvent.click(screen.getByRole("button", { name: "Import CSV" }));

        expect(await screen.findByRole("heading", { name: "Import completed" })).toBeInTheDocument();
        expectResultCount("Total rows", 0);
        expectResultCount("Inserted", 0);
        expectResultCount("Duplicates", 0);
        expectResultCount("Rejected", 0);
    });

    it("shows the server-provided error detail when import fails", async () => {
        mockImportTransactions.mockRejectedValue({ response: { data: { detail: "Statement could not be parsed" } } });
        const { container } = renderModal();
        selectFile(container, csvFile());
        fireEvent.click(screen.getByRole("button", { name: "Import CSV" }));

        expect(await screen.findByText("Statement could not be parsed")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Import CSV" })).toBeEnabled();
    });

    it("shows a fallback message for network failures", async () => {
        mockImportTransactions.mockRejectedValue(new Error("Network unavailable"));
        const { container } = renderModal();
        selectFile(container, csvFile());
        fireEvent.click(screen.getByRole("button", { name: "Import CSV" }));

        expect(await screen.findByText("Unable to import transactions. Please try again.")).toBeInTheDocument();
    });

    it("shows upload progress, blocks repeated submissions, and disables close actions until complete", async () => {
        let finishImport!: (response: TransactionImportResponse) => void;
        mockImportTransactions.mockReturnValue(new Promise((resolve) => {
            finishImport = resolve;
        }));
        const { container, onClose } = renderModal();
        selectFile(container, csvFile());
        fireEvent.click(screen.getByRole("button", { name: "Import CSV" }));

        expect(screen.getByRole("button", { name: "Importing..." })).toBeDisabled();
        expect(screen.getByRole("button", { name: "Cancel" })).toBeDisabled();
        fireEvent.click(screen.getByRole("button", { name: "Importing..." }));
        expect(mockImportTransactions).toHaveBeenCalledTimes(1);
        expect(onClose).not.toHaveBeenCalled();

        await act(async () => finishImport(mixedResult));
        expect(await screen.findByRole("heading", { name: "Import completed" })).toBeInTheDocument();
    });

    it("closes from Cancel before upload and Done after a successful upload", async () => {
        const onClose = vi.fn();
        const { container } = renderModal(vi.fn(), onClose);
        fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
        expect(onClose).toHaveBeenCalledTimes(1);

        selectFile(container, csvFile());
        fireEvent.click(screen.getByRole("button", { name: "Import CSV" }));
        expect(await screen.findByRole("heading", { name: "Import completed" })).toBeInTheDocument();
        fireEvent.click(screen.getByRole("button", { name: "Done" }));
        expect(onClose).toHaveBeenCalledTimes(2);
    });

    it("refreshes the transaction list through the existing import-complete callback", async () => {
        mockGetTransactions
            .mockResolvedValueOnce(emptyTransactionList)
            .mockResolvedValueOnce(importedTransactionList);
        mockImportTransactions.mockResolvedValue({
            ...mixedResult,
            inserted_count: 1,
            duplicate_count: 0,
            rejected_count: 0,
            rejected_rows: [],
        });
        const view = render(<Transactions />);

        await waitFor(() => expect(mockGetTransactions).toHaveBeenCalledTimes(1));
        fireEvent.click(screen.getByRole("button", { name: "Import CSV" }));
        selectFile(view.container, csvFile());
        fireEvent.click(screen.getAllByRole("button", { name: "Import CSV" }).at(-1)!);

        expect(await screen.findByRole("heading", { name: "Import completed" })).toBeInTheDocument();
        expect(await screen.findByText("Imported lunch")).toBeInTheDocument();
        expect(mockGetTransactions).toHaveBeenCalledTimes(2);
    });
});
