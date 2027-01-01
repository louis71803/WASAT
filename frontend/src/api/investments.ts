import { request } from "./client";

export interface FxRatesResponse {
  base_currency: string;
  rates_to_base: Record<string, string>;
  manual_overrides: Record<string, string>;
  fetched_at: string | null;
  source: string;
  is_stale: boolean;
  fx_basis: "spot_latest";
}

export interface FireflyAccountPreview {
  id: string;
  name: string;
  currency_code: string;
  account_type: "asset" | "expense";
  current_balance: number;
  include_net_worth: boolean;
  as_of_date: string;
}

export type FireflyAccountLinkType = "asset" | "expense" | "none";

export interface InvestmentAccountCreate {
  name: string;
  currency: string;
  firefly_account_id?: string | null;
  firefly_account_name?: string | null;
  firefly_account_type: FireflyAccountLinkType;
  included_in_firefly_net_worth?: boolean;
}

export interface InvestmentAccountUpdate {
  name?: string;
  currency?: string;
  firefly_account_id?: string | null;
  firefly_account_name?: string | null;
  firefly_account_type?: FireflyAccountLinkType;
  included_in_firefly_net_worth?: boolean;
  is_active?: boolean;
}

export interface InvestmentAccountResponse {
  id: number;
  name: string;
  currency: string;
  firefly_account_id: string | null;
  firefly_account_name: string | null;
  firefly_account_type: FireflyAccountLinkType;
  included_in_firefly_net_worth: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AssetSnapshotUpsert {
  account_id: number;
  snapshot_month: string;
  market_value: string | number;
  cost_basis_override?: string | number | null;
  note?: string;
}

export interface AssetSnapshotResponse {
  id: number;
  account_id: number;
  snapshot_month: string;
  market_value: string;
  cost_basis_override: string | null;
  note: string;
  updated_at: string;
}

export interface InvestmentAccountValuation {
  account_id: number;
  name: string;
  currency: string;
  firefly_account_type: string;
  included_in_firefly_net_worth: boolean;
  snapshot_status: "exact" | "carried_forward" | "missing";
  snapshot_month_used: string | null;
  market_value: number | null;
  cost_basis_firefly: number | null;
  cost_basis_effective: number | null;
  unrealized_pnl: number | null;
  roi_pct: number | null;
  net_worth_delta_native: number;
  net_worth_delta_base: number | null;
  market_value_base: number | null;
}

export interface MonthlyTrendPoint {
  month: string;
  income_base: number;
  spent_base: number;
  net_savings_base: number;
  savings_rate_pct: number | null;
  firefly_net_worth_base: number;
  total_net_worth_base: number;
  investment_delta_base: number;
  by_currency: Record<string, Record<string, number>>;
  unconverted_currencies: string[];
}

export interface ConsolidatedFinanceOverview {
  base_currency: string;
  total_spent_base: number;
  total_income_base: number;
  net_savings_base: number;
  savings_rate_pct: number | null;
  firefly_net_worth_base: number;
  total_net_worth_base: number;
  investment_delta_base: number;
  fx_reference_rates: Record<string, number>;
  fx_fetched_at: string | null;
  fx_is_stale: boolean;
  fx_basis: string;
  unconverted_currencies: string[];
  top_categories_base?: Array<{ name: string; amount: number; pct: number }>;
  trend_series?: MonthlyTrendPoint[];
  investments?: InvestmentAccountValuation[];
}

export const investmentsApi = {
  listAccounts: (includeInactive = false) =>
    request<InvestmentAccountResponse[]>(
      `/api/v1/finance/investments/accounts?include_inactive=${includeInactive ? "true" : "false"}`
    ),

  createAccount: (payload: InvestmentAccountCreate) =>
    request<InvestmentAccountResponse>("/api/v1/finance/investments/accounts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAccount: (accountId: number, payload: InvestmentAccountUpdate) =>
    request<InvestmentAccountResponse>(`/api/v1/finance/investments/accounts/${accountId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteAccount: (accountId: number) =>
    request<void>(`/api/v1/finance/investments/accounts/${accountId}`, {
      method: "DELETE",
    }),

  listFireflyAccounts: (month?: string, accountType: "asset" | "expense" = "asset") => {
    const params = new URLSearchParams({ account_type: accountType });
    if (month) params.set("month", month);
    return request<FireflyAccountPreview[]>(
      `/api/v1/finance/investments/firefly-accounts?${params.toString()}`
    );
  },

  listSnapshots: (month?: string, accountId?: number) => {
    const params = new URLSearchParams();
    if (month) params.set("month", month);
    if (accountId !== undefined) params.set("account_id", String(accountId));
    const q = params.toString();
    return request<AssetSnapshotResponse[]>(`/api/v1/finance/investments/snapshots${q ? `?${q}` : ""}`);
  },

  upsertSnapshot: (payload: AssetSnapshotUpsert) =>
    request<AssetSnapshotResponse>("/api/v1/finance/investments/snapshots", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteSnapshot: (snapshotId: number) =>
    request<void>(`/api/v1/finance/investments/snapshots/${snapshotId}`, {
      method: "DELETE",
    }),

  getFxRates: (refresh = false) =>
    request<FxRatesResponse>(`/api/v1/finance/fx-rates?refresh=${refresh ? "true" : "false"}`),

  updateFxRatesOverride: (manualOverrides: Record<string, string | null>) =>
    request<FxRatesResponse>("/api/v1/finance/fx-rates", {
      method: "PUT",
      body: JSON.stringify({ manual_overrides: manualOverrides }),
    }),
};
