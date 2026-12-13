import React from "react";

interface Props {
  clientId: string;
  clientSecret: string;
  clientIdMasked: string;
  clientSecretMasked: string;
  calendarId: string;
  tasklistId: string;
  onChangeClientId: (val: string) => void;
  onChangeClientSecret: (val: string) => void;
  onChangeCalendarId: (val: string) => void;
  onChangeTasklistId: (val: string) => void;
}

export const GoogleSyncConfigFields: React.FC<Props> = ({
  clientId,
  clientSecret,
  clientIdMasked,
  clientSecretMasked,
  calendarId,
  tasklistId,
  onChangeClientId,
  onChangeClientSecret,
  onChangeCalendarId,
  onChangeTasklistId,
}) => {
  return (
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
          OAuth Client Secret（Fernet 加密儲存，留空保留原值）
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
  );
};
