import React from "react";
import type { ConnectionTestResponse } from "@/api/settings";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect } from "@/components/common/WarmSelect";
import { Flame, Globe, Save, RotateCw } from "lucide-react";

const TIMEZONES = [
  { value: "Asia/Taipei", label: "Asia/Taipei (UTC+8)" },
  { value: "Asia/Tokyo", label: "Asia/Tokyo (UTC+9)" },
  { value: "Europe/Dublin", label: "Europe/Dublin (UTC+0)" },
  { value: "Europe/London", label: "Europe/London (UTC+0)" },
  { value: "Europe/Berlin", label: "Europe/Berlin (UTC+1)" },
  { value: "America/New_York", label: "America/New_York (UTC-5)" },
  { value: "UTC", label: "UTC (UTC+0)" },
];

const CURRENCY_OPTIONS = [
  { value: "TWD", label: "TWD (新台幣)" },
  { value: "EUR", label: "EUR (歐元)" },
  { value: "USD", label: "USD (美元)" },
];

interface Props {
  userName: string;
  botName: string;
  timezone: string;
  currency: string;
  fireflyUrl: string;
  fireflyToken: string;
  fireflyTest: ConnectionTestResponse | null;
  testingFf: boolean;
  saving: boolean;
  onChangeUserName: (v: string) => void;
  onChangeBotName: (v: string) => void;
  onChangeTimezone: (v: string) => void;
  onChangeCurrency: (v: string) => void;
  onChangeFireflyUrl: (v: string) => void;
  onChangeFireflyToken: (v: string) => void;
  onTestFirefly: () => void;
  onSubmit: (e: React.FormEvent) => void;
}

export const GeneralFireflySettingsForm: React.FC<Props> = ({
  userName,
  botName,
  timezone,
  currency,
  fireflyUrl,
  fireflyToken,
  fireflyTest,
  testingFf,
  saving,
  onChangeUserName,
  onChangeBotName,
  onChangeTimezone,
  onChangeCurrency,
  onChangeFireflyUrl,
  onChangeFireflyToken,
  onTestFirefly,
  onSubmit,
}) => (
  <form onSubmit={onSubmit} className="space-y-5">
    <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
      <WarmInteractiveCard glowTone="sage" padding="md" contentClassName="space-y-3">
        <h2 className="text-sm font-bold flex items-center gap-2">
          <Globe className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" /> 個人稱呼與時區
        </h2>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">使用者稱呼</label>
            <input
              type="text"
              value={userName}
              onChange={(e) => onChangeUserName(e.target.value)}
              className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">助理稱呼</label>
            <input
              type="text"
              value={botName}
              onChange={(e) => onChangeBotName(e.target.value)}
              className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">時區 (IANA)</label>
            <WarmSelect
              size="sm"
              ariaLabel="時區"
              value={timezone}
              options={TIMEZONES}
              onChange={onChangeTimezone}
              className="font-mono"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">預設貨幣</label>
            <WarmSelect
              size="sm"
              ariaLabel="預設貨幣"
              value={currency}
              options={CURRENCY_OPTIONS}
              onChange={onChangeCurrency}
              className="font-mono"
            />
          </div>
        </div>
      </WarmInteractiveCard>

      <WarmInteractiveCard glowTone="terracotta" padding="md" contentClassName="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <Flame className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" /> Firefly III 服務設定
          </h2>
          <button
            type="button"
            onClick={onTestFirefly}
            disabled={testingFf}
            className="px-2.5 py-1 text-[11px] font-bold rounded-lg border border-slate-300 dark:border-slate-700 flex items-center gap-1"
          >
            <RotateCw className={`w-3 h-3 ${testingFf ? "animate-spin" : ""}`} /> 連線測試
          </button>
        </div>
        {fireflyTest && (
          <div
            className={`p-2 rounded-xl text-[11px] font-mono ${
              fireflyTest.ok ? "bg-emerald-50 text-emerald-600" : "bg-rose-50 text-rose-600"
            }`}
          >
            {fireflyTest.message}
          </div>
        )}
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Base URL</label>
          <input
            type="text"
            value={fireflyUrl}
            onChange={(e) => onChangeFireflyUrl(e.target.value)}
            className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">PAT 金鑰</label>
          <input
            type="text"
            value={fireflyToken}
            onChange={(e) => onChangeFireflyToken(e.target.value)}
            className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </div>
      </WarmInteractiveCard>
    </div>

    <button
      type="submit"
      disabled={saving}
      className="w-full py-2.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md disabled:opacity-50 transition-colors"
    >
      <Save className="w-4 h-4" />
      <span>{saving ? "儲存中..." : "儲存個人與 Firefly 設定"}</span>
    </button>
  </form>
);
