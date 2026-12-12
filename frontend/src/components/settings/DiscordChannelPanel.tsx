import React, { useState, useEffect, useCallback } from "react";
import { discordApi, type DiscordStatusResponse } from "@/api/discord";
import {
  MessageSquare,
  ShieldAlert,
  CheckCircle2,
  XCircle,
  Save,
  Send,
  RefreshCw,
} from "lucide-react";

export const DiscordChannelPanel: React.FC = () => {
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

  const syncFromResponse = (res: DiscordStatusResponse) => {
    setStatus(res);
    setEnabled(res.config.enabled);
    setBotToken(res.config.bot_token || "");
    setAllowedUserId(res.config.allowed_user_id);
    setNotifyChannelId(res.config.notify_channel_id);
    setChatChannelId(res.config.chat_channel_id);
  };

  const loadStatus = useCallback(async () => {
    try {
      const res = await discordApi.getStatus();
      syncFromResponse(res);
    } catch (err) {
      setFeedback({
        text: `讀取 Discord 狀態失敗：${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const handleToggleEnabled = async (nextVal: boolean) => {
    setEnabled(nextVal);
    setSaving(true);
    setFeedback(null);
    try {
      const res = await discordApi.updateConfig({ enabled: nextVal });
      syncFromResponse(res);
      setFeedback({
        text: nextVal ? "已啟用 Discord Bot 並嘗試背景連線" : "已停用 Discord Bot 連線",
        isErr: false,
      });
    } catch (err) {
      setFeedback({
        text: `切換開關失敗：${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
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
      });
      syncFromResponse(res);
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
    return (
      <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 text-xs text-slate-400">
        載入 Discord 隨身通道狀態中...
      </div>
    );
  }

  const installed = status?.installed ?? false;
  const running = status?.running ?? false;

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-sm font-extrabold flex items-center gap-2">
              <MessageSquare className="w-4 h-4 text-indigo-500" />
              Discord Bot 隨身通訊通道 (Discord Companion Channel)
            </h2>
            {!installed ? (
              <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 font-bold">
                ⚠️ 未安裝 discord.py（執行 pip install discord.py）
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
          <p className="text-[11px] text-slate-500 mt-0.5">
            支援手機隨時私訊記帳（附 HITL 確認按鈕）、5 顆零 Token 快捷指令（/summary, /habit, /today, /pomo, /new）與主動關懷推播
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={loadStatus}
            className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-500 hover:text-indigo-500"
            title="重新整理連線狀態"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
          <label className="flex items-center gap-2 text-xs font-bold cursor-pointer">
            <input
              type="checkbox"
              checked={enabled}
              disabled={!installed || saving}
              onChange={(e) => handleToggleEnabled(e.target.checked)}
              className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
            />
            <span>啟用 Discord Bot</span>
          </label>
        </div>
      </div>

      {/* Mandatory Developer Portal Intent Reminder */}
      <div className="p-3 rounded-xl bg-amber-50/90 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/70 text-amber-800 dark:text-amber-200 text-xs flex items-start gap-2.5">
        <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
        <div className="space-y-1 leading-relaxed">
          <p className="font-extrabold">
            ⚠️ 重要權限提醒：請務必至 Discord Developer Portal 的 Bot 頁面開啟「Message Content Intent」權限（並建議關閉 Public Bot）！
          </p>
          <p className="text-[11px] opacity-90">
            若未開啟 Message Content Intent，Bot 連線時將無法讀取頻道或私訊文字內容；所有訊息與按鈕皆受下方「Allowed User ID」安全白名單保護。
          </p>
        </div>
      </div>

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
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Discord Bot Token（Fernet 加密儲存，留空不覆蓋既有金鑰）
            </label>
            <input
              type="password"
              value={botToken}
              onChange={(e) => setBotToken(e.target.value)}
              placeholder={status?.config.has_bot_token ? "已加密儲存（留空保留原值）" : "貼上 Discord Bot Token"}
              className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Allowed User ID（必填安全白名單，多組可用逗號分隔）
            </label>
            <input
              type="text"
              value={allowedUserId}
              onChange={(e) => setAllowedUserId(e.target.value)}
              placeholder="例如: 123456789012345678"
              className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Notify Channel ID（選填，主動陪伴推播頻道；留空預設私訊 DM）
            </label>
            <input
              type="text"
              value={notifyChannelId}
              onChange={(e) => setNotifyChannelId(e.target.value)}
              placeholder="留空則直接私訊 DM 白名單首位 User ID"
              className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-slate-500 mb-1">
              Chat Channel ID（選填，免 @Bot 專屬對話頻道；留空則回應 DM 與 @提及）
            </label>
            <input
              type="text"
              value={chatChannelId}
              onChange={(e) => setChatChannelId(e.target.value)}
              placeholder="留空則僅於私訊 DM 或頻道 @Bot 時觸發對話"
              className="w-full px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2.5 pt-1">
          <button
            type="button"
            onClick={handleTestNotify}
            disabled={!running || testing}
            className="px-3.5 py-2 rounded-xl border border-indigo-200 dark:border-indigo-800 text-indigo-600 dark:text-indigo-300 font-bold flex items-center gap-1.5 disabled:opacity-40"
          >
            <Send className="w-3.5 h-3.5" />
            <span>{testing ? "發送中..." : "發送測試推播"}</span>
          </button>

          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "套用中..." : "儲存並套用"}</span>
          </button>
        </div>
      </form>
    </div>
  );
};
