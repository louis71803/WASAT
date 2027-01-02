import React, { useState } from "react";
import { createPortal } from "react-dom";
import { Sparkles, Target, X } from "lucide-react";
import {
  annualReviewApi,
  type GoalBatchTreeCreate,
  type GoalCoachChildSuggestion,
  type GoalCoachParentSuggestion,
  type GoalCoachResponse,
  type GoalMissReason,
  type GoalNature,
  type GoalStatus,
  type GoalType,
  type LifeDomain,
  type ReviewGoalCreate,
  type ReviewGoalResponse,
  type ReviewGoalUpdate,
} from "@/api/annualReview";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmSelect } from "@/components/common/WarmSelect";
import { GoalCoachPanel } from "@/components/reports/GoalCoachPanel";
import { GoalFormFooter } from "@/components/reports/GoalFormFooter";
import { GoalNatureProgressFields } from "@/components/reports/GoalNatureProgressFields";
import {
  GOAL_MISS_REASON_OPTIONS,
  GOAL_STATUS_OPTIONS,
  GOAL_TYPE_OPTIONS,
  computeCheckInDate,
} from "@/components/reports/goalFormOptions";

interface GoalFormModalProps {
  open: boolean;
  targetYear: number;
  initial?: ReviewGoalResponse | null;
  presetParentId?: number | null;
  parentOptions?: ReviewGoalResponse[];
  prefillTitle?: string;
  prefillGoalType?: GoalType;
  personaId?: number | null;
  onClose: () => void;
  onSaveCreate: (payload: ReviewGoalCreate) => Promise<void>;
  onSaveTree?: (payload: GoalBatchTreeCreate) => Promise<void>;
  onSaveUpdate: (goalId: number, payload: ReviewGoalUpdate) => Promise<void>;
  onDelete?: (goalId: number, cascadeChildren: boolean) => Promise<void>;
}

