import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Budgets from "../src/pages/Budgets";
import { getBudgets } from "../src/api/budgets";
import { getAllTransactions } from "../src/api/transactions";
import type { BudgetResponse } from "../src/types/budget";
import type { TransactionResponse } from "../src/types/transaction";

vi.mock("../src/api/budgets", () => ({
    getBudgets: vi.fn(),
    createBudget: vi.fn(),
    updateBudget: vi.fn(),
    deleteBudget: vi.fn(),
}));

vi.mock("../src/api/transactions", () => ({
    getAllTransactions: vi.fn(),
}));

const budget: BudgetResponse = {
    id: "budget-food",
    user_id: "user-1",
    category: "Food",
    amount: "1.00",
    month: 6,
    year: 2025,
    created_at: "2025-06-01T00:00:00+05:30",
};

const transaction = (
    id: string,
    amount: string,
    category: string,
    transaction_type: TransactionResponse["transaction_type"],
    transaction_date: string,
): TransactionResponse => ({
    id,
    user_id: "user-1",
    amount,
    transaction_type,
    category,
    description: null,
    transaction_date,
    merchant: null,
    source: "manual",
    external_reference: null,
    created_at: transaction_date,
});

const juneTransactions: TransactionResponse[] = [
    transaction("first-day", "0.10", "food", "expense", "2025-06-01T00:00:00+05:30"),
    transaction("mid-month", "0.20", "Food", "expense", "2025-06-15T12:00:00+05:30"),
    transaction("last-microsecond", "0.30", "FOOD", "expense", "2025-06-30T23:59:59.999999+05:30"),
    transaction("other-category", "5.00", "Transport", "expense", "2025-06-20T12:00:00+05:30"),
    transaction("income", "99.99", "Food", "income", "2025-06-20T12:00:00+05:30"),
    transaction("previous-month", "50.00", "Food", "expense", "2025-05-31T23:59:59.999999+05:30"),
    transaction("next-month", "50.00", "Food", "expense", "2025-07-01T00:00:00+05:30"),
];

const mockGetBudgets = vi.mocked(getBudgets);
const mockGetAllTransactions = vi.mocked(getAllTransactions);

function serveSelectedMonthExpenses() {
    mockGetAllTransactions.mockImplementation(async (filters) => {
        const start = Date.parse(filters.start_date ?? "");
        const end = Date.parse(filters.end_date ?? "");

        return juneTransactions.filter((row) => {
            const timestamp = Date.parse(row.transaction_date);
            return row.transaction_type === filters.transaction_type &&
                timestamp >= start && timestamp <= end;
        });
    });
}

