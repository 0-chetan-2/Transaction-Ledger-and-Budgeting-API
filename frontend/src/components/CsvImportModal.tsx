
import { useRef, useState } from "react";
import { FileUp, UploadCloud, X, CheckCircle2, AlertCircle } from "lucide-react";
import { importTransactions } from "../api/transactions";
import type { TransactionImportResponse } from "../types/transaction";

interface CsvImportModalProps {
    onClose: () => void;
    onImported: () => void;
}

function CsvImportModal({ onClose, onImported }: CsvImportModalProps) {
    const fileInputRef = useRef<HTMLInputElement>(null);

    const [file, setFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [result, setResult] = useState<TransactionImportResponse | null>(null);

    const handleFileChange = (selectedFile?: File) => {
        setError("");
        setResult(null);

        if (!selectedFile) return;

        if (!selectedFile.name.toLowerCase().endsWith(".csv")) {
            setError("Please select a CSV file.");
            setFile(null);
            return;
        }

        if (selectedFile.size > 5 * 1024 * 1024) {
            setError("File size must not exceed 5 MB.");
            setFile(null);
            return;
        }

        if (selectedFile.size === 0) {
            setError("The selected file is empty.");
            setFile(null);
            return;
        }

        setFile(selectedFile);
    };

    const handleImport = async () => {
        if (!file) {
            setError("Please select a CSV file first.");
            return;
        }

        try {
            setLoading(true);
            setError("");

            const response = await importTransactions(file);

            setResult(response);
            onImported();
        } catch (err: any) {
            const detail = err.response?.data?.detail;
            setError(
                typeof detail === "string"
                    ? detail
                    : "Unable to import transactions. Please try again."
            );
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="transaction-modal-overlay">
            <div className="transaction-modal csv-import-modal">
                <div className="transaction-modal-header">
                    <div>
                        <h2>Import transactions</h2>
                        <p>Upload your Union Bank CSV statement.</p>
                    </div>

                    <button
                        type="button"
                        className="transaction-modal-close"
                        onClick={onClose}
                        disabled={loading}
                    >
                        <X size={20} />
                    </button>
                </div>

                {!result ? (
                    <>
                        <div
                            className="csv-upload-area"
                            role="button"
                            tabIndex={0}
                            onClick={() => fileInputRef.current?.click()}
                            onKeyDown={(event) => {
                                if (event.key === "Enter" || event.key === " ") {
                                    event.preventDefault();
                                    fileInputRef.current?.click();
                                }
                            }}
                        >
                            <UploadCloud size={32} />

                            <h3>Select your CSV file</h3>
                            <p>Click to browse your files</p>
                            <span>CSV format · Maximum 5 MB</span>

                            <input
                                ref={fileInputRef}
                                type="file"
                                accept=".csv,text/csv"
                                hidden
                                onChange={(event) =>
                                    handleFileChange(event.target.files?.[0])
                                }
                            />
                        </div>

                        {file && (
                            <div className="csv-selected-file">
                                <FileUp size={20} />

                                <div>
                                    <strong>{file.name}</strong>
                                    <span>{(file.size / 1024).toFixed(1)} KB</span>
                                </div>

                                <button
                                    type="button"
                                    onClick={() => {
                                        setFile(null);
                                        if (fileInputRef.current) {
                                            fileInputRef.current.value = "";
                                        }
                                    }}
                                    aria-label="Remove selected file"
                                >
                                    <X size={18} />
                                </button>
                            </div>
                        )}

                        <div className="csv-format-info">
                            <strong>Supported format</strong>
                            <p>
                                Your CSV must contain the Union Bank statement columns,
                                including Transaction Date, Description / Particulars,
                                Debit (Dr), and Credit (Cr).
                            </p>
                        </div>

                        {error && (
                            <div className="csv-import-error">
                                <AlertCircle size={17} />
                                {error}
                            </div>
                        )}

                        <div className="transaction-modal-actions">
                            <button
                                type="button"
                                className="transaction-cancel-button"
                                onClick={onClose}
                                disabled={loading}
                            >
                                Cancel
                            </button>

                            <button
                                type="button"
                                className="transaction-submit-button"
                                onClick={handleImport}
                                disabled={!file || loading}
                            >
                                {loading ? "Importing..." : "Import CSV"}
                            </button>
                        </div>
                    </>
                ) : (
                    <div className="csv-import-results">
                        <CheckCircle2 size={38} />

                        <h3>Import completed</h3>
                        <p className="csv-result-filename">{result.filename}</p>

                        <div className="csv-result-grid">
                            <div>
                                <strong>{result.total_rows}</strong>
                                <span>Total rows</span>
                            </div>

                            <div>
                                <strong>{result.inserted_count}</strong>
                                <span>Inserted</span>
                            </div>

                            <div>
                                <strong>{result.duplicate_count}</strong>
                                <span>Duplicates</span>
                            </div>

                            <div>
                                <strong>{result.rejected_count}</strong>
                                <span>Rejected</span>
                            </div>
                        </div>

                        {result.rejected_rows.length > 0 && (
                            <div className="csv-rejected-section">
                                <h4>Rejected rows</h4>

                                <div className="csv-rejected-list">
                                    {result.rejected_rows.map((row) => (
                                        <div key={row.row_number}>
                                            <strong>Row {row.row_number}</strong>
                                            <span>{row.reason}</span>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        )}

                        <div className="transaction-modal-actions">
                            <button
                                type="button"
                                className="transaction-submit-button"
                                onClick={onClose}
                            >
                                Done
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

export default CsvImportModal;
