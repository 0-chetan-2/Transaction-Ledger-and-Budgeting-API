
export type TransactionType = "income" | "expense";

export interface TransactionCreate {
  amount: string;
  transaction_type: TransactionType;
  category: string;
  description?: string | null;
  transaction_date: string;
  merchant?: string | null;
}

export interface TransactionUpdate {
  amount?: string;
  transaction_type?: TransactionType;
  category?: string;
  description?: string | null;
  transaction_date?: string;
  merchant?: string | null;
}

export interface TransactionResponse {
  id: string;
  user_id: string;
  amount: string;
  transaction_type: TransactionType;
  category: string;
  description: string | null;
  transaction_date: string;
  merchant: string | null;
  source: string;
  external_reference: string | null;
  created_at: string;
}

export interface TransactionListResponse {
  total: number;
  page: number;
  limit: number;
  total_pages: number;
  transactions: TransactionResponse[];
}

export interface TransactionFilters {
  page?: number;
  limit?: number;
  category?: string;
  transaction_type?: TransactionType;
  start_date?: string;
  end_date?: string;
  sort_by?: "transaction_date" | "created_at";
}

export interface RejectedTransactionRow {
  row_number: number;
  reason: string;
}

export interface TransactionImportResponse {
  filename: string;
  user_id: string;
  total_rows: number;
  successful_count: number;
  rejected_count: number;
  inserted_count: number;
  duplicate_count: number;
  rejected_rows: RejectedTransactionRow[];
}