export const GoalFormModal: React.FC<GoalFormModalProps> = ({
  open, targetYear, initial, presetParentId = null, parentOptions = [],
  prefillTitle = "", prefillGoalType = "annual_goal", personaId = null,
  onClose, onSaveCreate, onSaveTree, onSaveUpdate, onDelete,
}) => {
  const [title, setTitle] = useState(initial?.title ?? prefillTitle);
  const [goalType, setGoalType] = useState<GoalType>(initial?.goal_type ?? prefillGoalType);
  const [lifeDomain, setLifeDomain] = useState<LifeDomain>(initial?.life_domain ?? "self_growth");
  const [goalNature, setGoalNature] = useState<GoalNature>(initial?.goal_nature ?? "milestone");
  const [parentGoalId, setParentGoalId] = useState<string>(
    initial?.parent_goal_id ? String(initial.parent_goal_id) : presetParentId ? String(presetParentId) : ""
  );
  const [progressCurrent, setProgressCurrent] = useState(initial?.progress_current ?? 0);
  const [progressTarget, setProgressTarget] = useState(initial?.progress_target ?? 1);
  const [whyNote, setWhyNote] = useState(initial?.why_note ?? "");
  const [checkInDate, setCheckInDate] = useState(initial?.check_in_date ?? "");
  const [status, setStatus] = useState<GoalStatus>(initial?.status ?? "active");
  const [missReason, setMissReason] = useState<string>(initial?.miss_reason ?? "");
  const [reflectionNote, setReflectionNote] = useState(initial?.reflection_note ?? "");
  const [saving, setSaving] = useState(false);
  const [coaching, setCoaching] = useState(false);
  const [coachResult, setCoachResult] = useState<GoalCoachResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;
  const hasChildren = (initial?.children?.length ?? 0) > 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) { setError("請輸入目標標題"); return; }
    setSaving(true);
    setError(null);
    const common = {
      title: title.trim(), parent_goal_id: parentGoalId ? Number(parentGoalId) : null,
      life_domain: lifeDomain, goal_type: goalType, goal_nature: goalNature,
      why_note: whyNote.trim(), check_in_date: checkInDate || null, status,
      miss_reason: missReason ? (missReason as GoalMissReason) : null,
      reflection_note: reflectionNote.trim(),
      progress_current: progressCurrent, progress_target: progressTarget,
    };
    try {
      if (initial) await onSaveUpdate(initial.id, common);
      else await onSaveCreate({ target_year: targetYear, ...common });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "儲存目標失敗");
    } finally {
      setSaving(false);
    }
  };

  const handleCoach = async () => {
    if (!title.trim() || coaching) return;
    setCoaching(true);
    setError(null);
    try {
      setCoachResult(await annualReviewApi.coachGoal({
        target_year: targetYear, title: title.trim(), life_domain: lifeDomain,
        goal_type: goalType, why_note: whyNote.trim(), persona_id: personaId,
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "夥伴拆解暫時失敗，請稍後再試");
    } finally {
      setCoaching(false);
    }
  };

  const handleSaveCoachTree = async (parent: GoalCoachParentSuggestion, children: GoalCoachChildSuggestion[]) => {
    if (!onSaveTree) return;
    await onSaveTree({
      target_year: targetYear, title: parent.title, life_domain: parent.life_domain,
      goal_nature: parent.goal_nature, goal_type: "annual_goal", why_note: parent.why_note,
      check_in_date: checkInDate || null,
      children: children.map((c) => ({
        title: c.title, goal_nature: c.goal_nature, goal_type: c.goal_type,
        why_note: c.why_note, progress_target: c.progress_target,
        check_in_date: computeCheckInDate(c.suggested_check_in_days),
      })),
    });
    onClose();
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4"
      role="dialog" aria-modal="true"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <form
        onSubmit={(e) => void handleSubmit(e)}
        className="w-full max-w-lg rounded-3xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] shadow-2xl overflow-hidden text-xs"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-dashed border-[var(--wasat-border)]">
          <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
            <Target className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>
              {initial ? `編輯 ${initial.target_year} 目標` : parentGoalId ? `新增 ${targetYear} 子行動` : `新增 ${targetYear} 年度目標`}
            </span>
          </div>
          <button type="button" onClick={onClose} className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]" aria-label="關閉">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-3 max-h-[74vh] overflow-y-auto">
          <label className="block space-y-1">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">目標或子行動標題</span>
            <input
              type="text" value={title} onChange={(e) => setTitle(e.target.value)}
              placeholder="例如：斬獲理想職位 / 每週重訓三次 / 體驗 3 次手作課"
              className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
            />
          </label>

          <label className="block space-y-1">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">初衷與備註（選填）</span>
            <textarea
              rows={2} value={whyNote} onChange={(e) => setWhyNote(e.target.value)}
              placeholder="寫下初衷，月度與週回顧都會對照這份提醒"
              className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757] resize-none"
            />
          </label>

          {!parentGoalId && (
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] text-[var(--wasat-text-muted)]">想拆成 1 母目標 ＋ 1–3 個子行動？</span>
              <button
                type="button" disabled={!title.trim() || coaching} onClick={() => void handleCoach()}
                className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#D97757]/45 bg-[var(--wasat-accent-soft)]/70 hover:bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] font-bold transition disabled:opacity-45"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>{coaching ? "夥伴拆解中…" : "✨ 夥伴建議母子結構"}</span>
              </button>
            </div>
          )}

          {coachResult && (
            <GoalCoachPanel
              result={coachResult} currentTitle={title} currentWhyNote={whyNote}
              canSaveTree={!initial && Boolean(onSaveTree)}
              onApplyRefined={(p) => { setTitle(p.title); setWhyNote(p.why_note); setLifeDomain(p.life_domain); setGoalNature(p.goal_nature); }}
              onSaveCoachTree={handleSaveCoachTree}
            />
          )}

          <GoalNatureProgressFields
            lifeDomain={lifeDomain} goalNature={goalNature} parentGoalId={parentGoalId}
            progressCurrent={progressCurrent} progressTarget={progressTarget}
            parentOptions={parentOptions} selfGoalId={initial?.id ?? null} hasChildren={hasChildren}
            onChangeLifeDomain={setLifeDomain} onChangeGoalNature={setGoalNature}
            onChangeParentGoalId={setParentGoalId} onChangeProgressCurrent={setProgressCurrent}
            onChangeProgressTarget={setProgressTarget}
          />

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">類型</span>
              <WarmSelect value={goalType} options={GOAL_TYPE_OPTIONS} onChange={(v) => setGoalType(v as GoalType)} className="w-full" />
            </div>
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">回看日</span>
              <WarmDatePicker value={checkInDate} onChange={setCheckInDate} placeholder="選擇回看日" className="w-full" />
            </div>
            <div className="space-y-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">狀態</span>
              <WarmSelect value={status} options={GOAL_STATUS_OPTIONS} onChange={(v) => setStatus(v as GoalStatus)} className="w-full" />
            </div>
          </div>

          {initial && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">系統歸因標籤</span>
                <WarmSelect value={missReason} options={GOAL_MISS_REASON_OPTIONS} onChange={setMissReason} className="w-full" />
              </div>
              <label className="block space-y-1">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">修正備註</span>
                <input
                  type="text" value={reflectionNote} onChange={(e) => setReflectionNote(e.target.value)}
                  className="w-full px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
                />
              </label>
            </div>
          )}
          {error && <div className="text-[11px] font-semibold text-rose-600 dark:text-rose-400">{error}</div>}
        </div>

        <GoalFormFooter
          canDelete={Boolean(initial && onDelete)} hasChildren={hasChildren} saving={saving}
          onCancel={onClose}
          onDelete={async (cascade) => {
            if (!initial || !onDelete) return;
            setSaving(true);
            try { await onDelete(initial.id, cascade); onClose(); } finally { setSaving(false); }
          }}
        />
      </form>
    </div>,
    document.body
  );
};
