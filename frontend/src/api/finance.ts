import { request } from "./client";

export interface AssetAccountOption {
  id: string;
  name: string;
  currency_code: string;
  currency_symbol: string;
  current_balance: number;
}

export interface CurrencyOption {
  code: string;
  name: string;
  symbol: string;
}

export interface FinanceOptionsResponse {
  default_currency: string;
  accounts: AssetAccountOption[];
  currencies: CurrencyOption[];
  categories: string[];
}

export interface CategorySummaryItem {
  name: string;
  amount: number;
  pct: number;
  color: string;
}

export interface FinanceSummaryResponse {
  range_type: "today" | "month";
  currency: string;
  available_currencies: string[];
  today_spent: number;
  month_spent: number;
  month_budget: number;
  month_remaining: number;
  top_categories: CategorySummaryItem[];
}

export interface TransactionCreateRequest {
  title: string;
  amount: number;
  category?: string;
  tx_type?: "withdrawal" | "deposit";
  currency?: string;
  date?: string;
  source_name?: string;
  destination_name?: string;
  conversation_id?: number;
}

export interface TransactionResponse {
  id: string;
  title: string;
  amount: number;
  category: string;
  tx_type: string;
  currency: string;
  date: string;
  source_name: string;
  destination_name: string;
}

export interface TransactionDraftConfirmRequest {
  title?: string;
  amount?: number;
  currency?: string;
  tx_type?: "withdrawal" | "deposit";
  source_name?: string;
  destination_name?: string;
  category?: string;
  date?: string;
}

export interface TransactionDraftResponse {
  id: number;
  conversation_id?: number;
  title: string;
  amount: number;
  currency: string;
  tx_type: "withdrawal" | "deposit";
  source_name: string;
  destination_name: string;
  category: string;
  tx_date: string;
  status: "pending" | "confirmed" | "cancelled";
  firefly_tx_id?: string;
  created_at: string;
  updated_at: string;
}

export const financeApi = {
  getOptions: () =>
    request<FinanceOptionsResponse>("/api/v1/finance/options"),

  getSummary: (range: "today" | "month" = "month", currency?: string) => {
    const params = new URLSearchParams({ range });
    if (currency) params.append("currency", currency);
    return request<FinanceSummaryResponse>(`/api/v1/finance/summary?${params.toString()}`);
  },

  createTransaction: (data: TransactionCreateRequest) =>
    request<TransactionResponse>("/api/v1/finance/transactions", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listDrafts: (status = "pending") =>
    request<TransactionDraftResponse[]>(`/api/v1/finance/drafts?status=${status}`),

  createDraft: (data: TransactionCreateRequest) =>
    request<TransactionDraftResponse>("/api/v1/finance/drafts", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  confirmDraft: (id: number, overrides?: TransactionDraftConfirmRequest) =>
    request<TransactionDraftResponse>(`/api/v1/finance/drafts/${id}/confirm`, {
      method: "POST",
      body: overrides ? JSON.stringify(overrides) : undefined,
    }),

  cancelDraft: (id: number) =>
    request<TransactionDraftResponse>(`/api/v1/finance/drafts/${id}/cancel`, {
      method: "POST",
    }),
};
