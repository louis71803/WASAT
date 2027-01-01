import React, { useEffect, useState } from "react";
import { Check, Flame, Plus, Save, ShieldOff, Sparkles, X } from "lucide-react";
import { annualReviewApi, type ReviewGoalCreate } from "@/api/annualReview";
import {
  reportsApi,
  type MonthlyReflectionPayload,
  type MonthlyReportResponse,
} from "@/api/reports";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { GoalFormModal } from "@/components/reports/GoalFormModal";

interface MonthlyReflectionFormProps {
  month: string;
  initial: MonthlyReflectionPayload | null | undefined;
  onSaved: (updated: MonthlyReportResponse) => void;
}

export const MonthlyReflectionForm: React.FC<MonthlyReflectionFormProps> = ({
  month,
  initial,
  onSaved,
}) => {
  const [milestones, setMilestones] = useState<string[]>(
    initial?.milestones?.length ? initial.milestones : [""]
  );
  const [stopHabit, setStopHabit] = useState(initial?.stop_habit ?? "");
  const [strengthenHabit, setStrengthenHabit] = useState(initial?.strengthen_habit ?? "");
  const [freeNote, setFreeNote] = useState(initial?.free_note ?? "");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [goalModalOpen, setGoalModalOpen] = useState(false);

  useEffect(() => {
    setMilestones(initial?.milestones?.length ? initial.milestones : [""]);
    setStopHabit(initial?.stop_habit ?? "");
    setStrengthenHabit(initial?.strengthen_habit ?? "");
    setFreeNote(initial?.free_note ?? "");
    setSavedMsg(null);
  }, [month, initial]);

  const handleMilestoneChange = (idx: number, val: string) => {
    setMilestones((prev) => prev.map((item, i) => (i === idx ? val : item)));
  };

  const handleAddMilestone = () => {
    if (milestones.length < 3) setMilestones((prev) => [...prev, ""]);
  };

  const handleRemoveMilestone = (idx: number) => {
    setMilestones((prev) => {
      const next = prev.filter((_, i) => i !== idx);
      return next.length > 0 ? next : [""];
    });
  };

  const handleSave = async () => {
    setSaving(true);
    setSavedMsg(null);
    try {
      const payload: MonthlyReflectionPayload = {
        milestones: milestones.map((m) => m.trim()).filter(Boolean),
        goal_checkins: initial?.goal_checkins ?? [],
        stop_habit: stopHabit.trim(),
        strengthen_habit: strengthenHabit.trim(),
        free_note: freeNote.trim(),
      };
      const updated = await reportsApi.saveReflection(month, payload);
      onSaved(updated);
      setSavedMsg("已儲存至本月回顧，年底將自動納入年度總結（重新整理月報絕不覆蓋）！");
    } catch (err) {
      setSavedMsg(`儲存失敗：${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setSaving(false);
    }
  };

  const handleCreateExperimentGoal = async (payload: ReviewGoalCreate) => {
    await annualReviewApi.createGoal(payload);
    setSavedMsg(`已將「${payload.title}」加入下月小實驗，可於上方目標區一鍵轉為習慣追蹤！`);
  };

  const targetYear = Number(month.slice(0, 4)) || new Date().getFullYear();

  return (
    <WarmInteractiveCard glowTone="amber" padding="md">
      <div className="space-y-4 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
              <Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
              <span>月度修正系統筆記（選填）</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              記下 1–3 個本月里程碑與下月要調整的兩個小決策，存檔後年底自動帶入年度回顧。
            </p>
          </div>
          {milestones.length < 3 && (
            <button
              type="button"
              onClick={handleAddMilestone}
              className="flex items-center gap-1 px-2.5 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] font-semibold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>新增里程碑</span>
            </button>
          )}
        </div>

        <div className="space-y-2">
          <span className="text-[11px] font-bold text-[var(--wasat-text-muted)]">本月 1–3 個里程碑</span>
          {milestones.map((ms, idx) => (
            <div key={idx} className="flex items-center gap-2">
              <span className="w-5 text-center font-mono font-bold text-[#D97757] dark:text-[#E88D6D]">
                {idx + 1}.
              </span>
              <input
                type="text"
                value={ms}
                onChange={(e) => handleMilestoneChange(idx, e.target.value)}
                placeholder="例如：完成論文初稿、連續三週規律重訓、搞定居留行政手續"
                className="flex-1 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
              />
              {milestones.length > 1 && (
                <button
                  type="button"
                  onClick={() => handleRemoveMilestone(idx)}
                  className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-rose-600"
                  aria-label="移除里程碑"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <label className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30 space-y-1.5 block">
            <span className="flex items-center gap-1.5 font-bold text-[var(--wasat-text)]">
              <ShieldOff className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
              <span>要停止／減少的內耗習慣</span>
            </span>
            <input
              type="text"
              value={stopHabit}
              onChange={(e) => setStopHabit(e.target.value)}
              placeholder="例如：晚上 11 點後無意識刷短影音"
              className="w-full px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
            />
          </label>

          <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 font-bold text-[var(--wasat-text)]">
                <Flame className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
                <span>要強化的有效習慣</span>
              </span>
              <button
                type="button"
                onClick={() => setGoalModalOpen(true)}
                className="text-[11px] font-bold text-[#D97757] dark:text-[#E88D6D] hover:underline"
              >
                + 轉為下月小實驗 / 習慣
              </button>
            </div>
            <input
              type="text"
              value={strengthenHabit}
              onChange={(e) => setStrengthenHabit(e.target.value)}
              placeholder="例如：午飯後散步 15 分鐘、每天第一件事做 1 顆番茄鐘"
              className="w-full px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
            />
          </div>
        </div>

        <label className="block space-y-1">
          <span className="text-[11px] font-bold text-[var(--wasat-text-muted)]">自由備註（選填）</span>
          <textarea
            rows={2}
            value={freeNote}
            onChange={(e) => setFreeNote(e.target.value)}
            placeholder="留給下個月或年底自己的一句提醒…"
            className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)] outline-none focus:border-[#D97757] resize-y"
          />
        </label>

        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-[11px] font-semibold text-[#4F8A6E] dark:text-[#6EB08F]">
            {savedMsg && (
              <span className="flex items-center gap-1">
                <Check className="w-3.5 h-3.5" />
                <span>{savedMsg}</span>
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => void handleSave()}
            disabled={saving}
            className="flex items-center gap-1.5 px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "儲存中…" : "儲存月度修正筆記"}</span>
          </button>
        </div>
      </div>

      {goalModalOpen && (
        <GoalFormModal
          key={`exp-${strengthenHabit}`}
          open={goalModalOpen}
          targetYear={targetYear}
          prefillTitle={strengthenHabit.trim()}
          prefillGoalType="monthly_experiment"
          onClose={() => setGoalModalOpen(false)}
          onSaveCreate={handleCreateExperimentGoal}
          onSaveUpdate={async () => undefined}
        />
      )}
    </WarmInteractiveCard>
  );
};
