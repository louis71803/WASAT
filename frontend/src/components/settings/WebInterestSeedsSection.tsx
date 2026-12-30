import React, { useCallback, useEffect, useState } from "react";
import {
  webRadarApi,
  type InterestSeedItem,
  type SharedTopicItem,
  type WebRadarConfigResponse,
} from "@/api/webRadar";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { SettingsAccordionItem } from "@/components/settings/SettingsAccordionItem";
import { ExternalLink, Lock, Plus, Trash2, Volume2, VolumeX } from "lucide-react";

const WEEKLY_CAP_OPTIONS: WarmSelectOption[] = [
  { value: "3", label: "每週最多 3 次" },
  { value: "5", label: "每週最多 5 次" },
  { value: "7", label: "每週最多 7 次（約每日 1 次）" },
  { value: "14", label: "每週最多 14 次（約每日 2 次）" },
  { value: "21", label: "每週最多 21 次（約每日 3 次）" },
  { value: "0", label: "不限次數（僅依空檔冷卻）" },
];

interface Props {
  webRadarEnabled: boolean;
  proactiveShareEnabled: boolean;
  weeklyShareCap: number;
  onConfigUpdated: (cfg: WebRadarConfigResponse) => void;
}

const getSeedStatusTag = (seed: InterestSeedItem, nowMs: number): { label: string; ready: boolean } => {
  if (seed.muted) return { label: "已靜音", ready: false };
  if (seed.cooldown_until && Date.parse(seed.cooldown_until) > nowMs) return { label: "冷卻中", ready: false };
  if (Date.parse(seed.ready_after) > nowMs) return { label: "醞釀中", ready: false };
  return seed.affinity_score >= 7.5 ? { label: "可探索", ready: true } : { label: "累積中", ready: false };
};

const getFeedbackBadge = (share: SharedTopicItem): { text: string; cls: string } => {
  if (!share.feedback_settled) return { text: "待回饋", cls: "text-[var(--wasat-text-muted)] bg-[var(--wasat-surface-muted)]" };
  if (share.feedback_score > 0) return { text: "已互動", cls: "text-[#35634D] bg-[#EEF5F0] dark:text-[#93C7AB] dark:bg-[#1E2E26]" };
  return { text: "已略過", cls: "text-amber-700 bg-amber-50 dark:text-amber-300 dark:bg-amber-950/40" };
};

