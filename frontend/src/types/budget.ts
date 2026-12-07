
export interface BudgetCreate {
  category: string;
  amount: string;
  month: number;
  year: number;
}

export interface BudgetUpdate {
  category?: string;
  amount?: string;
  month?: number;
  year?: number;
}

export interface BudgetResponse {
  id: string;
  user_id: string;
  category: string;
  amount: string;
  month: number;
  year: number;
  created_at: string;
}
