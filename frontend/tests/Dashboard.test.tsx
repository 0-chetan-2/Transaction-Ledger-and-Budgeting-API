import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import Dashboard from "../src/pages/Dashboard";
import { getFinancialSummary, getMonthlyAnalytics } from "../src/api/analytics";
import { getTransactions } from "../src/api/transactions";
import type { FinancialSummary, MonthlyAnalyticsResponse } from "../src/types/analytics";
import type { TransactionListResponse, TransactionResponse } from "../src/types/transaction";

vi.mock("recharts", () => import("./mocks/recharts"));
vi.mock("../src/api/analytics", () => ({
    getFinancialSummary: vi.fn(),
    getMonthlyAnalytics: vi.fn(),
    getCategoryAnalytics: vi.fn(),
}));
vi.mock("../src/api/transactions", () => ({
    getTransactions: vi.fn(),
    getAllTransactions: vi.fn(),
}));

const mockGetFinancialSummary = vi.mocked(getFinancialSummary);
const mockGetMonthlyAnalytics = vi.mocked(getMonthlyAnalytics);
const mockGetTransactions = vi.mocked(getTransactions);

const summary: FinancialSummary = {
    total_income: "12500.50",
    total_expenses: "4200.25",
    net_balance: "8300.25",
};

const monthly: MonthlyAnalyticsResponse = {
    year: 2025,
    months: [
        { month: 1, income: "10000.00", expenses: "2500.00", balance: "7500.00" },
        { month: 2, income: "7000.00", expenses: "3000.00", balance: "4000.00" },
    ],
};

function transaction(
    id: string,
    description: string,
    amount: string,
    transaction_type: TransactionResponse["transaction_type"],
    created_at: string,
): TransactionResponse {
    return {
        id,
        user_id: "user-1",
        amount,
        transaction_type,
        category: transaction_type === "income" ? "Salary" : "Food",
        description,
        transaction_date: created_at,
        merchant: null,
        source: "manual",
        external_reference: null,
        created_at,
    };
}

const recentTransactions: TransactionResponse[] = [
    transaction("t3", "Third latest", "3.25", "expense", "2025-06-03T10:00:00Z"),
    transaction("t1", "Latest income", "1500.25", "income", "2025-06-05T10:00:00Z"),
    transaction("t5", "Fifth latest", "5.00", "expense", "2025-06-01T10:00:00Z"),
    transaction("t2", "Second latest", "25.50", "expense", "2025-06-04T10:00:00Z"),
    transaction("t4", "Fourth latest", "4.00", "income", "2025-06-02T10:00:00Z"),
];

const transactionPage: TransactionListResponse = {
    total: 5,
    page: 1,
    limit: 5,
    total_pages: 1,
    transactions: recentTransactions,
};

function renderDashboard() {
    return render(
        <MemoryRouter>
            <Dashboard />
        </MemoryRouter>,
    );
}

function resolveDashboard(
    summaryResponse = summary,
    monthlyResponse = monthly,
    transactionsResponse = transactionPage,
) {
    mockGetFinancialSummary.mockResolvedValue(summaryResponse);
    mockGetMonthlyAnalytics.mockResolvedValue(monthlyResponse);
    mockGetTransactions.mockResolvedValue(transactionsResponse);
}

