import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, RefreshCw, Sparkles } from "lucide-react";
import { agentApi, type PersonaResponse } from "@/api/agent";
import {
  weeklyReviewApi,
  type WeeklyReviewOut,
  type WeeklyTriageActionItem,
} from "@/api/weeklyReview";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { WeeklyGoalCheckinCard } from "@/components/reports/weekly/WeeklyGoalCheckinCard";
import { WeeklyHighlightsSection } from "@/components/reports/weekly/WeeklyHighlightsSection";
import { WeeklyNextPreviewCard } from "@/components/reports/weekly/WeeklyNextPreviewCard";
import { WeeklyTriageList } from "@/components/reports/weekly/WeeklyTriageList";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

function shiftIsoWeek(startDateStr: string, deltaWeeks: number): string {
  const dt = new Date(`${startDateStr}T12:00:00Z`);
  dt.setUTCDate(dt.getUTCDate() + deltaWeeks * 7);
  // ISO week calculation
  const target = new Date(Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), dt.getUTCDate()));
  const dayNr = (target.getUTCDay() + 6) % 7;
  target.setUTCDate(target.getUTCDate() - dayNr + 3);
  const firstThursday = new Date(Date.UTC(target.getUTCFullYear(), 0, 4));
  const diffDays = (target.getTime() - firstThursday.getTime()) / 86400000;
  const weekNo = 1 + Math.round((diffDays - 3 + ((firstThursday.getUTCDay() + 6) % 7)) / 7);
  return `${target.getUTCFullYear()}-W${String(weekNo).padStart(2, "0")}`;
}

interface WeeklyReviewViewProps {
  onOpenAgentChat?: () => void;
  onOpenGoalsDashboard?: () => void;
}

