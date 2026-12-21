
import { useEffect, useState, type SubmitEvent as ReactSubmitEvent } from "react";

import axios from "axios";

import {
    RefreshCw,
    ChevronLeft,
    ChevronRight,
    Plus,
    X,
    Trash2,
    Pencil,
    Upload,
} from "lucide-react";

import {
    getTransactions,
    createTransaction,
    updateTransaction,
    deleteTransaction,
} from "../api/transactions";

import CsvImportModal from "../components/CsvImportModal";

import type {
    TransactionListResponse,
    TransactionType,
    TransactionResponse,
} from "../types/transaction";
import { getIstDayDateRange } from "../utils/istCalendar";

import "./Transactions.css";
import "../styles/Modal.css";

const formatCurrency = (amount: string) =>
    new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    }).format(Number(amount));

const formatDate = (date: string) =>
    new Date(date).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
    });

const getLocalDateTime = () => {
    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    return now.toISOString().slice(0, 16);
};

const initialForm = () => ({
    amount: "",
    transaction_type: "expense" as TransactionType,
    category: "",
    description: "",
    merchant: "",
    transaction_date: getLocalDateTime(),
});

function Transactions() {
    const [data, setData] = useState<TransactionListResponse | null>(null);

    const [page, setPage] = useState(1);
    const [type, setType] = useState<TransactionType | "all">("all");

    const [showForm, setShowForm] = useState(false);
    const [saving, setSaving] = useState(false);
    const [formError, setFormError] = useState("");

    const [editingId, setEditingId] = useState<string | null>(null);
    const [deletingId, setDeletingId] = useState<string | null>(null);

    const [form, setForm] = useState(initialForm);

    const [showImportModal, setShowImportModal] = useState(false);

    const [refreshKey, setRefreshKey] = useState(0);

    const [category, setCategory] = useState("");
    const [startDate, setStartDate] = useState("");
    const [endDate, setEndDate] = useState("");

    const [draftCategory, setDraftCategory] = useState("");
    const [draftStartDate, setDraftStartDate] = useState("");
    const [draftEndDate, setDraftEndDate] = useState("");

    const [loadedKey, setLoadedKey] = useState<string | null>(null);
    const [fetchError, setFetchError] = useState("");
    const [actionError, setActionError] = useState("");

    // Derive loading state from the currently requested data.
    const requestKey = JSON.stringify([
        page,
        type,
        category,
        startDate,
        endDate,
        refreshKey,
    ]);

    const loading = loadedKey !== requestKey;
    const error = actionError || fetchError;

    // Fetch transactions whenever pagination, filters or refresh changes.
    useEffect(() => {
        let cancelled = false;

        async function loadTransactions() {
            try {
                const response = await getTransactions({
                    page,
                    limit: 10,
                    ...(type !== "all" && {
                        transaction_type: type,
                    }),
                    ...(category.trim() && {
                        category: category.trim(),
                    }),
                    ...(startDate && {
                        start_date: getIstDayDateRange(startDate).startDate,
                    }),
                    ...(endDate && {
                        end_date: getIstDayDateRange(endDate).endDate,
                    }),
                });

                if (cancelled) return;

                setData(response);
                setFetchError("");
            } catch (err: unknown) {
                if (cancelled) return;

                if (axios.isAxiosError(err)) {
                    console.error("Transaction API error:", {
                        message: err.message,
                        status: err.response?.status,
                        response: err.response?.data,
                        url: err.config?.url,
                        params: err.config?.params,
                    });

                    const detail = err.response?.data?.detail;

                    setFetchError(
                        typeof detail === "string"
                            ? detail
                            : err.message || "Unable to load transactions."
                    );
                } else {
                    console.error("Unexpected transaction error:", err);

                    setFetchError("Unable to load transactions.");
                }
            } finally {
                if (!cancelled) {
                    setLoadedKey(requestKey);
                }
            }
        }

        loadTransactions();

        return () => {
            cancelled = true;
        };
    }, [requestKey, page, type, category, startDate, endDate]);

    // Handle applying filters.
    const handleApplyFilters = () => {
        if (
            draftStartDate &&
            draftEndDate &&
            draftStartDate > draftEndDate
        ) {
            setActionError("Start date cannot be later than end date.");
            return;
        }

        setActionError("");
        setPage(1);
        setCategory(draftCategory.trim());
        setStartDate(draftStartDate);
        setEndDate(draftEndDate);
    };

    // Clear all filters.
    const handleClearFilters = () => {
        setType("all");
        setDraftCategory("");
        setDraftStartDate("");
        setDraftEndDate("");

        setCategory("");
        setStartDate("");
        setEndDate("");

        setPage(1);
        setActionError("");
    };

    // Refresh the current transaction list.
    const handleRefresh = () => {
        setActionError("");
        setRefreshKey((current) => current + 1);
    };

    // Handle transaction type filtering.
    const handleTypeChange = (value: TransactionType | "all") => {
        setType(value);
        setPage(1);
    };

    // Open a fresh form for creating a transaction.
    const handleAddClick = () => {
        setEditingId(null);
        setForm(initialForm());
        setFormError("");
        setShowForm(true);
    };

    // Populate the form when editing a transaction.
    const handleEditClick = (transaction: TransactionResponse) => {
        const localDate = new Date(transaction.transaction_date);

        localDate.setMinutes(
            localDate.getMinutes() - localDate.getTimezoneOffset()
        );

        setForm({
            amount: transaction.amount,
            transaction_type: transaction.transaction_type,
            category: transaction.category,
            description: transaction.description || "",
            merchant: transaction.merchant || "",
            transaction_date: localDate.toISOString().slice(0, 16),
        });

        setEditingId(transaction.id);
        setFormError("");
        setShowForm(true);
    };

    // Close the modal and reset its state.
    const handleCloseForm = () => {
        if (saving) return;

        setShowForm(false);
        setEditingId(null);
        setForm(initialForm());
        setFormError("");
    };

    // Create or update a transaction.
    const handleSaveTransaction = async (
        event: ReactSubmitEvent<HTMLFormElement>
    ) => {
        event.preventDefault();

        try {
            setSaving(true);
            setFormError("");

            const payload = {
                amount: form.amount,
                transaction_type: form.transaction_type,
                category: form.category.trim(),
                description: form.description.trim() || null,
                merchant: form.merchant.trim() || null,
                transaction_date: new Date(
                    form.transaction_date
                ).toISOString(),
            };

            if (editingId) {
                await updateTransaction(editingId, payload);
            } else {
                await createTransaction(payload);
            }

            // Reset filters and reload the first page.
            setPage(1);
            setType("all");
            setRefreshKey((current) => current + 1);

            setForm(initialForm());
            setEditingId(null);
            setShowForm(false);
        } catch (err) {
            console.error("Failed to save transaction:", err);

            setFormError(
                editingId
                    ? "Unable to update transaction. Please try again."
                    : "Unable to create transaction. Please check your details."
            );
        } finally {
            setSaving(false);
        }
    };

    // Delete a transaction after confirmation.
    const handleDeleteTransaction = async (transactionId: string) => {
        const confirmed = window.confirm(
            "Are you sure you want to delete this transaction?"
        );

        if (!confirmed) return;

        try {
            setDeletingId(transactionId);
            setActionError("");

            await deleteTransaction(transactionId);

            setPage(1);
            setRefreshKey((current) => current + 1);
        } catch (err) {
            console.error("Failed to delete transaction:", err);

            setActionError(
                "Unable to delete transaction. Please try again."
            );
        } finally {
            setDeletingId(null);
        }
    };

    // Refresh the transaction list after a successful CSV import.
    const handleImportComplete = () => {
        setPage(1);
        setType("all");
        setRefreshKey((current) => current + 1);
    };

    return (
        <section className="transactions-page">

            {/* Page heading */}
            <div className="transactions-heading">
                <div>
                    <div className="eyebrow">FINANCIAL ACTIVITY</div>
                    <h1>Transactions</h1>
                    <p className="page-description">
                        Review and manage your financial activity.
                    </p>
                </div>

                <div className="transaction-heading-actions">
                    <button
                        type="button"
                        className="transaction-refresh"
                        onClick={() => setShowImportModal(true)}
                    >
                        <Upload size={16} />
                        Import CSV
                    </button>

                    <button
                        type="button"
                        className="transaction-add-button"
                        onClick={handleAddClick}
                    >
                        <Plus size={16} />
                        Add transaction
                    </button>

                    <button
                        type="button"
                        className="transaction-refresh"
                        onClick={handleRefresh}
                        disabled={loading}
                    >
                        <RefreshCw size={16} />
                        Refresh
                    </button>
                </div>
            </div>

            {/* Filters and count */}
            <div className="transaction-toolbar">
                <div className="transaction-filter-header">
                    <span className="transaction-count">
                        {data?.total ?? 0} transactions
                    </span>

                    <button
                        type="button"
                        className="transaction-clear-filters"
                        onClick={handleClearFilters}
                    >
                        Clear filters
                    </button>
                </div>

                <div className="transaction-filter-controls">
                    <select
                        value={type}
                        onChange={(event) =>
                            handleTypeChange(
                                event.target.value as TransactionType | "all"
                            )
                        }
                        aria-label="Filter transaction type"
                    >
                        <option value="all">All transactions</option>
                        <option value="income">Income</option>
                        <option value="expense">Expenses</option>
                    </select>

                    <input
                        type="text"
                        placeholder="Filter by category"
                        value={draftCategory}
                        onChange={(event) => setDraftCategory(event.target.value)}
                    />

                    <input
                        type="date"
                        aria-label="Start date"
                        value={draftStartDate}
                        max={draftEndDate || undefined}
                        onChange={(event) => setDraftStartDate(event.target.value)}
                    />

                    <input
                        type="date"
                        aria-label="End date"
                        value={draftEndDate}
                        min={draftStartDate || undefined}
                        onChange={(event) => setDraftEndDate(event.target.value)}
                    />

                    <button
                        type="button"
                        className="transaction-apply-filters"
                        onClick={handleApplyFilters}
                    >
                        Apply filters
                    </button>
                </div>
            </div>

            {/* Transaction table */}
            <div className="transaction-table-panel">
                {loading ? (
                    <div className="transaction-state">
                        Loading transactions...
                    </div>
                ) : error ? (
                    <div className="transaction-state transaction-error">
                        {error}
                        <button onClick={handleRefresh}>Try again</button>
                    </div>
                ) : !data || data.transactions.length === 0 ? (
                    <div className="transaction-state">
                        <h3>No transactions found</h3>
                        <p>
                            Your financial activity will appear here once recorded.
                        </p>
                    </div>
                ) : (
                    <>
                        <div className="transaction-table-scroll">
                            <table className="transaction-table">
                                <thead>
                                    <tr>
                                        <th>Transaction</th>
                                        <th>Category</th>
                                        <th>Date</th>
                                        <th>Type</th>
                                        <th className="amount-column">Amount</th>
                                        <th>Actions</th>
                                    </tr>
                                </thead>

                                <tbody>
                                    {data.transactions.map((transaction) => (
                                        <tr key={transaction.id}>
                                            <td>
                                                <div className="transaction-table-name">
                                                    <strong>
                                                        {transaction.merchant ||
                                                            transaction.description ||
                                                            transaction.category}
                                                    </strong>
                                                    <span>
                                                        {transaction.description || "—"}
                                                    </span>
                                                </div>
                                            </td>

                                            <td>{transaction.category}</td>

                                            <td>
                                                {formatDate(transaction.transaction_date)}
                                            </td>

                                            <td>
                                                <span
                                                    className={`transaction-type-badge ${transaction.transaction_type}`}
                                                >
                                                    {transaction.transaction_type}
                                                </span>
                                            </td>

                                            <td
                                                className={`amount-column transaction-table-amount ${transaction.transaction_type}`}
                                            >
                                                {transaction.transaction_type === "income"
                                                    ? "+"
                                                    : "−"}
                                                {formatCurrency(transaction.amount)}
                                            </td>

                                            <td>
                                                <div className="transaction-row-actions">
                                                    <button
                                                        className="transaction-edit-button"
                                                        onClick={() => handleEditClick(transaction)}
                                                        title="Edit transaction"
                                                        aria-label="Edit transaction"
                                                    >
                                                        <Pencil size={16} />
                                                    </button>

                                                    <button
                                                        className="transaction-delete-button"
                                                        onClick={() =>
                                                            handleDeleteTransaction(transaction.id)
                                                        }
                                                        disabled={deletingId === transaction.id}
                                                        title="Delete transaction"
                                                        aria-label="Delete transaction"
                                                    >
                                                        <Trash2 size={16} />
                                                    </button>
                                                </div>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>

                        {/* Pagination */}
                        <div className="transaction-pagination">
                            <span>
                                Page {data.page} of {data.total_pages}
                            </span>

                            <div>
                                <button
                                    onClick={() => setPage((current) => current - 1)}
                                    disabled={page <= 1 || loading}
                                    aria-label="Previous page"
                                >
                                    <ChevronLeft size={18} />
                                </button>

                                <button
                                    onClick={() => setPage((current) => current + 1)}
                                    disabled={page >= data.total_pages || loading}
                                    aria-label="Next page"
                                >
                                    <ChevronRight size={18} />
                                </button>
                            </div>
                        </div>
                    </>
                )}
            </div>

            {/* Create / Edit transaction modal */}
            {showForm && (
                <div className="transaction-modal-overlay">
                    <div className="transaction-modal">
                        <div className="transaction-modal-header">
                            <div>
                                <h2>
                                    {editingId ? "Edit transaction" : "Add transaction"}
                                </h2>

                                <p>
                                    {editingId
                                        ? "Update your transaction details."
                                        : "Record a new financial transaction."}
                                </p>
                            </div>

                            <button
                                type="button"
                                onClick={handleCloseForm}
                                aria-label="Close form"
                                disabled={saving}
                            >
                                <X size={20} />
                            </button>
                        </div>

                        <form onSubmit={handleSaveTransaction}>
                            <label>
                                Transaction type
                                <select
                                    value={form.transaction_type}
                                    onChange={(e) =>
                                        setForm({
                                            ...form,
                                            transaction_type: e.target.value as TransactionType,
                                        })
                                    }
                                >
                                    <option value="expense">Expense</option>
                                    <option value="income">Income</option>
                                </select>
                            </label>

                            <label>
                                Amount (₹)
                                <input
                                    type="number"
                                    min="0.01"
                                    step="0.01"
                                    required
                                    placeholder="e.g. 2500.00"
                                    value={form.amount}
                                    onChange={(e) =>
                                        setForm({ ...form, amount: e.target.value })
                                    }
                                />
                            </label>

                            <label>
                                Category
                                <input
                                    type="text"
                                    required
                                    maxLength={100}
                                    placeholder="e.g. Food, Salary, Shopping"
                                    value={form.category}
                                    onChange={(e) =>
                                        setForm({ ...form, category: e.target.value })
                                    }
                                />
                            </label>

                            <label>
                                Merchant
                                <input
                                    type="text"
                                    maxLength={255}
                                    placeholder="e.g. Amazon, Swiggy"
                                    value={form.merchant}
                                    onChange={(e) =>
                                        setForm({ ...form, merchant: e.target.value })
                                    }
                                />
                            </label>

                            <label>
                                Description
                                <textarea
                                    maxLength={1000}
                                    placeholder="Add some details (optional)"
                                    value={form.description}
                                    onChange={(e) =>
                                        setForm({ ...form, description: e.target.value })
                                    }
                                />
                            </label>

                            <label>
                                Transaction date
                                <input
                                    type="datetime-local"
                                    required
                                    value={form.transaction_date}
                                    onChange={(e) =>
                                        setForm({
                                            ...form,
                                            transaction_date: e.target.value,
                                        })
                                    }
                                />
                            </label>

                            {formError && (
                                <p className="transaction-error">{formError}</p>
                            )}

                            <div className="transaction-modal-actions">
                                <button
                                    type="button"
                                    onClick={handleCloseForm}
                                    disabled={saving}
                                >
                                    Cancel
                                </button>

                                <button type="submit" disabled={saving}>
                                    {saving
                                        ? "Saving..."
                                        : editingId
                                            ? "Update transaction"
                                            : "Save transaction"}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}

            {/* CSV Import modal */}
            {showImportModal && (
                <CsvImportModal
                    onClose={() => setShowImportModal(false)}
                    onImported={handleImportComplete}
                />
            )}
        </section>
    );
}

export default Transactions;