describe("budget spending", () => {
    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(new Date("2025-06-15T00:00:00Z"));
        mockGetBudgets.mockResolvedValue([budget]);
        serveSelectedMonthExpenses();
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
        vi.unstubAllEnvs();
    });

    it("sums matching expenses in paise and displays spent, remaining, and utilization", async () => {
        render(<Budgets />);

        expect(await screen.findByText("₹0.60")).toBeInTheDocument();
        expect(screen.getByText("₹0.40 remaining")).toBeInTheDocument();
        expect(screen.getByText("60.0% used")).toBeInTheDocument();
        expect(mockGetAllTransactions).toHaveBeenCalledWith({
            transaction_type: "expense",
            start_date: "2025-06-01T00:00:00+05:30",
            end_date: "2025-06-30T23:59:59.999999+05:30",
        });
    });

    it("rounds ₹12.35 of spending against a ₹100 budget to 12.4 percent", async () => {
        mockGetBudgets.mockResolvedValue([{ ...budget, amount: "100.00" }]);
        mockGetAllTransactions.mockResolvedValue([
            transaction("rounding-12-35", "12.35", "Food", "expense", "2025-06-15T12:00:00+05:30"),
        ]);
        render(<Budgets />);

        expect(await screen.findByText("12.4% used")).toBeInTheDocument();
        expect(screen.getByText("₹12.35")).toBeInTheDocument();
        expect(screen.getByText("₹87.65 remaining")).toBeInTheDocument();
    });

    it("rounds ₹40 of spending against a ₹175 budget to 22.9 percent", async () => {
        mockGetBudgets.mockResolvedValue([{ ...budget, amount: "175.00" }]);
        mockGetAllTransactions.mockResolvedValue([
            transaction("rounding-40-175", "40.00", "Food", "expense", "2025-06-15T12:00:00+05:30"),
        ]);
        render(<Budgets />);

        expect(await screen.findByText("22.9% used")).toBeInTheDocument();
        expect(screen.getByText("₹40.00")).toBeInTheDocument();
        expect(screen.getByText("₹135.00 remaining")).toBeInTheDocument();
    });

    it("shows zero spent and the full remaining amount when no transactions match", async () => {
        mockGetAllTransactions.mockResolvedValue([
            juneTransactions[3], // Another category's expense.
        ]);
        render(<Budgets />);

        expect(await screen.findByText("₹0.00")).toBeInTheDocument();
        expect(screen.getByText("₹1.00 remaining")).toBeInTheDocument();
        expect(screen.getByText("0.0% used")).toBeInTheDocument();
    });

    it.each([
        {
            label: "equal to",
            budgetAmount: "1.00",
            spentAmount: "1.00",
            utilization: "100.0% used",
            remaining: "₹0.00 remaining",
            overBudget: false,
        },
        {
            label: "greater than",
            budgetAmount: "1.00",
            spentAmount: "1.50",
            utilization: "150.0% used",
            remaining: "₹0.50 over budget",
            overBudget: true,
        },
    ])("preserves progress behavior when spending is $label the budget", async ({
        budgetAmount,
        spentAmount,
        utilization,
        remaining,
        overBudget,
    }) => {
        mockGetBudgets.mockResolvedValue([{ ...budget, amount: budgetAmount }]);
        mockGetAllTransactions.mockResolvedValue([
            transaction("budget-boundary", spentAmount, "Food", "expense", "2025-06-15T12:00:00+05:30"),
        ]);
        const { container } = render(<Budgets />);

        expect(await screen.findByText(utilization)).toBeInTheDocument();
        expect(screen.getByText(remaining)).toBeInTheDocument();
        const progress = container.querySelector(".budget-progress-fill");
        if (overBudget) {
            expect(progress).toHaveClass("over-budget");
        } else {
            expect(progress).not.toHaveClass("over-budget");
        }
    });

    it("shows loading while the budget request is pending", () => {
        mockGetBudgets.mockReturnValue(new Promise(() => {}));
        render(<Budgets />);

        expect(screen.getByText("Loading budgets...")).toBeInTheDocument();
    });

    it("renders the empty-budget state", async () => {
        mockGetBudgets.mockResolvedValue([]);
        render(<Budgets />);

        expect(await screen.findByText("No budgets for this period")).toBeInTheDocument();
    });

    it("renders an API error and offers a retry", async () => {
        mockGetBudgets.mockRejectedValue(new Error("request failed"));
        const error = vi.spyOn(console, "error").mockImplementation(() => {});
        render(<Budgets />);

        expect(await screen.findByText("Unable to load budget data. Please try again.")).toBeInTheDocument();
        expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
        error.mockRestore();
    });

    it("selects the IST month and requests the exact December-to-January range", async () => {
        vi.stubEnv("TZ", "America/Los_Angeles");
        vi.setSystemTime(new Date("2025-12-31T19:00:00Z"));
        expect(new Date().getMonth()).toBe(11);
        mockGetBudgets.mockResolvedValue([]);
        render(<Budgets />);

        expect(screen.getByLabelText("Select month")).toHaveValue("1");
        expect(screen.getByLabelText("Select year")).toHaveValue("2026");
        await waitFor(() => {
            expect(mockGetBudgets).toHaveBeenCalledWith(1, 2026);
            expect(mockGetAllTransactions).toHaveBeenCalledWith({
                transaction_type: "expense",
                start_date: "2026-01-01T00:00:00+05:30",
                end_date: "2026-01-31T23:59:59.999999+05:30",
            });
        });

        fireEvent.change(screen.getByLabelText("Select month"), {
            target: { value: "12" },
        });
        await waitFor(() => {
            expect(mockGetBudgets).toHaveBeenCalledWith(12, 2026);
            expect(mockGetAllTransactions).toHaveBeenCalledWith({
                transaction_type: "expense",
                start_date: "2026-12-01T00:00:00+05:30",
                end_date: "2026-12-31T23:59:59.999999+05:30",
            });
        });
    });

    it("renders the empty-transaction state as zero spending for an existing budget", async () => {
        mockGetAllTransactions.mockResolvedValue([]);
        render(<Budgets />);

        expect(await screen.findByText("₹0.00")).toBeInTheDocument();
        expect(screen.getByText("₹1.00 remaining")).toBeInTheDocument();
    });
});