describe("Dashboard", () => {
    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(new Date("2025-06-15T12:00:00Z"));
        resolveDashboard();
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
        vi.unstubAllEnvs();
    });

    it("renders summary cards with currency formatting and monthly chart data", async () => {
        renderDashboard();

        const incomeCard = screen.getByText("Total income").parentElement;
        const expenseCard = screen.getByText("Total expenses").parentElement;
        const balanceCard = screen.getByText("Total balance").parentElement;

        await screen.findByRole("img", { name: "Monthly income and expenses chart" });
        expect(incomeCard).toHaveTextContent("₹12,500.50");
        expect(expenseCard).toHaveTextContent("₹4,200.25");
        expect(balanceCard).toHaveTextContent("₹8,300.25");
        expect(screen.getByRole("img", { name: "Monthly income and expenses chart" }))
            .toHaveTextContent("Jan: Income 10000; Expenses 2500");
        expect(screen.getByRole("img", { name: "Monthly income and expenses chart" }))
            .toHaveTextContent("Feb: Income 7000; Expenses 3000");
        expect(mockGetMonthlyAnalytics).toHaveBeenCalledWith(2025);
    });

    it("requests the new IST year when the browser is still on December 31", async () => {
        vi.stubEnv("TZ", "America/Los_Angeles");
        vi.setSystemTime(new Date("2025-12-31T19:00:00Z"));
        expect(new Date().getFullYear()).toBe(2025);
        expect(new Date().getMonth()).toBe(11);
        expect(new Date().getDate()).toBe(31);
        resolveDashboard(summary, { year: 2026, months: [] }, transactionPage);

        renderDashboard();

        expect(await screen.findByText("No monthly analytics available yet.")).toBeInTheDocument();
        expect(mockGetMonthlyAnalytics).toHaveBeenCalledWith(2026);
        expect(screen.getByText("2026")).toBeInTheDocument();
    });

    it("renders zero-value summary and an empty monthly chart state", async () => {
        resolveDashboard(
            { total_income: "0.00", total_expenses: "0.00", net_balance: "0.00" },
            { year: 2025, months: [] },
            { ...transactionPage, total: 0, transactions: [] },
        );
        renderDashboard();

        expect(await screen.findByText("No monthly analytics available yet.")).toBeInTheDocument();
        expect(screen.getByText("Total income").parentElement).toHaveTextContent("₹0.00");
        expect(screen.getByText("Total expenses").parentElement).toHaveTextContent("₹0.00");
        expect(screen.getByText("Total balance").parentElement).toHaveTextContent("₹0.00");
        expect(screen.getByText(/No transactions yet/)).toBeInTheDocument();
    });

    it("shows the five API-requested recent transactions newest first with income and expense signs", async () => {
        renderDashboard();

        expect(await screen.findByText("Latest income")).toBeInTheDocument();
        expect(screen.getByText("+₹1,500.25")).toBeInTheDocument();
        expect(screen.getByText("-₹25.50")).toBeInTheDocument();
        expect(screen.getByText("Second latest")).toBeInTheDocument();
        expect(screen.getByText("Third latest")).toBeInTheDocument();
        expect(screen.getByText("Fourth latest")).toBeInTheDocument();
        expect(screen.getByText("Fifth latest")).toBeInTheDocument();
        expect(mockGetTransactions).toHaveBeenCalledWith({
            page: 1,
            limit: 5,
            sort_by: "created_at",
        });

        const text = document.body.textContent ?? "";
        const descriptions = ["Latest income", "Second latest", "Third latest", "Fourth latest", "Fifth latest"];
        expect(descriptions.map((description) => text.indexOf(description)))
            .toEqual([...descriptions].map((description) => text.indexOf(description)).sort((a, b) => a - b));
    });

    it("shows independent loading indicators while dashboard requests are pending", () => {
        mockGetFinancialSummary.mockReturnValue(new Promise(() => {}));
        mockGetMonthlyAnalytics.mockReturnValue(new Promise(() => {}));
        mockGetTransactions.mockReturnValue(new Promise(() => {}));
        renderDashboard();

        expect(screen.getAllByText("Loading...")).toHaveLength(4);
        expect(screen.getByText("Loading recent transactions...")).toBeInTheDocument();
        expect(screen.getByText("Loading monthly analytics...")).toBeInTheDocument();
    });

    it("reports API failures and does not render stale summary or transaction values", async () => {
        mockGetFinancialSummary.mockRejectedValue(new Error("summary request failed"));
        mockGetMonthlyAnalytics.mockRejectedValue(new Error("monthly request failed"));
        mockGetTransactions.mockRejectedValue(new Error("transactions request failed"));
        const errorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
        renderDashboard();

        expect(await screen.findByText("Unable to load financial summary.")).toBeInTheDocument();
        expect(screen.getByText("Unable to load recent transactions.")).toBeInTheDocument();
        expect(screen.getByText("Unable to load monthly analytics.")).toBeInTheDocument();
        expect(screen.getByText("Total income").parentElement).toHaveTextContent("--");
        expect(screen.getByText("Total expenses").parentElement).toHaveTextContent("--");
        expect(screen.queryByText("Latest income")).not.toBeInTheDocument();
        await waitFor(() => expect(errorSpy).toHaveBeenCalledTimes(3));
    });
});
