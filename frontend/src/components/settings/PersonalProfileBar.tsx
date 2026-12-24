import React, { useEffect, useState } from "react";
import { settingsApi, type AppSettingsResponse } from "@/api/settings";
import { WarmSelect } from "@/components/common/WarmSelect";
import { useAppStore } from "@/stores/useAppStore";
import { CheckCircle, Save, XCircle } from "lucide-react";

const TIMEZONES = [
  { value: "Asia/Taipei", label: "Asia/Taipei (UTC+8)" },
  { value: "Asia/Tokyo", label: "Asia/Tokyo (UTC+9)" },
  { value: "Europe/Dublin", label: "Europe/Dublin (UTC+0)" },
  { value: "Europe/London", label: "Europe/London (UTC+0)" },
  { value: "Europe/Berlin", label: "Europe/Berlin (UTC+1)" },
  { value: "America/New_York", label: "America/New_York (UTC-5)" },
  { value: "UTC", label: "UTC (UTC+0)" },
];

interface Props {
  initial: AppSettingsResponse;
  onUpdated: (updated: AppSettingsResponse) => void;
  formId?: string;
  hideSubmitButton?: boolean;
  onSavingChange?: (saving: boolean) => void;
}

export const PersonalProfileBar: React.FC<Props> = ({
  initial,
  onUpdated,
  formId,
  hideSubmitButton = false,
  onSavingChange,
}) => {
  const { syncFeatureToggles } = useAppStore();
  const [userName, setUserName] = useState(initial.user_name);
  const [botName, setBotName] = useState(initial.bot_name);
  const [timezone, setTimezone] = useState(initial.timezone);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<{ text: string; isErr: boolean } | null>(null);

  useEffect(() => {
    setUserName(initial.user_name);
    setBotName(initial.bot_name);
    setTimezone(initial.timezone);
  }, [initial.user_name, initial.bot_name, initial.timezone]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    onSavingChange?.(true);
    setMsg(null);
    try {
      const updated = await settingsApi.updateSettings({
        user_name: userName,
        bot_name: botName,
        timezone,
      });
      syncFeatureToggles(updated);
      onUpdated(updated);
      setMsg({ text: "個人與夥伴設定已儲存並即時生效！", isErr: false });
    } catch (err: unknown) {
      setMsg({
        text: `儲存失敗: ${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setSaving(false);
      onSavingChange?.(false);
    }
  };

  return (
    <form id={formId} onSubmit={handleSubmit} className="space-y-3">
      {msg && (
        <div
          className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 ${
            msg.isErr
              ? "bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
              : "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
          }`}
        >
          {msg.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle className="w-4 h-4 shrink-0" />}
          <span>{msg.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div>
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
            使用者稱呼
          </label>
          <input
            type="text"
            value={userName}
            onChange={(e) => setUserName(e.target.value)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
            夥伴稱呼
          </label>
          <input
            type="text"
            value={botName}
            onChange={(e) => setBotName(e.target.value)}
            className="w-full px-3 py-1.5 text-xs rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
            所在時區
          </label>
          <WarmSelect
            size="sm"
            ariaLabel="所在時區"
            value={timezone}
            options={TIMEZONES}
            onChange={setTimezone}
            className="font-mono"
          />
        </div>
      </div>

      {!hideSubmitButton && (
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "儲存中..." : "儲存個人與夥伴設定"}</span>
          </button>
        </div>
      )}
    </form>
  );
};
