import React, { useState, useEffect, useCallback } from "react";
import { googleApi, type GoogleStatusResponse } from "@/api/google";
import { GoogleSyncActions } from "@/components/settings/GoogleSyncActions";
import { GoogleSyncConfigFields } from "@/components/settings/GoogleSyncConfigFields";
import {
  DismissibleNoticeBanner,
  NoticeFooterTriggers,
  useDismissibleNotice,
} from "@/components/settings/DismissibleNoticeBanner";
import { GuideDocModal } from "@/components/settings/GuideDocModal";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { CalendarCheck, CheckCircle2, XCircle, Info } from "lucide-react";

interface Props {
  embedded?: boolean;
  onStatusChange?: (status: GoogleStatusResponse) => void;
}

export const GoogleSyncPanel: React.FC<Props> = ({ embedded = false, onStatusChange }) => {
  const [status, setStatus] = useState<GoogleStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [feedback, setFeedback] = useState<{ text: string; isErr: boolean } | null>(null);

  const [enabled, setEnabled] = useState(false);
  const [bidirectionalEnabled, setBidirectionalEnabled] = useState(true);
  const [pullIntervalMinutes, setPullIntervalMinutes] = useState(10);
  const [syncCalendar, setSyncCalendar] = useState(true);
  const [syncTasks, setSyncTasks] = useState(true);
  const [clientId, setClientId] = useState("");
  const [clientSecret, setClientSecret] = useState("");
  const [calendarId, setCalendarId] = useState("primary");
  const [tasklistId, setTasklistId] = useState("@default");
  const [guideOpen, setGuideOpen] = useState(false);
  const [noticeDismissed, setNoticeDismissed] = useDismissibleNotice("google_testing_mode_notice");

  const syncFromResponse = (res: GoogleStatusResponse) => {
    setStatus(res);
    setEnabled(res.enabled);
    setBidirectionalEnabled(res.bidirectional_enabled ?? true);
    setPullIntervalMinutes(res.pull_interval_minutes ?? 10);
    setSyncCalendar(res.sync_calendar);
    setSyncTasks(res.sync_tasks);
    setCalendarId(res.calendar_id || "primary");
    setTasklistId(res.tasklist_id || "@default");
    onStatusChange?.(res);
  };

  const loadStatus = useCallback(async () => {
    try {
      syncFromResponse(await googleApi.getStatus());
    } catch (err) {
      setFeedback({ text: `讀取 Google 狀態失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const authResult = params.get("google_auth");
    if (authResult === "success") {
      setFeedback({ text: "Google 帳號授權成功！已自動啟用同步。", isErr: false });
      window.history.replaceState({}, document.title, window.location.pathname);
    } else if (authResult === "error") {
      setFeedback({ text: `Google 授權未完成：${params.get("reason") || "已取消"}`, isErr: true });
      window.history.replaceState({}, document.title, window.location.pathname);
    }
    loadStatus();
  }, [loadStatus]);

  const handleToggle = async (
    field: "enabled" | "sync_calendar" | "sync_tasks",
    nextVal: boolean
  ) => {
    if (field === "enabled") setEnabled(nextVal);
    if (field === "sync_calendar") setSyncCalendar(nextVal);
    if (field === "sync_tasks") setSyncTasks(nextVal);
    setSaving(true);
    setFeedback(null);
    try {
      syncFromResponse(await googleApi.updateConfig({ [field]: nextVal }));
    } catch (err) {
      setFeedback({ text: `更新失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      const trimmedId = clientId.trim();
      const trimmedSecret = clientSecret.trim();
      const res = await googleApi.updateConfig({
        enabled,
        bidirectional_enabled: bidirectionalEnabled,
        pull_interval_minutes: pullIntervalMinutes,
        sync_calendar: syncCalendar,
        sync_tasks: syncTasks,
        client_id: trimmedId || undefined,
        client_secret: trimmedSecret || undefined,
        calendar_id: calendarId,
        tasklist_id: tasklistId,
      });
      setClientId("");
      setClientSecret("");
      syncFromResponse(res);
      setFeedback({ text: "Google 同步設定與憑證已安全儲存！", isErr: false });
    } catch (err) {
      setFeedback({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleConnectGoogle = async () => {
    setConnecting(true);
    setFeedback(null);
    try {
      const trimmedId = clientId.trim();
      const trimmedSecret = clientSecret.trim();
      if (trimmedId || trimmedSecret) {
        await googleApi.updateConfig({
          client_id: trimmedId || undefined,
          client_secret: trimmedSecret || undefined,
          calendar_id: calendarId,
          tasklist_id: tasklistId,
        });
      }
      const redirectUri = `${window.location.origin}/api/v1/integrations/google/callback`;
      const res = await googleApi.getAuthorizeUrl(redirectUri);
      window.location.href = res.authorize_url;
    } catch (err) {
      setFeedback({ text: `取得授權網址失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
      setConnecting(false);
    }
  };

  const handleDisconnect = async () => {
    if (!window.confirm("確定要中斷 Google 帳號連結嗎？（Client ID/Secret 將保留）")) return;
    setSaving(true);
    setFeedback(null);
    try {
      syncFromResponse(await googleApi.disconnect());
      setFeedback({ text: "已中斷 Google 帳號連結。", isErr: false });
    } catch (err) {
      setFeedback({ text: `中斷連結失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleSyncNow = async () => {
    setSyncing(true);
    setFeedback(null);
    try {
      const res = await googleApi.syncNow("both");
      await loadStatus();
      if (res.errors.length > 0) {
        setFeedback({
          text: `同步完成（推送 ${res.synced_events} 日曆 / ${res.synced_tasks} 任務 · 拉回 ${res.pulled_events} 日曆 / ${res.pulled_tasks} 任務），部分失敗：${res.errors[0]}`,
          isErr: true,
        });
      } else {
        setFeedback({
          text: `立即雙向同步完成！推送 ${res.synced_events} 日曆 / ${res.synced_tasks} 任務 · 拉回 ${res.pulled_events} 日曆 / ${res.pulled_tasks} 任務。`,
          isErr: false,
        });
      }
    } catch (err) {
      setFeedback({ text: `立即雙向同步失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSyncing(false);
    }
  };

  if (loading) {
    const msg = <div className="text-xs text-[var(--wasat-text-muted)]">載入 Google 日曆與待辦同步設定中...</div>;
    return embedded ? msg : <WarmInteractiveCard glowTone="neutral" padding="md">{msg}</WarmInteractiveCard>;
  }

  const connected = status?.connected ?? false;

  const content = (
    <div className="space-y-3.5">
      {!embedded && (
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-sm font-extrabold flex items-center gap-2">
            <CalendarCheck className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            Google 日曆與待辦
          </h2>
          {connected ? (
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300 font-bold">
              🟢 已連結 {status?.account_email ? `(${status.account_email})` : ""}
            </span>
          ) : (
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400 font-bold">⚪ 未連結</span>
          )}
        </div>
      )}

      <DismissibleNoticeBanner
        storageKey="google_testing_mode_notice"
        title="快速連線指引"
        description="於 Google Cloud 啟用 Calendar 與 Tasks API 並建立 OAuth 憑證後，貼入下方儲存即可授權同步。"
        icon={<Info className="w-4 h-4 shrink-0 mt-0.5 text-sky-600 dark:text-sky-400" />}
        bannerClassName="p-3 rounded-xl bg-sky-50/80 dark:bg-sky-950/30 border border-sky-200 dark:border-sky-800/60 text-sky-800 dark:text-sky-200 text-[11px] flex flex-col sm:flex-row sm:items-start justify-between gap-3 leading-relaxed"
        dismissed={noticeDismissed}
        onDismissedChange={setNoticeDismissed}
        hideWhenDismissed
        guideButton={{ label: "查看完整設定教學", onOpen: () => setGuideOpen(true) }}
      />

      {status?.last_error && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-xs font-mono flex items-center gap-2">
          <XCircle className="w-4 h-4 shrink-0" />
          <span>最近錯誤：{status.last_error}</span>
        </div>
      )}

      {feedback && (
        <div className={`p-3 rounded-xl text-xs font-semibold flex items-center gap-2 ${feedback.isErr ? "bg-rose-50 text-rose-600 border border-rose-200" : "bg-emerald-50 text-emerald-600 border border-emerald-200"}`}>
          {feedback.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle2 className="w-4 h-4 shrink-0" />}
          <span>{feedback.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
        <label className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex items-center justify-between cursor-pointer">
          <span className="font-bold">同步行程至 Google 日曆</span>
          <input type="checkbox" checked={syncCalendar} disabled={saving} onChange={(e) => handleToggle("sync_calendar", e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer" />
        </label>
        <label className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex items-center justify-between cursor-pointer">
          <span className="font-bold">同步待辦、提醒與帶截止日習慣至 Google Tasks</span>
          <input type="checkbox" checked={syncTasks} disabled={saving} onChange={(e) => handleToggle("sync_tasks", e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer" />
        </label>
      </div>

      <form onSubmit={handleSaveConfig} className="space-y-3 text-xs">
        <GoogleSyncConfigFields
          clientId={clientId}
          clientSecret={clientSecret}
          clientIdMasked={status?.client_id_masked ?? ""}
          clientSecretMasked={status?.client_secret_masked ?? ""}
          calendarId={calendarId}
          tasklistId={tasklistId}
          bidirectionalEnabled={bidirectionalEnabled}
          pullIntervalMinutes={pullIntervalMinutes}
          onChangeClientId={setClientId}
          onChangeClientSecret={setClientSecret}
          onChangeCalendarId={setCalendarId}
          onChangeTasklistId={setTasklistId}
          onChangeBidirectionalEnabled={setBidirectionalEnabled}
          onChangePullIntervalMinutes={setPullIntervalMinutes}
        />

        <GoogleSyncActions
          linkedCount={status?.linked_count ?? 0}
          lastSyncedAt={status?.last_synced_at ?? null}
          lastPulledAt={status?.last_pulled_at ?? null}
          saving={saving}
          connecting={connecting}
          syncing={syncing}
          connected={connected}
          enabled={enabled}
          leftSlot={
            <>
              <label className="flex items-center gap-2 text-xs font-bold cursor-pointer">
                <input type="checkbox" checked={enabled} disabled={saving} onChange={(e) => handleToggle("enabled", e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer" />
                <span>啟用 Google 同步</span>
              </label>
              {noticeDismissed && <NoticeFooterTriggers onOpenGuide={() => setGuideOpen(true)} onReopenNotice={() => setNoticeDismissed(false)} />}
            </>
          }
          onConnect={handleConnectGoogle}
          onSyncNow={handleSyncNow}
          onDisconnect={handleDisconnect}
        />
      </form>
      <GuideDocModal open={guideOpen} slug="google-oauth-setup" title="Google 日曆與待辦完整設定教學" onClose={() => setGuideOpen(false)} />
    </div>
  );

  return embedded ? content : <WarmInteractiveCard glowTone="sage" padding="md">{content}</WarmInteractiveCard>;
};
