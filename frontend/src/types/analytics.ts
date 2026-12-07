export interface FinancialSummary {
  total_income: string;
  total_expenses: string;
  net_balance: string;
}

export interface MonthlyAnalyticsItem {
  month: number;
  income: string;
  expenses: string;
  balance: string;
}

export interface MonthlyAnalyticsResponse {
  year: number;
  months: MonthlyAnalyticsItem[];
}

export interface CategoryAnalyticsItem {
  category: string;
  total: string;
}

export interface CategoryAnalyticsResponse {
  month: number;
  year: number;
  categories: CategoryAnalyticsItem[];
}