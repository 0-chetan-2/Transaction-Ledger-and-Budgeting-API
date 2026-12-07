import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Analytics from "../src/pages/Analytics";
import { getCategoryAnalytics, getMonthlyAnalytics } from "../src/api/analytics";
import type { CategoryAnalyticsResponse, MonthlyAnalyticsResponse } from "../src/types/analytics";

vi.mock("recharts", () => import("./mocks/analytics-recharts"));
vi.mock("../src/api/analytics", () => ({
    getFinancialSummary: vi.fn(),
    getMonthlyAnalytics: vi.fn(),
    getCategoryAnalytics: vi.fn(),
}));

const mockGetMonthlyAnalytics = vi.mocked(getMonthlyAnalytics);
const mockGetCategoryAnalytics = vi.mocked(getCategoryAnalytics);

const monthlyResponse: MonthlyAnalyticsResponse = {
    year: 2025,
    months: [
        { month: 1, income: "10000", expenses: "2500", balance: "7500" },
        { month: 2, income: "7000", expenses: "3000", balance: "4000" },
    ],
};

const categoryResponse: CategoryAnalyticsResponse = {
    month: 6,
    year: 2025,
    categories: [
        { category: "Food", total: "1200" },
        { category: "Transport", total: "300" },
        { category: "Utilities", total: "500" },
    ],
};

function resolveAnalytics(
    monthly = monthlyResponse,
    categories = categoryResponse,
) {
    mockGetMonthlyAnalytics.mockResolvedValue(monthly);
    mockGetCategoryAnalytics.mockResolvedValue(categories);
}

