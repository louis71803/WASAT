import React from "react";
import { WarmSelect } from "@/components/common/WarmSelect";

const PULL_INTERVAL_OPTIONS = [
  { value: "5", label: "5 分鐘" },
  { value: "10", label: "10 分鐘（預設）" },
  { value: "15", label: "15 分鐘" },
  { value: "30", label: "30 分鐘" },
  { value: "60", label: "60 分鐘" },
];

interface Props {
  clientId: string;
  clientSecret: string;
  clientIdMasked: string;
  clientSecretMasked: string;
  calendarId: string;
  tasklistId: string;
  bidirectionalEnabled: boolean;
  pullIntervalMinutes: number;
  onChangeClientId: (val: string) => void;
  onChangeClientSecret: (val: string) => void;
  onChangeCalendarId: (val: string) => void;
  onChangeTasklistId: (val: string) => void;
  onChangeBidirectionalEnabled: (val: boolean) => void;
  onChangePullIntervalMinutes: (val: number) => void;
}

export const GoogleSyncConfigFields: React.FC<Props> = ({
  clientId,
  clientSecret,
  clientIdMasked,
  clientSecretMasked,
  calendarId,
  tasklistId,
  bidirectionalEnabled,
  pullIntervalMinutes,
  onChangeClientId,
  onChangeClientSecret,
  onChangeCalendarId,
  onChangeTasklistId,
  onChangeBidirectionalEnabled,
  onChangePullIntervalMinutes,
}) => {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40">
        <label className="flex items-center justify-between cursor-pointer">
          <span className="font-bold text-slate-700 dark:text-slate-300">
            啟用雙向拉取（自動同步手機端 Google 異動）
          </span>
          <input
            type="checkbox"
            checked={bidirectionalEnabled}
            onChange={(e) => onChangeBidirectionalEnabled(e.target.checked)}
            className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer"
          />
        </label>

        <div className="flex items-center justify-between gap-2">
          <span className="font-semibold text-slate-600 dark:text-slate-400">自動拉取間隔</span>
          <WarmSelect
            size="sm"
            ariaLabel="自動拉取間隔"
            value={String(pullIntervalMinutes)}
            options={PULL_INTERVAL_OPTIONS}
            onChange={(val) => onChangePullIntervalMinutes(Number(val))}
            className="w-40 font-mono"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">
            OAuth Client ID（儲存後遮罩，留空保留原值）
          </label>
          <input
            type="text"
            autoComplete="off"
            value={clientId}
            onChange={(e) => onChangeClientId(e.target.value)}
            placeholder={
              clientIdMasked
                ? `已儲存：${clientIdMasked}（留空保留原值）`
                : "貼上 GCP OAuth 2.0 Client ID"
            }
            className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">
            OAuth Client Secret（安全加密儲存，留空保留原值）
          </label>
          <input
            type="password"
            autoComplete="new-password"
            value={clientSecret}
            onChange={(e) => onChangeClientSecret(e.target.value)}
            placeholder={
              clientSecretMasked
                ? `已儲存：${clientSecretMasked}（留空保留原值）`
                : "貼上 GCP OAuth 2.0 Client Secret"
            }
            className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Calendar ID</label>
          <input
            type="text"
            value={calendarId}
            onChange={(e) => onChangeCalendarId(e.target.value)}
            className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Task List ID</label>
          <input
            type="text"
            value={tasklistId}
            onChange={(e) => onChangeTasklistId(e.target.value)}
            className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
          />
        </div>
      </div>
    </div>
  );
};
