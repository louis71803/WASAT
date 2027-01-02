import React, { useState } from "react";
import { Check, Trash2 } from "lucide-react";

interface GoalFormFooterProps {
  canDelete: boolean;
  hasChildren: boolean;
  saving: boolean;
  onCancel: () => void;
  onDelete: (cascadeChildren: boolean) => Promise<void>;
}

export const GoalFormFooter: React.FC<GoalFormFooterProps> = ({
  canDelete,
  hasChildren,
  saving,
  onCancel,
  onDelete,
}) => {
  const [confirmDel, setConfirmDel] = useState(false);
  const [cascadeDel, setCascadeDel] = useState(false);

  return (
    <div className="flex items-center justify-between px-5 py-3.5 border-t border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/25">
      <div>
        {canDelete &&
          (confirmDel ? (
            <div className="flex items-center gap-2">
              {hasChildren && (
                <label className="flex items-center gap-1 text-[11px]">
                  <input
                    type="checkbox"
                    checked={cascadeDel}
                    onChange={(e) => setCascadeDel(e.target.checked)}
                    className="accent-rose-600"
                  />
                  <span>含子行動</span>
                </label>
              )}
              <button
                type="button"
                disabled={saving}
                onClick={() => void onDelete(cascadeDel)}
                className="px-3 py-1.5 rounded-xl bg-rose-600 text-white font-bold"
              >
                確認刪除
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setConfirmDel(true)}
              className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-rose-600 hover:bg-rose-500/10 font-semibold"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>刪除</span>
            </button>
          ))}
      </div>
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onCancel}
          className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] font-semibold"
        >
          取消
        </button>
        <button
          type="submit"
          disabled={saving}
          className="flex items-center gap-1.5 px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
        >
          <Check className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中…" : "儲存目標"}</span>
        </button>
      </div>
    </div>
  );
};