describe("Analytics", () => {
    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(new Date("2025-06-15T12:00:00Z"));
        resolveAnalytics();
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
        vi.unstubAllEnvs();
    });

    it("renders monthly income and expense data and category labels, totals, and distribution", async () => {
        render(<Analytics />);

        expect(await screen.findByRole("img", { name: "Monthly income and expenses chart" }))
            .toHaveTextContent("January: Income 10000; Expenses 2500");
        expect(screen.getByRole("img", { name: "Monthly income and expenses chart" }))
            .toHaveTextContent("February: Income 7000; Expenses 3000");
        expect(await screen.findByText("Food")).toBeInTheDocument();
        expect(screen.getByText("Transport")).toBeInTheDocument();
        expect(screen.getByText("Utilities")).toBeInTheDocument();
        expect(screen.getByText("₹1,200.00")).toBeInTheDocument();
        expect(screen.getByText("₹300.00")).toBeInTheDocument();
        expect(screen.getByText("₹2,000.00")).toBeInTheDocument();
        expect(screen.getByText("60.0%")).toBeInTheDocument();
        expect(mockGetMonthlyAnalytics).toHaveBeenCalledWith(2025);
        expect(mockGetCategoryAnalytics).toHaveBeenCalledWith(6, 2025);
    });

    it("formats fractional, zero, and large category amounts as INR with two decimals", async () => {
        resolveAnalytics(
            monthlyResponse,
            {
                month: 6,
                year: 2025,
                categories: [
                    { category: "Food", total: "1250.50" },
                    { category: "Transport", total: "99.99" },
                    { category: "Coffee", total: "0.25" },
                    { category: "Rent", total: "10000.00" },
                    { category: "No spending", total: "0.00" },
                ],
            },
        );
        render(<Analytics />);

        expect(await screen.findAllByText("₹1,250.50")).toHaveLength(2);
        expect(screen.getAllByText("₹99.99")).toHaveLength(3);
        expect(screen.getByText("₹0.25")).toBeInTheDocument();
        expect(screen.getByText("₹10,000.00")).toBeInTheDocument();
        expect(screen.getByText("₹0.00")).toBeInTheDocument();
        expect(screen.getByText("₹11,350.74")).toBeInTheDocument();
    });

    it("formats monthly and category chart tooltip values and axis labels to two decimals", async () => {
        render(<Analytics />);

        expect(await screen.findAllByLabelText("Chart tooltip amount")).toHaveLength(2);
        expect(screen.getAllByLabelText("Chart tooltip amount")[0]).toHaveTextContent("₹99.99");
        expect(screen.getAllByLabelText("Chart tooltip amount")[1]).toHaveTextContent("₹99.99");
        expect(screen.getByLabelText("Chart axis amount")).toHaveTextContent("₹1,250.50");
    });

    it("requests new yearly and monthly data when the period selectors change", async () => {
        render(<Analytics />);

        await screen.findByRole("img", { name: "Monthly income and expenses chart" });
        fireEvent.change(screen.getByLabelText("Select year"), {
            target: { value: "2024" },
        });
        await waitFor(() => {
            expect(mockGetMonthlyAnalytics).toHaveBeenCalledWith(2024);
            expect(mockGetCategoryAnalytics).toHaveBeenCalledWith(6, 2024);
        });

        fireEvent.change(screen.getByLabelText("Select month"), {
            target: { value: "12" },
        });
        await waitFor(() => expect(mockGetCategoryAnalytics).toHaveBeenCalledWith(12, 2024));
    });

    it("initializes the analysis month and year using IST across a browser timezone boundary", async () => {
        vi.stubEnv("TZ", "America/Los_Angeles");
        vi.setSystemTime(new Date("2025-12-31T19:00:00Z"));
        expect(new Date().getMonth()).toBe(11);
        resolveAnalytics(
            { year: 2026, months: [] },
            { month: 1, year: 2026, categories: [] },
        );
        render(<Analytics />);

        expect(screen.getByLabelText("Select month")).toHaveValue("1");
        expect(screen.getByLabelText("Select year")).toHaveValue("2026");
        await waitFor(() => {
            expect(mockGetMonthlyAnalytics).toHaveBeenCalledWith(2026);
            expect(mockGetCategoryAnalytics).toHaveBeenCalledWith(1, 2026);
        });
    });

    it("renders empty monthly and category analytics states", async () => {
        resolveAnalytics(
            { year: 2025, months: [] },
            { month: 6, year: 2025, categories: [] },
        );
        render(<Analytics />);

        expect(await screen.findByText("No monthly analytics available for 2025.")).toBeInTheDocument();
        expect(screen.getByText("No category spending found for this period.")).toBeInTheDocument();
    });

    it("shows loading states while the monthly and category requests are pending", () => {
        mockGetMonthlyAnalytics.mockReturnValue(new Promise(() => {}));
        mockGetCategoryAnalytics.mockReturnValue(new Promise(() => {}));
        render(<Analytics />);

        expect(screen.getByText("Loading monthly analytics...")).toBeInTheDocument();
        expect(screen.getByText("Loading category analytics...")).toBeInTheDocument();
    });

    it("shows both API errors and replaces previously displayed values after a failed period request", async () => {
        mockGetMonthlyAnalytics.mockImplementation(async (year) => {
            if (year !== 2025) throw new Error("monthly request failed");
            return monthlyResponse;
        });
        mockGetCategoryAnalytics.mockImplementation(async (month, year) => {
            if (month !== 6 || year !== 2025) throw new Error("category request failed");
            return categoryResponse;
        });
        const errorSpy = vi.spyOn(console, "error").mockImplementation(() => {});
        render(<Analytics />);

        expect(await screen.findByText("Food")).toBeInTheDocument();
        fireEvent.change(screen.getByLabelText("Select year"), {
            target: { value: "2024" },
        });

        expect(await screen.findByText("Unable to load monthly analytics. Please try again."))
            .toBeInTheDocument();
        expect(await screen.findByText("Unable to load category analytics."))
            .toBeInTheDocument();
        expect(screen.queryByText("Food")).not.toBeInTheDocument();
        await waitFor(() => expect(errorSpy).toHaveBeenCalledTimes(2));
    });
});
