
import api from "./axios";

import type {
  TransactionCreate,
  TransactionUpdate,
  TransactionResponse,
  TransactionListResponse,
  TransactionFilters,
  TransactionImportResponse,
} from "../types/transaction";

export const getTransactions = async (
  filters: TransactionFilters = {}
): Promise<TransactionListResponse> => {
  const response = await api.get<TransactionListResponse>(
    "/transactions/",
    { params: filters }
  );

  return response.data;
};

export const getTransaction = async (
  transactionId: string
): Promise<TransactionResponse> => {
  const response = await api.get<TransactionResponse>(
    `/transactions/${transactionId}`
  );

  return response.data;
};

export const createTransaction = async (
  data: TransactionCreate
): Promise<TransactionResponse> => {
  const response = await api.post<TransactionResponse>(
    "/transactions/",
    data
  );

  return response.data;
};

export const updateTransaction = async (
  transactionId: string,
  data: TransactionUpdate
): Promise<TransactionResponse> => {
  const response = await api.put<TransactionResponse>(
    `/transactions/${transactionId}`,
    data
  );

  return response.data;
};

export const deleteTransaction = async (
  transactionId: string
): Promise<void> => {
  await api.delete(`/transactions/${transactionId}`);
};

export const importTransactions = async (
  file: File
): Promise<TransactionImportResponse> => {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post<TransactionImportResponse>(
    "/transactions/import",
    formData,
    {
      headers: {
        "Content-Type": "multipart/form-data",
      },
    }
  );

  return response.data;
};



export const getAllTransactions = async (
  filters: Omit<TransactionFilters, "page" | "limit"> = {}
): Promise<TransactionResponse[]> => {
  const firstPage = await getTransactions({
    ...filters,
    page: 1,
    limit: 100,
  });

  const transactions = [...firstPage.transactions];

  for (let page = 2; page <= firstPage.total_pages; page++) {
    const response = await getTransactions({
      ...filters,
      page,
      limit: 100,
    });

    transactions.push(...response.transactions);
  }

  return transactions;
};