describe("budget modal accessibility", () => {
    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(new Date("2025-06-15T00:00:00Z"));
        mockGetBudgets.mockResolvedValue([budget]);
        serveSelectedMonthExpenses();
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
        document.body.style.overflow = "";
    });

    it("supports Escape, focus trap, focus restoration, scroll lock, and backdrop close on create dialog", async () => {
        render(<Budgets />);
        const trigger = await screen.findByRole("button", { name: "Create budget" });
        trigger.focus();

        fireEvent.click(trigger);
        const dialog = screen.getByRole("dialog", { name: "Create budget" });
        expect(dialog).toHaveAttribute("aria-modal", "true");
        expect(document.body.style.overflow).toBe("hidden");

        const categoryInput = screen.getByPlaceholderText("e.g. Food, Shopping, Travel");
        expect(categoryInput).toHaveFocus();

        const closeBtn = screen.getByRole("button", { name: "Close budget form" });
        const submitBtn = dialog.querySelector<HTMLButtonElement>('button[type="submit"]')!;

        closeBtn.focus();
        fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
        expect(submitBtn).toHaveFocus();

        fireEvent.keyDown(document, { key: "Tab" });
        expect(closeBtn).toHaveFocus();

        fireEvent.keyDown(document, { key: "Escape" });
        expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
        expect(document.body.style.overflow).toBe("");
        expect(trigger).toHaveFocus();

        fireEvent.click(trigger);
        const overlay = screen.getByRole("dialog").parentElement!;
        fireEvent.mouseDown(overlay);
        expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
        expect(trigger).toHaveFocus();
    });

    it("supports Escape, focus trap, focus restoration, scroll lock, and backdrop close on delete confirmation dialog", async () => {
        render(<Budgets />);
        const deleteTrigger = await screen.findByRole("button", { name: "Delete" });
        deleteTrigger.focus();

        fireEvent.click(deleteTrigger);
        const alertDialog = screen.getByRole("alertdialog", { name: "Delete budget?" });
        expect(alertDialog).toHaveAttribute("aria-modal", "true");
        expect(document.body.style.overflow).toBe("hidden");

        const cancelBtn = screen.getByRole("button", { name: "Cancel" });
        const confirmBtn = screen.getByRole("button", { name: "Delete budget" });
        expect(cancelBtn).toHaveFocus();

        fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
        expect(confirmBtn).toHaveFocus();

        fireEvent.keyDown(document, { key: "Tab" });
        expect(cancelBtn).toHaveFocus();

        fireEvent.keyDown(document, { key: "Escape" });
        expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
        expect(document.body.style.overflow).toBe("");
        expect(deleteTrigger).toHaveFocus();

        fireEvent.click(deleteTrigger);
        const overlay = screen.getByRole("alertdialog").parentElement!;
        fireEvent.mouseDown(overlay);
        expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
        expect(deleteTrigger).toHaveFocus();
    });
});
