import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Transactions from "../src/pages/Transactions";
import { getTransactions } from "../src/api/transactions";
import type { TransactionListResponse } from "../src/types/transaction";

vi.mock("../src/api/transactions", () => ({
    getTransactions: vi.fn(),
    createTransaction: vi.fn(),
    updateTransaction: vi.fn(),
    deleteTransaction: vi.fn(),
    importTransactions: vi.fn(),
    getTransaction: vi.fn(),
    getAllTransactions: vi.fn(),
}));
vi.mock("../src/components/CsvImportModal", () => ({ default: () => null }));

const mockGetTransactions = vi.mocked(getTransactions);

const emptyPage: TransactionListResponse = {
    total: 0,
    page: 1,
    limit: 10,
    total_pages: 0,
    transactions: [],
};

describe("Transactions date filters", () => {
    beforeEach(() => {
        mockGetTransactions.mockResolvedValue(emptyPage);
    });

    afterEach(() => {
        cleanup();
        vi.unstubAllEnvs();
    });

    it("sends selected date controls as inclusive timezone-aware IST day boundaries", async () => {
        vi.stubEnv("TZ", "America/Los_Angeles");
        render(<Transactions />);

        await waitFor(() => expect(mockGetTransactions).toHaveBeenCalledTimes(1));
        fireEvent.change(screen.getByLabelText("Filter transaction type"), {
            target: { value: "expense" },
        });
        await waitFor(() =>
            expect(mockGetTransactions).toHaveBeenLastCalledWith({
                page: 1,
                limit: 10,
                transaction_type: "expense",
            }),
        );

        fireEvent.change(screen.getByPlaceholderText("Filter by category"), {
            target: { value: "Food" },
        });
        fireEvent.change(screen.getByLabelText("Start date"), {
            target: { value: "2026-04-10" },
        });
        fireEvent.change(screen.getByLabelText("End date"), {
            target: { value: "2026-04-10" },
        });
        fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));

        await waitFor(() =>
            expect(mockGetTransactions).toHaveBeenLastCalledWith({
                page: 1,
                limit: 10,
                transaction_type: "expense",
                category: "Food",
                start_date: "2026-04-10T00:00:00+05:30",
                end_date: "2026-04-10T23:59:59.999999+05:30",
            }),
        );
    });

    it("resets transaction type, category, and dates when Clear filters is clicked", async () => {
        render(<Transactions />);

        await waitFor(() => expect(mockGetTransactions).toHaveBeenCalledTimes(1));
        fireEvent.change(screen.getByLabelText("Filter transaction type"), {
            target: { value: "expense" },
        });
        await waitFor(() =>
            expect(mockGetTransactions).toHaveBeenLastCalledWith({
                page: 1,
                limit: 10,
                transaction_type: "expense",
            }),
        );

        fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));

        expect(screen.getByLabelText("Filter transaction type")).toHaveValue("all");
        await waitFor(() =>
            expect(mockGetTransactions).toHaveBeenLastCalledWith({
                page: 1,
                limit: 10,
            }),
        );
    });
});
