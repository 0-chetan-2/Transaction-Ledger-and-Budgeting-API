import api from "./axios";

import type {
  FinancialSummary,
  MonthlyAnalyticsResponse,
  CategoryAnalyticsResponse,
} from "../types/analytics";

export const getFinancialSummary = async (): Promise<FinancialSummary> => {
  const response = await api.get<FinancialSummary>("/analytics/summary");
  return response.data;
};

export const getMonthlyAnalytics = async (
  year: number
): Promise<MonthlyAnalyticsResponse> => {
  const response = await api.get<MonthlyAnalyticsResponse>(
    "/analytics/monthly",
    {
      params: { year },
    }
  );

  return response.data;
};

export const getCategoryAnalytics = async (
  month: number,
  year: number
): Promise<CategoryAnalyticsResponse> => {
  const response = await api.get<CategoryAnalyticsResponse>(
    "/analytics/categories",
    {
      params: { month, year },
    }
  );

  return response.data;
};