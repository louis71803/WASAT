import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Check, X } from "lucide-react";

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
}) => {
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [content, setContent] = useState(contentValue);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    const init: Record<string, string> = {};
    for (const f of fields) {
      init[f.name] = f.value;
    }
    setFieldValues(init);
    setContent(contentValue);
  }, [open, contentValue, fields]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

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

  return createPortal(
    <div
      className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-[1px] flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-lg rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden"
      >
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
          <div className="min-w-0">
            <h3 className="text-sm font-extrabold text-slate-900 dark:text-slate-100 truncate">
              {title}
            </h3>
            {subtitle && (
              <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-0.5">
                {subtitle}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {fields.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {fields.map((f) => (
                <div key={f.name}>
                  <label className="block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1">
                    {f.label}
                  </label>
                  {f.type === "select" ? (
                    <select
                      value={fieldValues[f.name] ?? f.value}
                      disabled={f.readOnly || busy || submitting}
                      onChange={(e) =>
                        setFieldValues((prev) => ({ ...prev, [f.name]: e.target.value }))
                      }
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-slate-100"
                    >
                      {(f.options ?? []).map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type="text"
                      value={fieldValues[f.name] ?? f.value}
                      readOnly={f.readOnly}
                      placeholder={f.placeholder}
                      onChange={(e) =>
                        setFieldValues((prev) => ({ ...prev, [f.name]: e.target.value }))
                      }
                      className={`w-full px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-slate-100 ${
                        f.readOnly
                          ? "bg-slate-100 dark:bg-slate-800/60 text-slate-500 cursor-not-allowed"
                          : "bg-slate-50 dark:bg-slate-800"
                      }`}
                    />
                  )}
                </div>
              ))}
            </div>
          )}

          <div>
            <label className="block text-[11px] font-bold text-slate-600 dark:text-slate-300 mb-1">
              {contentLabel}
            </label>
            <textarea
              rows={5}
              value={content}
              placeholder={contentPlaceholder}
              onChange={(e) => setContent(e.target.value)}
              className="w-full px-3 py-2 text-xs leading-relaxed rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              disabled={busy || submitting}
              className="px-3.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              取消
            </button>
            <button
              type="submit"
              disabled={isDisabled}
              className="px-4 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
            >
              <Check className="w-3.5 h-3.5" />
              <span>{submitting || busy ? "儲存中..." : submitLabel}</span>
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