export const WeeklyReviewView: React.FC<WeeklyReviewViewProps> = ({
  onOpenAgentChat,
  onOpenGoalsDashboard,
}) => {
  const [review, setReview] = useState<WeeklyReviewOut | null>(null);
  const [personas, setPersonas] = useState<PersonaResponse[]>([]);
  const [selectedPersonaId, setSelectedPersonaId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [triageBusy, setTriageBusy] = useState(false);
  const [goalBusyIdx, setGoalBusyIdx] = useState<number | null>(null);
  const [savingReflection, setSavingReflection] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const setPendingChatDraft = useAppStore((s) => s.setPendingChatDraft);

  const loadWeek = useCallback(async (weekId?: string) => {
    setLoading(true);
    setFeedback(null);
    try {
      const data = weekId
        ? await weeklyReviewApi.getWeek(weekId)
        : await weeklyReviewApi.getCurrent();
      setReview(data);
      if (data.persona_id) setSelectedPersonaId(String(data.persona_id));
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "讀取週回顧失敗");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWeek();
    void agentApi
      .getPersonas()
      .then((list) => {
        setPersonas(list);
        const active = list.find((p) => p.is_active) ?? list[0];
        if (active) setSelectedPersonaId((prev) => prev || String(active.id));
      })
      .catch(() => null);
  }, [loadWeek]);

  const personaOptions: WarmSelectOption[] = useMemo(
    () =>
      personas.map((p) => ({
        value: String(p.id),
        label: p.is_active ? `${p.name}（目前啟用）` : p.name,
      })),
    [personas]
  );

  const handleGenerate = async () => {
    if (!review || generating) return;
    setGenerating(true);
    setFeedback(null);
    try {
      const pid = selectedPersonaId ? Number(selectedPersonaId) : null;
      const updated = await weeklyReviewApi.generate(review.week_id, pid);
      setReview(updated);
      setFeedback(`已重新整理 ${updated.week_id} 週回顧草稿（完整保留你的手寫小記）！`);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "生成週回顧失敗");
    } finally {
      setGenerating(false);
    }
  };

  const handleApplyTriage = async (actions: WeeklyTriageActionItem[]) => {
    if (!review) return;
    setTriageBusy(true);
    setFeedback(null);
    try {
      const res = await weeklyReviewApi.applyTriage(review.week_id, actions);
      setReview(res.review);
      setFeedback(`已套用 ${res.applied_count} 項待辦大掃除決定，行程與通知紅點皆已同步更新！`);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "套用待辦操作失敗");
    } finally {
      setTriageBusy(false);
    }
  };

  const handleApplyGoalProposal = async (idx: number, decision: "approved" | "dismissed") => {
    if (!review) return;
    setGoalBusyIdx(idx);
    setFeedback(null);
    try {
      const updated = await weeklyReviewApi.applyGoalProposal(review.week_id, {
        proposal_index: idx,
        decision,
      });
      setReview(updated);
      if (decision === "approved") {
        const title = review.goal_proposals[idx]?.goal_title ?? "年度目標";
        useAvatarStore.getState().triggerLifeEvent("goal", { title });
        setFeedback(`已核准「${title}」微調並將慢想對照依據寫入目標歷程！`);
      }
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "套用目標提案失敗");
    } finally {
      setGoalBusyIdx(null);
    }
  };

  const handleSaveReflection = async (text: string, createTodo: boolean) => {
    if (!review) return;
    setSavingReflection(true);
    try {
      const updated = await weeklyReviewApi.saveReflection(review.week_id, {
        user_reflection: text,
        create_next_week_todo: createTodo,
      });
      setReview(updated);
    } finally {
      setSavingReflection(false);
    }
  };

  const handleDiscussInChat = () => {
    if (!review) return;
    const totalDone = review.stats.completed_schedules + review.stats.completed_todos;
    const pendingTriage = review.triage_proposals.filter((p) => !p.applied_action).length;
    const draftLines = [
      `我剛看完 ${review.week_id}（${review.start_date} ～ ${review.end_date}）的週回顧，想跟你聊聊這週的節奏：`,
      `- 本週完成 ${totalDone} 項任務、專注 ${(review.stats.pomodoro_minutes / 60).toFixed(1)} 小時、留下 ${review.stats.habit_entry_highlights.length} 筆習慣筆記`,
      pendingTriage > 0 ? `- 還有 ${pendingTriage} 件停滯待辦在想要怎麼取捨` : "- 過期待辦已清空！",
      review.user_reflection ? `- 下週最想推進：${review.user_reflection}` : "",
      "幫我一起對照今年目標與慢想初衷，調整下週最順手的節奏吧！",
    ].filter(Boolean);
    setPendingChatDraft(draftLines.join("\n"));
    onOpenAgentChat?.();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 px-1">
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <button
            type="button"
            disabled={!review || loading}
            onClick={() => review && void loadWeek(shiftIsoWeek(review.start_date, -1))}
            className="p-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] disabled:opacity-40"
            title="上一週"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <div className="px-3 py-1.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] font-extrabold text-[var(--wasat-text)]">
            {review ? `${review.week_id}（${review.start_date} ～ ${review.end_date}）` : "載入中…"}
          </div>
          <button
            type="button"
            disabled={!review || loading}
            onClick={() => review && void loadWeek(shiftIsoWeek(review.start_date, 1))}
            className="p-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] disabled:opacity-40"
            title="下一週"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => void loadWeek()}
            className="px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/60 hover:text-[#D97757] font-bold"
          >
            回到本週
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {personaOptions.length > 0 && (
            <WarmSelect
              value={selectedPersonaId}
              options={personaOptions}
              onChange={setSelectedPersonaId}
              className="w-44"
            />
          )}
          <button
            type="button"
            disabled={!review || generating}
            onClick={() => void handleGenerate()}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
          >
            {generating ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            <span>{generating ? "整理草稿中…" : "✨ 重新整理本週草稿"}</span>
          </button>
        </div>
      </div>

      {feedback && (
        <div className="p-2.5 rounded-xl bg-[var(--wasat-accent-soft)] border border-[#D97757]/25 text-[#C46344] dark:text-[#E88D6D] text-xs font-semibold">
          {feedback}
        </div>
      )}

      {loading && !review ? (
        <div className="p-10 text-center text-xs text-[var(--wasat-text-muted)]">載入本週回顧中…</div>
      ) : review ? (
        <div className="space-y-4">
          <WeeklyTriageList
            proposals={review.triage_proposals}
            busy={triageBusy}
            onApply={handleApplyTriage}
          />
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
            <div className="lg:col-span-2 space-y-4">
              <WeeklyHighlightsSection
                stats={review.stats}
                initialReflection={review.user_reflection}
                savingReflection={savingReflection}
                onSaveReflection={handleSaveReflection}
              />
              <WeeklyGoalCheckinCard
                activeGoalsTree={review.stats.active_goals_tree}
                proposals={review.goal_proposals}
                busyIndex={goalBusyIdx}
                onApplyProposal={handleApplyGoalProposal}
                onOpenGoalsDashboard={onOpenGoalsDashboard}
              />
            </div>
            <WeeklyNextPreviewCard
              weekId={review.week_id}
              personaName={review.persona_name}
              nextWeekItems={review.next_week_preview}
              companionSummary={review.companion_summary}
              onDiscussInChat={handleDiscussInChat}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
};
