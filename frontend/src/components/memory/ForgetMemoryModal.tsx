import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Eraser, Search, ShieldAlert, X } from "lucide-react";
import {
  forgetMemoryApi,
  type ForgetExecuteResponse,
  type ForgetPlanResponse,
} from "@/api/forgetMemory";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  onCompleted: () => Promise<void>;
}

export const ForgetMemoryModal: React.FC<Props> = ({ isOpen, onClose, onCompleted }) => {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [topic, setTopic] = useState("");
  const [keywordsText, setKeywordsText] = useState("");
  const [plan, setPlan] = useState<ForgetPlanResponse | null>(null);
  const [confirmedCheck, setConfirmedCheck] = useState(false);
  const [result, setResult] = useState<ForgetExecuteResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!isOpen) return null;

  const resetAndClose = () => {
    setStep(1);
    setTopic("");
    setKeywordsText("");
    setPlan(null);
    setConfirmedCheck(false);
    setResult(null);
    setErrorMsg(null);
    onClose();
  };

  const handlePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const keywords = keywordsText
        .split(/[,，、\n]+/)
        .map((k) => k.trim())
        .filter(Boolean);
      const res = await forgetMemoryApi.plan(topic.trim(), keywords);
      setPlan(res);
      setConfirmedCheck(false);
      setStep(2);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : "唯讀盤點失敗");
    } finally {
      setLoading(false);
    }
  };

  const handleExecute = async () => {
    if (!plan || !confirmedCheck) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const execRes = await forgetMemoryApi.execute(plan.plan_token, true);
      setResult(execRes);
      setStep(3);
      await onCompleted();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : "執行安全遺忘失敗");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 shadow-2xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2 font-bold text-slate-800 dark:text-slate-100 text-sm">
            <Eraser className="w-4 h-4 text-rose-500" />
            <span>安全遺忘精靈（步驟 {step} / 3）</span>
          </div>
          <button type="button" onClick={resetAndClose} className="p-1 text-slate-400 hover:text-slate-600">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 text-xs">
          {errorMsg && (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300">
              {errorMsg}
            </div>
          )}

          {step === 1 && (
            <form onSubmit={handlePlan} className="space-y-3">
              <p className="text-slate-500 dark:text-slate-400 leading-relaxed">
                第一步為<strong>純唯讀盤點</strong>，不會刪除任何資料。系統會掃描受影響的記憶範圍並告知不可逆影響與清不掉的地方。
              </p>
              <div className="space-y-1">
                <label className="font-semibold text-slate-700 dark:text-slate-200">想遺忘的話題或人物名稱</label>
                <input
                  type="text"
                  required
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="例如：某個人名、某段經歷或特定專案代號"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                />
              </div>
              <div className="space-y-1">
                <label className="font-semibold text-slate-700 dark:text-slate-200">補充相關關鍵字（選填，以逗號分隔）</label>
                <input
                  type="text"
                  value={keywordsText}
                  onChange={(e) => setKeywordsText(e.target.value)}
                  placeholder="例如：別名1, 別名2"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={resetAndClose} className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
                  取消
                </button>
                <button
                  type="submit"
                  disabled={loading || !topic.trim()}
                  className="px-4 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Search className="w-3.5 h-3.5" />
                  <span>{loading ? "盤點中..." : "🔍 唯讀盤點影響範圍"}</span>
                </button>
              </div>
            </form>
          )}

          {step === 2 && plan && (
            <div className="space-y-3">
              <div className="grid grid-cols-5 gap-2 text-center">
                {[
                  { label: "L1 事實", val: plan.counts.facts },
                  { label: "人物檔案", val: plan.counts.people },
                  { label: "相處策略", val: plan.counts.policies },
                  { label: "向量索引", val: plan.counts.embeddings },
                  { label: "近況簡報", val: plan.counts.briefs },
                ].map((c) => (
                  <div key={c.label} className="p-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
                    <div className="text-base font-black text-slate-800 dark:text-slate-100">{c.val}</div>
                    <div className="text-[10px] text-slate-500">{c.label}</div>
                  </div>
                ))}
              </div>

              <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 space-y-1">
                <div className="font-bold flex items-center gap-1.5">
                  <ShieldAlert className="w-4 h-4 shrink-0" />
                  <span>不可逆操作警告</span>
                </div>
                <p className="leading-relaxed">{plan.irreversible_notice}</p>
                <p className="text-[11px] opacity-90">{plan.writeback_tasks_notice}</p>
              </div>

              <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300 space-y-1">
                <div className="font-bold flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  <span>清不掉的地方與防寫回墓碑</span>
                </div>
                <p className="leading-relaxed">{plan.cannot_clean_notice}</p>
                <p className="font-semibold">
                  命中歷史主對話：{plan.counts.uncleanable_messages} 筆 ｜ 命中手寫日記：{plan.counts.uncleanable_diaries} 筆
                </p>
              </div>

              <label className="flex items-start gap-2 p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={confirmedCheck}
                  onChange={(e) => setConfirmedCheck(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-rose-600 focus:ring-rose-500"
                />
                <span className="font-semibold text-slate-700 dark:text-slate-200 leading-snug">
                  我已了解上述範圍與不可逆影響，確認永久遺忘
                </span>
              </label>

              <div className="flex justify-between pt-1">
                <button type="button" onClick={() => setStep(1)} className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
                  返回修改
                </button>
                <button
                  type="button"
                  disabled={!confirmedCheck || loading}
                  onClick={handleExecute}
                  className="px-4 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-bold disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {loading ? "鎖定清理中..." : "確認執行遺忘"}
                </button>
              </div>
            </div>
          )}

          {step === 3 && result && (
            <div className="space-y-4">
              <div
                className={`p-4 rounded-xl border space-y-2 ${
                  result.cleaned_verified
                    ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200"
                    : "bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200"
                }`}
              >
                <div className="font-bold text-sm flex items-center gap-1.5">
                  {result.cleaned_verified ? (
                    <>
                      <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                      <span>✅ 已撤銷事實鏈並驗證檢索刷新完成</span>
                    </>
                  ) : (
                    <>
                      <AlertTriangle className="w-4 h-4 text-amber-600" />
                      <span>⚠️ 部分項目尚未清理乾淨</span>
                    </>
                  )}
                </div>
                <p className="leading-relaxed">{result.message}</p>
                <p className="text-[11px] opacity-85">
                  已刪除：事實 {result.deleted_counts.facts} / 人物 {result.deleted_counts.people} / 策略{" "}
                  {result.deleted_counts.policies} / 向量 {result.deleted_counts.embeddings} / 簡報{" "}
                  {result.deleted_counts.briefs}
                </p>
              </div>
              <div className="flex justify-end">
                <button type="button" onClick={resetAndClose} className="px-4 py-1.5 rounded-xl bg-indigo-600 text-white font-bold">
                  完成並關閉
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
