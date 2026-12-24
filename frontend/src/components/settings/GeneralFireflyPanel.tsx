import React, { useState } from "react";
import {
  settingsApi,
  type AppSettingsResponse,
  type ConnectionTestResponse,
} from "@/api/settings";
import { WarmSelect } from "@/components/common/WarmSelect";
import { CheckCircle, Flame, Globe, RotateCw, Save, XCircle } from "lucide-react";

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
  initial: AppSettingsResponse;
  onUpdated: (updated: AppSettingsResponse) => void;
  onProbeResult?: (res: ConnectionTestResponse) => void;
}

export const GeneralFireflyPanel: React.FC<Props> = ({
  initial,
  onUpdated,
  onProbeResult,
}) => {
  const [userName, setUserName] = useState(initial.user_name);
  const [botName, setBotName] = useState(initial.bot_name);
  const [timezone, setTimezone] = useState(initial.timezone);
  const [currency, setCurrency] = useState(initial.currency);
  const [fireflyUrl, setFireflyUrl] = useState(initial.firefly_base_url);
  const [fireflyToken, setFireflyToken] = useState(initial.firefly_api_token);
  const [saving, setSaving] = useState(false);
  const [testingFf, setTestingFf] = useState(false);
  const [fireflyTest, setFireflyTest] = useState<ConnectionTestResponse | null>(null);
  const [saveMsg, setSaveMsg] = useState<{ text: string; isErr: boolean } | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    try {
      const res = await settingsApi.updateSettings({
        user_name: userName,
        bot_name: botName,
        timezone,
        currency,
        firefly_base_url: fireflyUrl,
        firefly_api_token: fireflyToken,
      });
      setFireflyToken(res.firefly_api_token);
      onUpdated(res);
      setSaveMsg({ text: "一般設定與 Firefly III 連線設定已成功儲存！", isErr: false });
    } catch (err) {
      setSaveMsg({
        text: `儲存失敗: ${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTestFirefly = async () => {
    setTestingFf(true);
    const res = await settingsApi
      .testFirefly()
      .catch((e) => ({ ok: false, provider: "firefly", message: String(e) }));
    setFireflyTest(res);
    onProbeResult?.(res);
    setTestingFf(false);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {saveMsg && (
        <div
          className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 ${
            saveMsg.isErr
              ? "bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
              : "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
          }`}
        >
          {saveMsg.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle className="w-4 h-4 shrink-0" />}
          <span>{saveMsg.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="p-3.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] space-y-3">
          <h3 className="text-xs font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
            <Globe className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" /> 個人稱呼與時區
          </h3>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">使用者稱呼</label>
              <input
                type="text"
                value={userName}
                onChange={(e) => setUserName(e.target.value)}
                className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">夥伴稱呼</label>
              <input
                type="text"
                value={botName}
                onChange={(e) => setBotName(e.target.value)}
                className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">所在時區</label>
              <WarmSelect size="sm" ariaLabel="所在時區" value={timezone} options={TIMEZONES} onChange={setTimezone} className="font-mono" />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">預設貨幣</label>
              <WarmSelect size="sm" ariaLabel="預設貨幣" value={currency} options={CURRENCY_OPTIONS} onChange={setCurrency} className="font-mono" />
            </div>
          </div>
        </div>

        <div className="p-3.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
              <Flame className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" /> Firefly III 記帳連線
            </h3>
            <button
              type="button"
              onClick={() => void handleTestFirefly()}
              disabled={testingFf}
              className="px-2.5 py-1 text-[11px] font-bold rounded-lg border border-slate-300 dark:border-slate-700 flex items-center gap-1 hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              <RotateCw className={`w-3 h-3 ${testingFf ? "animate-spin" : ""}`} /> 測試連線
            </button>
          </div>
          {fireflyTest && (
            <div className={`p-2 rounded-xl text-[11px] font-mono ${fireflyTest.ok ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300" : "bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-300"}`}>
              {fireflyTest.message}
            </div>
          )}
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">Base URL</label>
            <input
              type="text"
              value={fireflyUrl}
              onChange={(e) => setFireflyUrl(e.target.value)}
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">Personal Access Token</label>
            <input
              type="text"
              value={fireflyToken}
              onChange={(e) => setFireflyToken(e.target.value)}
              className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
            />
          </div>
        </div>
      </div>

      <div className="flex justify-end">
        <button
          type="submit"
          disabled={saving}
          className="px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-2 shadow-sm disabled:opacity-50 transition-colors"
        >
          <Save className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中..." : "儲存一般與 Firefly III 設定"}</span>
        </button>
      </div>
    </form>
  );
};
