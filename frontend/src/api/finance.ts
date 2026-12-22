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
  tags: string[];
}

export interface CategorySummaryItem {
  name: string;
  amount: number;
  pct: number;
  color: string;
}

export interface DailySpendPoint {
  date: string;
  day: number;
  daily_spent: number;
  cumulative_spent: number | null;
  tx_count: number;
  is_future: boolean;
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
  daily_series?: DailySpendPoint[];
}

export type TxType = "withdrawal" | "deposit" | "transfer";

export interface TransactionCreateRequest {
  title: string;
  amount: number;
  category?: string;
  tx_type?: TxType;
  currency?: string;
  date?: string;
  source_name?: string;
  destination_name?: string;
  tags?: string[];
  conversation_id?: number;
}

export interface TransactionUpdateRequest {
  title?: string;
  amount?: number;
  category?: string;
  tags?: string[];
  source_name?: string;
  destination_name?: string;
  tx_date?: string;
  notes?: string;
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
  tags?: string[];
}

export interface RecentTransactionItem {
  id: string;
  title: string;
  amount: number;
  currency: string;
  tx_type: string;
  category: string;
  source_name: string;
  destination_name: string;
  tags?: string[];
  date: string;
}

export interface TransactionDraftConfirmRequest {
  title?: string;
  amount?: number;
  currency?: string;
  tx_type?: TxType;
  source_name?: string;
  destination_name?: string;
  category?: string;
  tags?: string[];
  date?: string;
}

export interface TransactionDraftResponse {
  id: number;
  conversation_id?: number;
  title: string;
  amount: number;
  currency: string;
  tx_type: TxType;
  source_name: string;
  destination_name: string;
  category: string;
  tags?: string[];
  tx_date: string;
  status: "pending" | "confirmed" | "cancelled";
  firefly_tx_id?: string;
  is_valid: boolean;
  validation_warnings: string[];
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

  getRecentTransactions: (limit = 10) =>
    request<RecentTransactionItem[]>(`/api/v1/finance/transactions/recent?limit=${limit}`),

  createTransaction: (data: TransactionCreateRequest) =>
    request<TransactionResponse>("/api/v1/finance/transactions", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateTransaction: (txId: string, data: TransactionUpdateRequest) =>
    request<TransactionResponse>(`/api/v1/finance/transactions/${encodeURIComponent(txId)}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteTransaction: (txId: string) =>
    request<void>(`/api/v1/finance/transactions/${encodeURIComponent(txId)}`, {
      method: "DELETE",
    }),

  listDrafts: (status = "pending", conversationId?: number | null) => {
    const params = new URLSearchParams({ status });
    if (conversationId !== undefined && conversationId !== null) {
      params.append("conversation_id", String(conversationId));
    }
    return request<TransactionDraftResponse[]>(`/api/v1/finance/drafts?${params.toString()}`);
  },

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
