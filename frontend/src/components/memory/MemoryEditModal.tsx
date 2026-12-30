import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Check, Trash2, X } from "lucide-react";
import { WarmSelect } from "@/components/common/WarmSelect";

export interface MemoryEditField {
  name: string;
  label: string;
  value: string;
  placeholder?: string;
  type?: "text" | "select";
  options?: { value: string; label: string }[];
  readOnly?: boolean;
  required?: boolean;
}

interface Props {
  open: boolean;
  title: string;
  subtitle?: string;
  fields?: MemoryEditField[];
  contentLabel: string;
  contentValue: string;
  contentPlaceholder?: string;
  contentRequired?: boolean;
  submitLabel?: string;
  busy?: boolean;
  onClose: () => void;
  onSave: (result: { fields: Record<string, string>; content: string }) => Promise<void> | void;
  onDelete?: () => Promise<void> | void;
}

export const MemoryEditModal: React.FC<Props> = ({
  open,
  title,
  subtitle,
  fields = [],
  contentLabel,
  contentValue,
  contentPlaceholder,
  contentRequired = true,
  submitLabel = "儲存",
  busy = false,
  onClose,
  onSave,
  onDelete,
}) => {
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [content, setContent] = useState(contentValue);
  const [submitting, setSubmitting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    if (!open) return;
    const init: Record<string, string> = {};
    for (const f of fields) {
      init[f.name] = f.value;
    }
    setFieldValues(init);
    setContent(contentValue);
    setConfirmDelete(false);
  }, [open, contentValue, fields]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open || typeof document === "undefined") return null;

  const isDisabled =
    busy ||
    submitting ||
    (contentRequired && !content.trim()) ||
    fields.some((f) => f.required && !(fieldValues[f.name] ?? "").trim());

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isDisabled) return;
    setSubmitting(true);
    try {
      await onSave({ fields: fieldValues, content: content.trim() });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteClick = async () => {
    if (!onDelete || busy || submitting) return;
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    setSubmitting(true);
    try {
      await onDelete();
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[75] bg-black/45 backdrop-blur-[2px] flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-lg rounded-2xl bg-[#FFFDF9] dark:bg-[#211E1B] border border-[#E5DDD0] dark:border-[#342F2A] shadow-2xl overflow-hidden"
      >
        <div className="px-5 py-3.5 border-b border-[#EAE1D3] dark:border-[#342F2A] flex items-center justify-between gap-2">
          <div className="min-w-0">
            <h3 className="text-sm font-extrabold text-[var(--wasat-text)] truncate">{title}</h3>
            {subtitle && (
              <p className="text-[11px] text-[var(--wasat-text-muted)] truncate mt-0.5">{subtitle}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="關閉視窗"
            className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {fields.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {fields.map((f) => (
                <div key={f.name}>
                  <label className="block text-[11px] font-bold text-[var(--wasat-text-muted)] mb-1">
                    {f.label}
                  </label>
                  {f.type === "select" ? (
                    <WarmSelect
                      size="sm"
                      ariaLabel={f.label}
                      value={fieldValues[f.name] ?? f.value}
                      disabled={f.readOnly || busy || submitting}
                      options={f.options ?? []}
                      onChange={(val) => setFieldValues((prev) => ({ ...prev, [f.name]: val }))}
                    />
                  ) : (
                    <input
                      type="text"
                      value={fieldValues[f.name] ?? f.value}
                      readOnly={f.readOnly}
                      placeholder={f.placeholder}
                      onChange={(e) => setFieldValues((prev) => ({ ...prev, [f.name]: e.target.value }))}
                      className={`w-full px-3 py-2 text-xs rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] text-[var(--wasat-text)] focus:outline-none focus:border-[#D97757] focus:ring-2 focus:ring-[#D97757]/20 ${
                        f.readOnly
                          ? "bg-[#EFE8DC] dark:bg-[#2B2622] text-[var(--wasat-text-muted)] cursor-not-allowed"
                          : "bg-[#F7F3EB] dark:bg-[#2A2622]"
                      }`}
                    />
                  )}
                </div>
              ))}
            </div>
          )}

          <div>
            <label className="block text-[11px] font-bold text-[var(--wasat-text-muted)] mb-1">
              {contentLabel}
            </label>
            <textarea
              rows={5}
              value={content}
              placeholder={contentPlaceholder}
              onChange={(e) => setContent(e.target.value)}
              className="w-full px-3 py-2 text-xs leading-relaxed rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#F7F3EB] dark:bg-[#2A2622] text-[var(--wasat-text)] placeholder-[var(--wasat-text-muted)] focus:outline-none focus:border-[#D97757] focus:ring-2 focus:ring-[#D97757]/25"
            />
          </div>

          <div className="flex items-center justify-between gap-2 pt-1">
            <div>
              {onDelete && (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={busy || submitting}
                    onClick={() => void handleDeleteClick()}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-colors disabled:opacity-50 ${
                      confirmDelete
                        ? "bg-rose-600 hover:bg-rose-500 text-white shadow-sm"
                        : "text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 border border-rose-200/80 dark:border-rose-900/60"
                    }`}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>{confirmDelete ? "確定刪除？" : "刪除"}</span>
                  </button>
                  {confirmDelete && (
                    <button
                      type="button"
                      disabled={busy || submitting}
                      onClick={() => setConfirmDelete(false)}
                      className="px-2 py-1.5 rounded-xl text-[11px] text-[var(--wasat-text-muted)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28]"
                    >
                      取消
                    </button>
                  )}
                </div>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                disabled={busy || submitting}
                className="px-3.5 py-1.5 rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#F7F3EB] dark:bg-[#2A2622] text-xs font-bold text-[var(--wasat-text)] hover:bg-[#EFE7DB] dark:hover:bg-[#332D28] transition-colors"
              >
                取消
              </button>
              <button
                type="submit"
                disabled={isDisabled}
                className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors"
              >
                <Check className="w-3.5 h-3.5" />
                <span>{submitting || busy ? "儲存中..." : submitLabel}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