export const WebInterestSeedsSection: React.FC<Props> = ({
  webRadarEnabled, proactiveShareEnabled, weeklyShareCap, onConfigUpdated,
}) => {
  const [seeds, setSeeds] = useState<InterestSeedItem[]>([]);
  const [recentShares, setRecentShares] = useState<SharedTopicItem[]>([]);
  const [shares7d, setShares7d] = useState(0);
  const [newTopic, setNewTopic] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [adding, setAdding] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadInterests = useCallback(async () => {
    try {
      const data = await webRadarApi.listInterestSeeds();
      setSeeds(data.seeds);
      setRecentShares(data.recent_shares);
      setShares7d(data.shares_last_7_days);
    } catch (err: unknown) { console.error(err); }
  }, []);

  useEffect(() => { void loadInterests(); }, [loadInterests]);

  const runAction = async (fn: () => Promise<void>) => {
    setErrorMsg(null);
    try { await fn(); } catch (err: unknown) { setErrorMsg(err instanceof Error ? err.message : String(err)); }
  };

  const handleAddTopic = () => {
    const trimmed = newTopic.trim();
    if (!trimmed) return;
    setAdding(true);
    void runAction(async () => {
      await webRadarApi.createInterestSeed(trimmed);
      setNewTopic("");
      await loadInterests();
    }).finally(() => setAdding(false));
  };

  const handleMutateSeed = (seedId: number, fn: () => Promise<unknown>) => {
    setBusyId(seedId);
    void runAction(async () => { await fn(); await loadInterests(); }).finally(() => setBusyId(null));
  };

  const nowMs = Date.now();
  const capValue = String(weeklyShareCap);
  const capOptions: WarmSelectOption[] = WEEKLY_CAP_OPTIONS.some((o) => o.value === capValue)
    ? WEEKLY_CAP_OPTIONS
    : [{ value: capValue, label: `每週最多 ${weeklyShareCap} 次` }, ...WEEKLY_CAP_OPTIONS];

  const isShareActive = webRadarEnabled && proactiveShareEnabled;
  const drawerBadge = isShareActive
    ? (seeds.length > 0 ? `已啟用 · ${seeds.length} 個主題` : "已啟用")
    : (seeds.length > 0 ? `未啟用 · ${seeds.length} 個主題` : "未啟用");

  const shareStatusText = !webRadarEnabled
    ? "請先於上方開啟「啟用連網即時查證」"
    : weeklyShareCap === 0
    ? `近 7 天已主動分享 ${shares7d} 則 · 不限上限（對話即時搜尋不限）`
    : `近 7 天已主動分享 ${shares7d} / ${weeklyShareCap} 則（對話即時搜尋不限）`;

  return (
    <SettingsAccordionItem compact title="空檔主動分享與興趣清單" badge={drawerBadge} badgeTone={isShareActive ? "success" : "muted"}>
      <div className="space-y-3 text-xs">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <label className="flex items-center gap-2 font-bold text-[var(--wasat-text)] cursor-pointer">
              <input type="checkbox" checked={proactiveShareEnabled} disabled={!webRadarEnabled} onChange={(e) => void runAction(async () => onConfigUpdated(await webRadarApi.updateConfig({ proactive_share_enabled: e.target.checked })))} className="h-4 w-4 accent-[#D97757] rounded cursor-pointer disabled:opacity-40 shrink-0" />
              <span>空檔主動分享新鮮事</span>
            </label>
            <div className="w-48 shrink-0">
              <WarmSelect size="sm" ariaLabel="每週分享上限" value={capValue} options={capOptions} onChange={(v) => { const parsed = Number.parseInt(v, 10); if (!Number.isNaN(parsed)) void runAction(async () => onConfigUpdated(await webRadarApi.updateConfig({ weekly_share_cap: parsed }))); }} />
            </div>
          </div>
          <p className="text-[11px] text-[var(--wasat-text-muted)]">{shareStatusText}</p>
        </div>

        {errorMsg && (
          <div className="px-3 py-2 rounded-xl text-[11px] font-semibold bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800">
            {errorMsg}
          </div>
        )}

        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <input
              type="text" value={newTopic} maxLength={12} onChange={(e) => setNewTopic(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); handleAddTopic(); } }}
              placeholder="+ 新增興趣主題（2–12 字，例如：郊山步道、手沖咖啡、本地LLM）"
              className="flex-1 px-3 py-1.5 text-xs rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
            />
            <button
              type="button" disabled={adding || !newTopic.trim()} onClick={handleAddTopic}
              className="px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] text-white font-bold flex items-center gap-1 disabled:opacity-45 transition-colors shrink-0"
            >
              <Plus className="w-3.5 h-3.5" /><span>新增</span>
            </button>
          </div>
          <p className="text-[11px] text-[var(--wasat-text-muted)] flex items-center gap-1">
            <Lock className="w-3 h-3 shrink-0" />
            <span>僅以純公開主題詞搜尋，背景情境備忘絕不送出外部</span>
          </p>
        </div>

        {seeds.length === 0 ? (
          <div className="py-3 text-center text-[11px] text-[var(--wasat-text-muted)] rounded-xl border border-dashed border-[var(--wasat-border)]">
            尚未累積興趣主題；日常聊天後由做夢自動醞釀，或直接於上方手動新增。
          </div>
        ) : (
          <div className="space-y-1.5">
            {seeds.map((seed) => {
              const st = getSeedStatusTag(seed, nowMs);
              const pct = Math.max(4, Math.min(100, Math.round((seed.affinity_score / 10) * 100)));
              return (
                <div key={seed.id} className={`flex items-center justify-between gap-2.5 px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] ${seed.muted ? "opacity-55" : ""}`}>
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-bold text-[var(--wasat-text)]">{seed.topic}</span>
                      <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]">
                        {seed.source === "user_explicit" ? "手動" : "推測"}
                      </span>
                      <span className={`px-1.5 py-0.5 rounded-full text-[10px] font-semibold ${st.ready ? "bg-[#EEF5F0] text-[#35634D] dark:bg-[#1E2E26] dark:text-[#93C7AB]" : "text-[var(--wasat-text-muted)] bg-[var(--wasat-surface-muted)]/70"}`}>
                        {st.label}
                      </span>
                      <span className="text-[10px] text-[var(--wasat-text-muted)]">{seed.affinity_score.toFixed(1)} / 10</span>
                    </div>
                    <div className="h-1.5 w-full max-w-[180px] rounded-full bg-[var(--wasat-surface-muted)] overflow-hidden">
                      <div className={`h-full rounded-full ${st.ready ? "bg-[#4F8A6E] dark:bg-[#6EB08F]" : "bg-[#D97757]/70"}`} style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button
                      type="button" disabled={busyId === seed.id}
                      onClick={() => handleMutateSeed(seed.id, () => webRadarApi.updateInterestSeed(seed.id, { muted: !seed.muted }))}
                      className="px-2 py-1 rounded-full border border-[var(--wasat-border)] text-[11px] font-semibold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] flex items-center gap-1"
                    >
                      {seed.muted ? <Volume2 className="w-3 h-3" /> : <VolumeX className="w-3 h-3" />}
                      <span>{seed.muted ? "啟用" : "靜音"}</span>
                    </button>
                    <button
                      type="button" disabled={busyId === seed.id} aria-label={`刪除 ${seed.topic}`}
                      onClick={() => handleMutateSeed(seed.id, () => webRadarApi.deleteInterestSeed(seed.id))}
                      className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {recentShares.length > 0 && (
          <div className="pt-1 space-y-1.5">
            <div className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">最近分享話題</div>
            {recentShares.slice(0, 3).map((share) => {
              const fb = getFeedbackBadge(share);
              return (
                <div key={share.id} className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-[var(--wasat-surface-muted)]/60 text-[11px]">
                  <a href={share.url} target="_blank" rel="noreferrer" className="min-w-0 flex-1 truncate text-[var(--wasat-text)] hover:underline flex items-center gap-1">
                    <span className="text-[var(--wasat-text-muted)] shrink-0">[{share.topic}]</span>
                    <span className="truncate">{share.title}</span>
                    <ExternalLink className="w-3 h-3 shrink-0 opacity-60" />
                  </a>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold shrink-0 ${fb.cls}`}>{fb.text}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </SettingsAccordionItem>
  );
};
