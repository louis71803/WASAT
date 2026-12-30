import React, { useState, useEffect, useCallback, useRef } from "react";
import { discordApi, type DiscordStatusResponse } from "@/api/discord";
import {
  DismissibleNoticeBanner,
  NoticeFooterTriggers,
  useDismissibleNotice,
} from "@/components/settings/DismissibleNoticeBanner";
import { DiscordRhythmControls } from "@/components/settings/DiscordRhythmControls";
import { GuideDocModal } from "@/components/settings/GuideDocModal";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { MessageSquare, ShieldAlert, CheckCircle2, XCircle, Save, Send, RefreshCw } from "lucide-react";

interface Props {
  embedded?: boolean;
  onStatusChange?: (status: DiscordStatusResponse) => void;
}

export const DiscordChannelPanel: React.FC<Props> = ({ embedded = false, onStatusChange }) => {
  const [status, setStatus] = useState<DiscordStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [feedback, setFeedback] = useState<{ text: string; isErr: boolean } | null>(null);

  const [enabled, setEnabled] = useState(false);
  const [botToken, setBotToken] = useState("");
  const [allowedUserId, setAllowedUserId] = useState("");
  const [notifyChannelId, setNotifyChannelId] = useState("");
  const [chatChannelId, setChatChannelId] = useState("");
  const [debounceMs, setDebounceMs] = useState(2500);
  const [reactOnlyEnabled, setReactOnlyEnabled] = useState(true);
  const [guideOpen, setGuideOpen] = useState(false);
  const [noticeDismissed, setNoticeDismissed] = useDismissibleNotice("discord_intent_notice");
  const handshakeTimersRef = useRef<number[]>([]);

  const clearHandshakeTimers = useCallback(() => {
    for (const id of handshakeTimersRef.current) window.clearTimeout(id);
    handshakeTimersRef.current = [];
  }, []);

  useEffect(() => () => clearHandshakeTimers(), [clearHandshakeTimers]);

  const syncFromResponse = useCallback(
    (res: DiscordStatusResponse, pollIfConnecting = false) => {
      setStatus(res);
      setEnabled(res.config.enabled);
      setBotToken(res.config.bot_token || "");
      setAllowedUserId(res.config.allowed_user_id);
      setNotifyChannelId(res.config.notify_channel_id);
      setChatChannelId(res.config.chat_channel_id);
      setDebounceMs(res.config.debounce_ms ?? 2500);
      setReactOnlyEnabled(res.config.react_only_enabled ?? true);
      onStatusChange?.(res);

      if (pollIfConnecting && res.config.enabled && !res.running && !res.last_error) {
        clearHandshakeTimers();
        for (const delayMs of [2200, 4500]) {
          const timerId = window.setTimeout(() => {
            void discordApi
              .getStatus()
              .then((next) => syncFromResponse(next, false))
              .catch(() => null);
          }, delayMs);
          handshakeTimersRef.current.push(timerId);
        }
      }
    },
    [clearHandshakeTimers, onStatusChange]
  );

  const loadStatus = useCallback(async () => {
    try {
      const res = await discordApi.getStatus();
      syncFromResponse(res);
    } catch (err) {
      setFeedback({ text: `讀取 Discord 狀態失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setLoading(false);
    }
  }, [syncFromResponse]);

  useEffect(() => { loadStatus(); }, [loadStatus]);

  const handleToggleEnabled = async (nextVal: boolean) => {
    setEnabled(nextVal);
    setSaving(true);
    setFeedback(null);
    try {
      const res = await discordApi.updateConfig({ enabled: nextVal });
      syncFromResponse(res, nextVal);
      setFeedback({ text: nextVal ? "已啟用 Discord Bot 並嘗試背景連線" : "已停用 Discord Bot 連線", isErr: false });
    } catch (err) {
      setFeedback({ text: `切換開關失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      const res = await discordApi.updateConfig({
        enabled,
        bot_token: botToken,
        allowed_user_id: allowedUserId,
        notify_channel_id: notifyChannelId,
        chat_channel_id: chatChannelId,
        debounce_ms: debounceMs,
        react_only_enabled: reactOnlyEnabled,
      });
      syncFromResponse(res, enabled);
      setFeedback({ text: "Discord 設定已儲存並即時套用！", isErr: false });
    } catch (err) {
      setFeedback({
        text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTestNotify = async () => {
    setTesting(true);
    setFeedback(null);
    try {
      const res = await discordApi.testNotify();
      setFeedback({
        text: `${res.message}${res.target ? `（目標：${res.target}）` : ""}`,
        isErr: !res.ok,
      });
    } catch (err) {
      setFeedback({
        text: `測試推播失敗：${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setTesting(false);
    }
  };

  if (loading) {
    const msg = <div className="text-xs text-[var(--wasat-text-muted)]">載入 Discord 連線狀態中...</div>;
    return embedded ? msg : <WarmInteractiveCard glowTone="neutral" padding="md">{msg}</WarmInteractiveCard>;
  }

  const installed = status?.installed ?? false;
  const running = status?.running ?? false;

  const content = (
    <div className="space-y-3.5">
      {!embedded && (
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-sm font-extrabold flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            Discord 機器人
          </h2>
          {!installed ? (
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 font-bold">
              ⚠️ 尚未安裝 Discord 套件
            </span>
          ) : running ? (
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300 font-bold">
              🟢 運行中 {status?.bot_user ? `(${status.bot_user})` : ""}
            </span>
          ) : (
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400 font-bold">
              ⚪ 已停用 / 未連線
            </span>
          )}
        </div>
      )}

      <DismissibleNoticeBanner
        storageKey="discord_intent_notice"
        title="快速連線指引"
        description="請於 Discord Developer Portal 開啟 Message Content Intent 並關閉 Public Bot，再貼入 Bot Token 與您的 User ID 即可啟用。"
        icon={<ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />}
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
        <div
          className={`p-3 rounded-xl text-xs font-semibold flex items-center gap-2 ${
            feedback.isErr
              ? "bg-rose-50 text-rose-600 border border-rose-200"
              : "bg-emerald-50 text-emerald-600 border border-emerald-200"
          }`}
        >
          {feedback.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle2 className="w-4 h-4 shrink-0" />}
          <span>{feedback.text}</span>
        </div>
      )}

      <form onSubmit={handleSaveConfig} className="space-y-3 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Discord Bot Token（安全加密儲存，留空保留原值）</label>
            <input type="password" value={botToken} onChange={(e) => setBotToken(e.target.value)} placeholder={status?.config.has_bot_token ? "已加密儲存（留空保留原值）" : "貼上 Discord Bot Token"} className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Allowed User ID（必填安全白名單，多組可用逗號分隔）</label>
            <input type="text" value={allowedUserId} onChange={(e) => setAllowedUserId(e.target.value)} placeholder="例如: 123456789012345678" className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Notify Channel ID（選填，主動陪伴推播頻道；留空預設私訊 DM）</label>
            <input type="text" value={notifyChannelId} onChange={(e) => setNotifyChannelId(e.target.value)} placeholder="留空則直接私訊 DM 白名單首位 User ID" className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">Chat Channel ID（選填，免 @Bot 專屬對話頻道；留空則回應 DM 與 @提及）</label>
            <input type="text" value={chatChannelId} onChange={(e) => setChatChannelId(e.target.value)} placeholder="留空則僅於私訊 DM 或頻道 @Bot 時觸發對話" className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
        </div>

        <DiscordRhythmControls
          debounceMs={debounceMs}
          reactOnlyEnabled={reactOnlyEnabled}
          disabled={saving}
          onChangeDebounceMs={setDebounceMs}
          onChangeReactOnlyEnabled={setReactOnlyEnabled}
        />

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <label className="flex items-center gap-2 text-xs font-bold cursor-pointer">
              <input type="checkbox" checked={enabled} disabled={!installed || saving} onChange={(e) => handleToggleEnabled(e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer" />
              <span>啟用 Discord 機器人</span>
            </label>
            <button type="button" onClick={loadStatus} className="p-1.5 rounded-lg border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[#D97757]" title="重新整理連線狀態">
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
            {embedded && !installed && (
              <span className="text-[11px] px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 font-bold">⚠️ 尚未安裝 Discord 套件</span>
            )}
            {embedded && running && status?.bot_user && (
              <span className="text-[11px] font-mono text-emerald-700 dark:text-emerald-300">({status.bot_user})</span>
            )}
            {noticeDismissed && (
              <NoticeFooterTriggers onOpenGuide={() => setGuideOpen(true)} onReopenNotice={() => setNoticeDismissed(false)} />
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button type="button" onClick={handleTestNotify} disabled={!running || testing} className="px-3.5 py-2 rounded-xl border border-[#D97757]/35 text-[#C46344] dark:text-[#E88D6D] font-bold flex items-center gap-1.5 disabled:opacity-40">
              <Send className="w-3.5 h-3.5" />
              <span>{testing ? "發送中..." : "發送測試推播"}</span>
            </button>
            <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors">
              <Save className="w-3.5 h-3.5" />
              <span>{saving ? "套用中..." : "儲存並套用"}</span>
            </button>
          </div>
        </div>
      </form>
      <GuideDocModal
        open={guideOpen}
        slug="discord-setup"
        title="Discord 機器人完整設定教學"
        onClose={() => setGuideOpen(false)}
      />
    </div>
  );

  return embedded ? content : <WarmInteractiveCard glowTone="amber" padding="md">{content}</WarmInteractiveCard>;
};
