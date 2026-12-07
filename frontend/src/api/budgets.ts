
import api from "./axios";

import type {
  BudgetCreate,
  BudgetUpdate,
  BudgetResponse,
} from "../types/budget";

// Fetch budgets, optionally filtered by month and year.
export const getBudgets = async (
  month?: number,
  year?: number
): Promise<BudgetResponse[]> => {
  const response = await api.get<BudgetResponse[]>("/budgets/", {
    params: {
      ...(month !== undefined && { month }),
      ...(year !== undefined && { year }),
    },
  });

  return response.data;
};

// Fetch one budget by ID.
export const getBudget = async (
  budgetId: string
): Promise<BudgetResponse> => {
  const response = await api.get<BudgetResponse>(
    `/budgets/${budgetId}`
  );

  return response.data;
};

// Create a budget.
export const createBudget = async (
  data: BudgetCreate
): Promise<BudgetResponse> => {
  const response = await api.post<BudgetResponse>("/budgets/", data);

  return response.data;
};

// Update an existing budget.
export const updateBudget = async (
  budgetId: string,
  data: BudgetUpdate
): Promise<BudgetResponse> => {
  const response = await api.put<BudgetResponse>(
    `/budgets/${budgetId}`,
    data
  );

  return response.data;
};

// Delete a budget.
export const deleteBudget = async (
  budgetId: string
): Promise<void> => {
  await api.delete(`/budgets/${budgetId}`);
};
