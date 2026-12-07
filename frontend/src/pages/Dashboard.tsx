
import { useEffect, useState } from "react";
import {
  Plus,
  ArrowUpRight,
  ArrowDownRight,
} from "lucide-react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from "recharts";

import {
  getFinancialSummary,
  getMonthlyAnalytics,
} from "../api/analytics";

import type {
  FinancialSummary,
  MonthlyAnalyticsResponse,
} from "../types/analytics";

import { useNavigate } from "react-router-dom";

import "../App.css";
import { getTransactions } from "../api/transactions";
import type { TransactionResponse } from "../types/transaction";
import { getCurrentIstCalendarMonth } from "../utils/istCalendar";

const monthNames = [
  "Jan", "Feb", "Mar", "Apr",
  "May", "Jun", "Jul", "Aug",
  "Sep", "Oct", "Nov", "Dec",
];

const formatDate = (date: string) => {
  return new Date(date).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
};

const formatCurrency = (value: string) => {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number(value));
};

function Dashboard() {
  const navigate = useNavigate();
  const currentIstYear = getCurrentIstCalendarMonth().year;

  const [summary, setSummary] =
    useState<FinancialSummary | null>(null);

  const [summaryLoading, setSummaryLoading] = useState(true);
  const [summaryError, setSummaryError] = useState("");

  const [monthlyData, setMonthlyData] =
    useState<MonthlyAnalyticsResponse | null>(null);

  const [monthlyLoading, setMonthlyLoading] = useState(true);
  const [monthlyError, setMonthlyError] = useState("");

  const [recentTransactions, setRecentTransactions] = useState<
    TransactionResponse[]
  >([]);

  const [transactionsLoading, setTransactionsLoading] = useState(true);
  const [transactionsError, setTransactionsError] = useState("");
  useEffect(() => {
    const fetchSummary = async () => {
      try {
        setSummaryLoading(true);
        setSummaryError("");

        const data = await getFinancialSummary();
        setSummary(data);
      } catch (error) {
        console.error("Failed to fetch financial summary:", error);
        setSummaryError("Unable to load financial summary.");
      } finally {
        setSummaryLoading(false);
      }
    };

    fetchSummary();
  }, []);

  useEffect(() => {
    const fetchMonthlyData = async () => {
      try {
        setMonthlyLoading(true);
        setMonthlyError("");

        const data = await getMonthlyAnalytics(currentIstYear);

        setMonthlyData(data);
      } catch (error) {
        console.error("Failed to fetch monthly analytics:", error);
        setMonthlyError("Unable to load monthly analytics.");
      } finally {
        setMonthlyLoading(false);
      }
    };

    fetchMonthlyData();
  }, [currentIstYear]);

  useEffect(() => {
    const fetchRecentTransactions = async () => {
      try {
        setTransactionsLoading(true);
        setTransactionsError("");

        const response = await getTransactions({
          page: 1,
          limit: 5,
          sort_by: "created_at",
        });
        const latestTransactions = [...response.transactions].sort(
          (a, b) =>
            new Date(b.created_at).getTime() -
            new Date(a.created_at).getTime()
        );

        setRecentTransactions(latestTransactions);
      } catch (error) {
        console.error("Failed to fetch recent transactions:", error);
        setTransactionsError("Unable to load recent transactions.");
      } finally {
        setTransactionsLoading(false);
      }
    };

    fetchRecentTransactions();
  }, []);
  const savingsRate =
    summary && Number(summary.total_income) > 0
      ? (
        (Number(summary.net_balance) /
          Number(summary.total_income)) *
        100
      ).toFixed(1)
      : "0.0";

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow">FINANCIAL OVERVIEW</div>
          <h1>Overview</h1>
          <p className="page-description">
            Here's what's happening with your money.
          </p>
        </div>

        <button
          className="primary-button"
          onClick={() => navigate("/transactions")}
        >
          <Plus size={17} />
          Add transaction
        </button>
      </section>

      <section className="metrics-grid">
        <div className="metric-card">
          <div className="metric-label">Total balance</div>

          <div className="metric-value">
            {summaryLoading
              ? "Loading..."
              : summary
                ? formatCurrency(summary.net_balance)
                : "--"}
          </div>

          <div className="metric-footnote">
            Across all recorded transactions
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-label">Total income</div>

          <div className="metric-value">
            {summaryLoading
              ? "Loading..."
              : summary
                ? formatCurrency(summary.total_income)
                : "--"}
          </div>

          <div className="metric-footnote positive">
            <ArrowUpRight size={15} />
            Total recorded income
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-label">Total expenses</div>

          <div className="metric-value">
            {summaryLoading
              ? "Loading..."
              : summary
                ? formatCurrency(summary.total_expenses)
                : "--"}
          </div>

          <div className="metric-footnote negative">
            <ArrowDownRight size={15} />
            Total recorded expenses
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-label">Savings rate</div>

          <div className="metric-value">
            {summaryLoading
              ? "Loading..."
              : summary
                ? `${savingsRate}%`
                : "--"}
          </div>

          <div className="metric-footnote">
            Based on lifetime income and expenses
          </div>
        </div>
      </section>

      {summaryError && (
        <p className="auth-error">{summaryError}</p>
      )}

      <section className="dashboard-grid">
        <div className="panel activity-panel">
          <div className="panel-header">
            <div>
              <h2>Recent transactions</h2>
              <p>Your latest financial activity</p>
            </div>

            <button
              className="text-button"
              onClick={() => navigate("/transactions")}
            >
              View all
            </button>
          </div>

          <div className="transaction-list">
            {transactionsLoading ? (
              <p className="page-description">
                Loading recent transactions...
              </p>
            ) : transactionsError ? (
              <p className="auth-error">{transactionsError}</p>
            ) : recentTransactions.length === 0 ? (
              <p className="page-description">
                No transactions yet. Add your first transaction to get started.
              </p>
            ) : (
              recentTransactions.map((transaction) => {
                const isIncome = transaction.transaction_type === "income";

                return (
                  <div className="recent-transaction" key={transaction.id}>
                    <div className="recent-transaction-info">
                      <div
                        className={`recent-transaction-icon ${isIncome ? "income" : "expense"
                          }`}
                      >
                        {isIncome ? (
                          <ArrowDownRight size={18} />
                        ) : (
                          <ArrowUpRight size={18} />
                        )}
                      </div>

                      <div className="recent-transaction-details">
                        <span className="recent-transaction-title">
                          {transaction.description ||
                            transaction.merchant ||
                            transaction.category}
                        </span>

                        <span className="recent-transaction-meta">
                          {transaction.category} · {formatDate(transaction.transaction_date)}
                        </span>
                      </div>
                    </div>

                    <span
                      className={`recent-transaction-amount ${isIncome ? "income" : "expense"
                        }`}
                    >
                      {isIncome ? "+" : "-"}
                      {formatCurrency(transaction.amount)}
                    </span>
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="panel summary-panel">
          <div className="panel-header">
            <div>
              <h2>Monthly income vs expenses</h2>
              <p>
                {monthlyData?.year ?? currentIstYear}
              </p>
            </div>
          </div>

          <div style={{ width: "100%", height: 280, marginTop: 20 }}>
            {monthlyLoading ? (
              <p>Loading monthly analytics...</p>
            ) : monthlyError ? (
              <p className="auth-error">{monthlyError}</p>
            ) : monthlyData && monthlyData.months.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={monthlyData.months.map((item) => ({
                    ...item,
                    monthName: monthNames[item.month - 1],
                    income: Number(item.income),
                    expenses: Number(item.expenses),
                  }))}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="#292d31"
                  />

                  <XAxis
                    dataKey="monthName"
                    stroke="#92999f"
                    tick={{ fontSize: 12 }}
                  />

                  <YAxis
                    stroke="#92999f"
                    tick={{ fontSize: 11 }}
                    tickFormatter={(value) => `₹${value}`}
                  />

                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#181b1e",
                      border: "1px solid #343a40",
                      borderRadius: 8,
                      color: "#e5e7eb",
                    }}
                    formatter={(value) => [
                      `₹${Number(value).toLocaleString("en-IN")}`,
                    ]}
                  />

                  <Legend />

                  <Bar
                    dataKey="income"
                    name="Income"
                    fill="#36b37e"
                    radius={[4, 4, 0, 0]}
                  />

                  <Bar
                    dataKey="expenses"
                    name="Expenses"
                    fill="#d97777"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <p>No monthly analytics available yet.</p>
            )}
          </div>
        </div>
      </section>
    </>
  );
}

export default Dashboard;
