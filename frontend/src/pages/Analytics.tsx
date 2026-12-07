
import { useCallback, useEffect, useState } from "react";
import { CalendarDays, RefreshCw } from "lucide-react";
import {
    Bar,
    BarChart,
    CartesianGrid,
    Legend,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from "recharts";

import { getMonthlyAnalytics } from "../api/analytics";
import type { MonthlyAnalyticsItem } from "../types/analytics";
import {
    PieChart,
    Pie,
    Cell,
} from "recharts";

import { getCategoryAnalytics } from "../api/analytics";
import type { CategoryAnalyticsItem } from "../types/analytics";
import { getCurrentIstCalendarMonth } from "../utils/istCalendar";

import "./Analytics.css";

const MONTHS = [
    "January", "February", "March", "April",
    "May", "June", "July", "August",
    "September", "October", "November", "December",
];

const CATEGORY_COLORS = [
    "#32b982",
    "#5b9cf5",
    "#e9ae55",
    "#a78bfa",
    "#ef6464",
    "#42b8c5",
    "#d68cba",
    "#8c9ba8",
];

const INR_CURRENCY_FORMATTER = new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
});

const formatCurrency = (value: number) => INR_CURRENCY_FORMATTER.format(value);

function Analytics() {
    const currentPeriod = getCurrentIstCalendarMonth();

    const [month, setMonth] = useState(currentPeriod.month);
    const [year, setYear] = useState(currentPeriod.year);
    const [monthlyData, setMonthlyData] = useState<MonthlyAnalyticsItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [refreshKey, setRefreshKey] = useState(0);
    const [categoryData, setCategoryData] = useState<CategoryAnalyticsItem[]>([]);
    const [categoryLoading, setCategoryLoading] = useState(true);
    const [categoryError, setCategoryError] = useState("");


    const categoryChartData = categoryData.map((item) => ({
        name: item.category,
        value: Number(item.total),
    }));

    const totalCategorySpending = categoryChartData.reduce(
        (total, item) => total + item.value,
        0
    );

    const fetchAnalytics = useCallback(async () => {
        try {
            setLoading(true);
            setError("");

            const response = await getMonthlyAnalytics(year);
            setMonthlyData(response.months);
        } catch (err) {
            console.error("Failed to fetch monthly analytics:", err);
            setError("Unable to load monthly analytics. Please try again.");
        } finally {
            setLoading(false);
        }
    }, [year]);

    const fetchCategoryAnalytics = useCallback(async () => {
        try {
            setCategoryLoading(true);
            setCategoryError("");

            const response = await getCategoryAnalytics(month, year);
            setCategoryData(response.categories);
        } catch (err) {
            console.error("Failed to fetch category analytics:", err);
            setCategoryError("Unable to load category analytics.");
        } finally {
            setCategoryLoading(false);
        }
    }, [month, year]);

    useEffect(() => {
        fetchCategoryAnalytics();
    }, [fetchCategoryAnalytics, refreshKey]);

    useEffect(() => {
        fetchAnalytics();
    }, [fetchAnalytics, refreshKey]);

    const chartData = monthlyData.map((item) => ({
        month: MONTHS[item.month - 1] ?? `Month ${item.month}`,
        income: Number(item.income),
        expenses: Number(item.expenses),
    }));

    return (
        <div className="analytics-page">
            <div className="analytics-header">
                <div>
                    <span className="analytics-eyebrow">FINANCIAL INSIGHTS</span>
                    <h1>Financial Analytics</h1>
                    <p>Understand your income, spending and savings.</p>
                </div>

                <button
                    className="analytics-refresh"
                    onClick={() => setRefreshKey((previous) => previous + 1)}
                    disabled={loading}
                >
                    <RefreshCw size={16} />
                    Refresh
                </button>
            </div>

            <div className="analytics-filters">
                <div className="analytics-filter-label">
                    <CalendarDays size={17} />
                    <span>Analysis period</span>
                </div>

                <div className="analytics-filter-controls">
                    <select
                        value={month}
                        onChange={(event) => setMonth(Number(event.target.value))}
                        aria-label="Select month"
                    >
                        {MONTHS.map((name, index) => (
                            <option key={name} value={index + 1}>
                                {name}
                            </option>
                        ))}
                    </select>

                    <select
                        value={year}
                        onChange={(event) => setYear(Number(event.target.value))}
                        aria-label="Select year"
                    >
                        {Array.from(
                            { length: 5 },
                            (_, index) => currentPeriod.year - index
                        ).map((value) => (
                            <option key={value} value={value}>
                                {value}
                            </option>
                        ))}
                    </select>
                </div>
            </div>

            <section className="analytics-section">
                <div className="analytics-section-heading">
                    <div>
                        <h2>Income vs. Expenses</h2>
                        <p>Monthly financial activity for {year}</p>
                    </div>
                </div>

                <div className="analytics-chart-card">
                    {loading ? (
                        <div className="analytics-state">
                            Loading monthly analytics...
                        </div>
                    ) : error ? (
                        <div className="analytics-state analytics-error">
                            <p>{error}</p>
                            <button onClick={() => setRefreshKey((previous) => previous + 1)}>
                                Try again
                            </button>
                        </div>
                    ) : chartData.length === 0 ? (
                        <div className="analytics-state">
                            No monthly analytics available for {year}.
                        </div>
                    ) : (
                        <ResponsiveContainer width="100%" height={320}>
                            <BarChart
                                data={chartData}
                                margin={{ top: 15, right: 15, left: 10, bottom: 5 }}
                            >
                                <CartesianGrid
                                    stroke="#30363b"
                                    strokeDasharray="3 3"
                                    vertical={false}
                                />

                                <XAxis
                                    dataKey="month"
                                    stroke="#84919e"
                                    tick={{ fill: "#9ca3af", fontSize: 11 }}
                                    tickLine={false}
                                    axisLine={false}
                                />

                                <YAxis
                                    stroke="#84919e"
                                    tick={{ fill: "#9ca3af", fontSize: 11 }}
                                    tickLine={false}
                                    axisLine={false}
                                    tickFormatter={(value) => formatCurrency(Number(value))}
                                />

                                <Tooltip
                                    formatter={(value) => formatCurrency(Number(value))}
                                    contentStyle={{
                                        backgroundColor: "#1b2024",
                                        border: "1px solid #30363b",
                                        borderRadius: "8px",
                                        color: "#f3f4f6",
                                    }}
                                    labelStyle={{ color: "#9ca3af" }}
                                />

                                <Legend />

                                <Bar
                                    dataKey="income"
                                    name="Income"
                                    fill="#32b982"
                                    radius={[4, 4, 0, 0]}
                                />

                                <Bar
                                    dataKey="expenses"
                                    name="Expenses"
                                    fill="#ef6464"
                                    radius={[4, 4, 0, 0]}
                                />
                            </BarChart>
                        </ResponsiveContainer>
                    )}
                </div>
            </section>
            <section className="analytics-section">
                <div className="analytics-section-heading">
                    <div>
                        <h2>Spending by Category</h2>
                        <p>
                            Expense distribution for {MONTHS[month - 1]} {year}
                        </p>
                    </div>
                </div>

                <div className="category-analytics-card">
                    {categoryLoading ? (
                        <div className="analytics-state">
                            Loading category analytics...
                        </div>
                    ) : categoryError ? (
                        <div className="analytics-state analytics-error">
                            {categoryError}
                        </div>
                    ) : categoryChartData.length === 0 || totalCategorySpending === 0 ? (
                        <div className="analytics-state">
                            No category spending found for this period.
                        </div>
                    ) : (
                        <>
                            <div className="category-chart">
                                <ResponsiveContainer width="100%" height={300}>
                                    <PieChart>
                                        <Pie
                                            data={categoryChartData}
                                            dataKey="value"
                                            nameKey="name"
                                            cx="50%"
                                            cy="50%"
                                            innerRadius={75}
                                            outerRadius={110}
                                            paddingAngle={3}
                                        >
                                            {categoryChartData.map((entry, index) => (
                                                <Cell
                                                    key={`${entry.name}-${index}`}
                                                    fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]}
                                                />
                                            ))}
                                        </Pie>

                                        <Tooltip
                                            formatter={(value) => formatCurrency(Number(value))}
                                            contentStyle={{
                                                backgroundColor: "#1b2024",
                                                border: "1px solid #30363b",
                                                borderRadius: "8px",
                                                color: "#f3f4f6",
                                            }}
                                        />
                                    </PieChart>
                                </ResponsiveContainer>

                                <div className="category-chart-total">
                                    <span>Total expenses</span>
                                    <strong>{formatCurrency(totalCategorySpending)}</strong>
                                </div>
                            </div>

                            <div className="category-legend">
                                {categoryChartData.map((item, index) => {
                                    const percentage =
                                        (item.value / totalCategorySpending) * 100;

                                    return (
                                        <div className="category-legend-item" key={`${item.name}-${index}`}>
                                            <div className="category-legend-name">
                                                <span
                                                    className="category-color-dot"
                                                    style={{
                                                        backgroundColor:
                                                            CATEGORY_COLORS[index % CATEGORY_COLORS.length],
                                                    }}
                                                />
                                                <span>{item.name}</span>
                                            </div>

                                            <div className="category-legend-values">
                                                <strong>{formatCurrency(item.value)}</strong>
                                                <span>{percentage.toFixed(1)}%</span>
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                        </>
                    )}
                </div>
            </section>
        </div>
    );
}

export default Analytics;
