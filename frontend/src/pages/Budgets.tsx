
import { useCallback, useEffect, useState, type FormEvent } from "react";
import axios from "axios";

import {
    CalendarDays,
    RefreshCw,
    Wallet,
    AlertCircle,
    Plus,
    X,
    Pencil,
    Trash2,
} from "lucide-react";

import {
    getBudgets,
    createBudget,
    updateBudget,
    deleteBudget,
} from "../api/budgets";

import { getAllTransactions } from "../api/transactions";
import {
    getCurrentIstCalendarMonth,
    getIstMonthDateRange,
} from "../utils/istCalendar";
import { normalizeApiErrorDetail } from "../utils/apiError";

import type { BudgetResponse } from "../types/budget";
import type { TransactionResponse } from "../types/transaction";

import "./Budgets.css";

const MONTHS = [
    "January", "February", "March", "April",
    "May", "June", "July", "August",
    "September", "October", "November", "December",
];

const formatCurrency = (amount: number | string) =>
    new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    }).format(Number(amount));

const formatPercentage = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
});

function Budgets() {
    const currentPeriod = getCurrentIstCalendarMonth();

    const [month, setMonth] = useState(currentPeriod.month);
    const [year, setYear] = useState(currentPeriod.year);

    const [budgets, setBudgets] = useState<BudgetResponse[]>([]);
    const [monthlyTransactions, setMonthlyTransactions] = useState<
        TransactionResponse[]
    >([]);

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const [showForm, setShowForm] = useState(false);
    const [saving, setSaving] = useState(false);
    const [formError, setFormError] = useState("");

    const [editingId, setEditingId] = useState<string | null>(null);
    const [deletingId, setDeletingId] = useState<string | null>(null);

    const [refreshKey, setRefreshKey] = useState(0);

    const [form, setForm] = useState({
        category: "",
        amount: "",
        month: currentPeriod.month,
        year: currentPeriod.year,
    });

    // Fetch budgets and expenses for the selected month.
    const fetchBudgets = useCallback(async () => {
        try {
            setLoading(true);
            setError("");

            const { startDate, endDate } = getIstMonthDateRange(year, month);

            // Fetch both resources concurrently.
            const [budgetResponse, transactionResponse] = await Promise.all([
                getBudgets(month, year),
                getAllTransactions({
                    transaction_type: "expense",
                    start_date: startDate,
                    end_date: endDate,
                }),
            ]);

            setBudgets(budgetResponse);
            setMonthlyTransactions(transactionResponse);

        } catch (err) {
            console.error("Failed to fetch budget data:", err);
            setError("Unable to load budget data. Please try again.");
        } finally {
            setLoading(false);
        }
    }, [month, year]);

    // Run whenever the selected period or refresh key changes.
    useEffect(() => {
        fetchBudgets();
    }, [fetchBudgets, refreshKey]);

    // Reset form.
    const resetForm = () => {
        setForm({
            category: "",
            amount: "",
            month,
            year,
        });

        setEditingId(null);
        setFormError("");
    };

    // Open create form.
    const handleOpenCreate = () => {
        resetForm();
        setShowForm(true);
    };

    // Open edit form.
    const handleEditClick = (budget: BudgetResponse) => {
        setEditingId(budget.id);

        setForm({
            category: budget.category,
            amount: budget.amount,
            month: budget.month,
            year: budget.year,
        });

        setFormError("");
        setShowForm(true);
    };

    // Create or update budget.
    const handleSaveBudget = async (
        event: FormEvent<HTMLFormElement>
    ) => {
        event.preventDefault();

        try {
            setSaving(true);
            setFormError("");

            const payload = {
                category: form.category.trim(),
                amount: form.amount,
                month: form.month,
                year: form.year,
            };

            if (editingId) {
                await updateBudget(editingId, payload);
            } else {
                await createBudget(payload);
            }

            // Display the saved budget's period.
            setMonth(form.month);
            setYear(form.year);

            setShowForm(false);
            setEditingId(null);

            setForm({
                category: "",
                amount: "",
                month: form.month,
                year: form.year,
            });

            // Trigger data refresh.
            setRefreshKey((previous) => previous + 1);

        } catch (err: unknown) {
            const fallback = editingId
                ? "Unable to update budget."
                : "Unable to create budget.";
            setFormError(
                axios.isAxiosError(err)
                    ? normalizeApiErrorDetail(err.response?.data?.detail, fallback)
                    : fallback
            );
        } finally {
            setSaving(false);
        }
    };

    // Delete budget.
    const handleDeleteBudget = async (budgetId: string) => {
        const confirmed = window.confirm(
            "Are you sure you want to delete this budget?"
        );

        if (!confirmed) return;

        try {
            setDeletingId(budgetId);
            setError("");

            await deleteBudget(budgetId);

            setRefreshKey((previous) => previous + 1);

        } catch (err: unknown) {
            console.error("Failed to delete budget:", err);

            setError(
                axios.isAxiosError(err)
                    ? normalizeApiErrorDetail(
                          err.response?.data?.detail,
                          "Unable to delete budget. Please try again."
                      )
                    : "Unable to delete budget. Please try again."
            );
        } finally {
            setDeletingId(null);
        }
    };

    // Calculate total allocated budget.
    const totalAllocated = budgets.reduce(
        (total, budget) => total + Number(budget.amount),
        0
    );

    // Calculate total expenses for each budget category.
    const getCategorySpent = (category: string) => {
        const normalizedCategory = category.trim().toLowerCase();

        // Sum in paise to reduce floating-point rounding errors.
        const totalPaise = monthlyTransactions.reduce((total, transaction) => {
            if (
                transaction.category.trim().toLowerCase() === normalizedCategory
            ) {
                return total + Math.round(Number(transaction.amount) * 100);
            }

            return total;
        }, 0);

        return totalPaise / 100;
    };

    return (
        <section className="budgets-page">

            {/* Page heading */}
            <div className="budgets-heading">
                <div>
                    <div className="eyebrow">FINANCIAL PLANNING</div>
                    <h1>Budgets</h1>
                    <p className="page-description">
                        Plan your spending and manage monthly category limits.
                    </p>
                </div>

                <div className="budget-heading-actions">
                    <button
                        type="button"
                        className="budget-refresh-button"
                        onClick={() =>
                            setRefreshKey((previous) => previous + 1)
                        }
                        disabled={loading}
                    >
                        <RefreshCw size={16} />
                        Refresh
                    </button>

                    <button
                        type="button"
                        className="budget-create-button"
                        onClick={handleOpenCreate}
                    >
                        <Plus size={17} />
                        Create budget
                    </button>
                </div>
            </div>

            {/* Period selector */}
            <div className="budget-period-toolbar">
                <div className="budget-period-label">
                    <CalendarDays size={18} />
                    <span>Budget period</span>
                </div>

                <div className="budget-period-controls">
                    <select
                        value={month}
                        onChange={(event) =>
                            setMonth(Number(event.target.value))
                        }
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
                        onChange={(event) =>
                            setYear(Number(event.target.value))
                        }
                        aria-label="Select year"
                    >
                        {Array.from(
                            { length: 6 },
                            (_, index) => currentPeriod.year - 2 + index
                        ).map((value) => (
                            <option key={value} value={value}>
                                {value}
                            </option>
                        ))}
                    </select>
                </div>
            </div>

            {/* Summary */}
            <div className="budget-summary-card">
                <div className="budget-summary-icon">
                    <Wallet size={22} />
                </div>

                <div>
                    <span>Total allocated budget</span>
                    <h2>{formatCurrency(totalAllocated)}</h2>
                    <p>
                        {budgets.length} budget
                        {budgets.length === 1 ? "" : "s"} for{" "}
                        {MONTHS[month - 1]} {year}
                    </p>
                </div>
            </div>

            {/* Budget section */}
            <div className="budgets-section-heading">
                <div>
                    <h2>Category budgets</h2>
                    <p>Allocated limits and actual spending by category.</p>
                </div>
            </div>

            {/* Loading, error and empty states */}
            {loading ? (
                <div className="budget-state">
                    Loading budgets...
                </div>
            ) : error ? (
                <div className="budget-state budget-error">
                    <AlertCircle size={20} />
                    <span>{error}</span>
                    <button
                        type="button"
                        onClick={() =>
                            setRefreshKey((previous) => previous + 1)
                        }
                    >
                        Try again
                    </button>
                </div>
            ) : budgets.length === 0 ? (
                <div className="budget-state budget-empty">
                    <Wallet size={32} />
                    <h3>No budgets for this period</h3>
                    <p>
                        Create category budgets to start planning your
                        monthly spending.
                    </p>
                </div>
            ) : (
                <div className="budget-grid">
                    {budgets.map((budget) => {
                        const allocated = Number(budget.amount);
                        const spent = getCategorySpent(budget.category);
                        const remaining = allocated - spent;

                        const percentage =
                            allocated > 0
                                ? (spent / allocated) * 100
                                : 0;

                        const progressWidth = Math.min(
                            Math.max(percentage, 0),
                            100
                        );

                        return (
                            <article
                                className="budget-card"
                                key={budget.id}
                            >
                                <div className="budget-card-top">
                                    <div className="budget-category-icon">
                                        <Wallet size={19} />
                                    </div>

                                    <span className="budget-category-name">
                                        {budget.category}
                                    </span>
                                </div>

                                <div className="budget-card-amount">
                                    <span>Allocated amount</span>
                                    <h3>{formatCurrency(allocated)}</h3>
                                </div>

                                {/* Spending information */}
                                <div className="budget-utilization">
                                    <div className="budget-utilization-row">
                                        <span>Spent</span>
                                        <strong>{formatCurrency(spent)}</strong>
                                    </div>

                                    <div className="budget-progress-track">
                                        <div
                                            className={`budget-progress-fill ${
                                                percentage > 100
                                                    ? "over-budget"
                                                    : ""
                                            }`}
                                            style={{
                                                width: `${progressWidth}%`,
                                            }}
                                        />
                                    </div>

                                    <div className="budget-utilization-row">
                                        <span>
                                            {formatPercentage.format(percentage)}% used
                                        </span>

                                        <strong
                                            className={
                                                remaining < 0
                                                    ? "budget-over-spent"
                                                    : "budget-remaining"
                                            }
                                        >
                                            {remaining < 0
                                                ? `${formatCurrency(Math.abs(remaining))} over budget`
                                                : `${formatCurrency(remaining)} remaining`}
                                        </strong>
                                    </div>
                                </div>

                                <div className="budget-card-period">
                                    {MONTHS[budget.month - 1]} {budget.year}
                                </div>

                                {/* Actions */}
                                <div className="budget-card-actions">
                                    <button
                                        type="button"
                                        onClick={() =>
                                            handleEditClick(budget)
                                        }
                                        disabled={
                                            deletingId === budget.id
                                        }
                                    >
                                        <Pencil size={15} />
                                        Edit
                                    </button>

                                    <button
                                        type="button"
                                        className="budget-delete-button"
                                        onClick={() =>
                                            handleDeleteBudget(budget.id)
                                        }
                                        disabled={
                                            deletingId === budget.id
                                        }
                                    >
                                        <Trash2 size={15} />
                                        {deletingId === budget.id
                                            ? "Deleting..."
                                            : "Delete"}
                                    </button>
                                </div>
                            </article>
                        );
                    })}
                </div>
            )}

            {/* Create / Edit modal */}
            {showForm && (
                <div className="transaction-modal-overlay">
                    <div className="transaction-modal">

                        <div className="transaction-modal-header">
                            <div>
                                <h2>
                                    {editingId
                                        ? "Edit budget"
                                        : "Create budget"}
                                </h2>

                                <p>
                                    {editingId
                                        ? "Update your category spending limit."
                                        : "Set a spending limit for a category."}
                                </p>
                            </div>

                            <button
                                type="button"
                                onClick={() => {
                                    setShowForm(false);
                                    resetForm();
                                }}
                                disabled={saving}
                                aria-label="Close budget form"
                            >
                                <X size={20} />
                            </button>
                        </div>

                        <form onSubmit={handleSaveBudget}>
                            <label>
                                Category
                                <input
                                    type="text"
                                    required
                                    minLength={1}
                                    maxLength={100}
                                    placeholder="e.g. Food, Shopping, Travel"
                                    value={form.category}
                                    onChange={(event) =>
                                        setForm({
                                            ...form,
                                            category: event.target.value,
                                        })
                                    }
                                />
                            </label>

                            <label>
                                Budget amount (₹)
                                <input
                                    type="number"
                                    required
                                    min="0.01"
                                    step="0.01"
                                    placeholder="e.g. 5000.00"
                                    value={form.amount}
                                    onChange={(event) =>
                                        setForm({
                                            ...form,
                                            amount: event.target.value,
                                        })
                                    }
                                />
                            </label>

                            <label>
                                Month
                                <select
                                    value={form.month}
                                    onChange={(event) =>
                                        setForm({
                                            ...form,
                                            month: Number(event.target.value),
                                        })
                                    }
                                >
                                    {MONTHS.map((name, index) => (
                                        <option
                                            key={name}
                                            value={index + 1}
                                        >
                                            {name}
                                        </option>
                                    ))}
                                </select>
                            </label>

                            <label>
                                Year
                                <input
                                    type="number"
                                    min="2000"
                                    max="2100"
                                    required
                                    value={form.year}
                                    onChange={(event) =>
                                        setForm({
                                            ...form,
                                            year: Number(event.target.value),
                                        })
                                    }
                                />
                            </label>

                            {formError && (
                                <p className="transaction-error">
                                    {formError}
                                </p>
                            )}

                            <div className="transaction-modal-actions">
                                <button
                                    type="button"
                                    onClick={() => {
                                        setShowForm(false);
                                        resetForm();
                                    }}
                                    disabled={saving}
                                >
                                    Cancel
                                </button>

                                <button
                                    type="submit"
                                    disabled={saving}
                                >
                                    {saving
                                        ? "Saving..."
                                        : editingId
                                            ? "Update budget"
                                            : "Create budget"}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}

        </section>
    );
}

export default Budgets;
