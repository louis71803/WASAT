import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { BookOpen, Loader2, X } from "lucide-react";
import { loadGuideDoc, type GuideLang, type GuideSlug } from "@/api/guides";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";

interface Props {
  open: boolean;
  slug: GuideSlug;
  title: string;
  onClose: () => void;
}

const LANG_OPTIONS: ReadonlyArray<{ value: GuideLang; label: string }> = [
  { value: "zh-TW", label: "繁體中文" },
  { value: "en", label: "English" },
];

export const GuideDocModal: React.FC<Props> = ({ open, slug, title, onClose }) => {
  const [lang, setLang] = useState<GuideLang>("zh-TW");
  const [content, setContent] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    loadGuideDoc(slug, lang)
      .then((md) => {
        if (!cancelled) setContent(md);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : String(err));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, slug, lang]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open || typeof document === "undefined") return null;

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onClose}
      className="fixed inset-0 z-[78] flex items-center justify-center bg-black/50 backdrop-blur-sm p-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-2xl max-h-[82vh] flex flex-col rounded-2xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] shadow-2xl overflow-hidden text-[var(--wasat-text)]"
      >
        <div className="px-5 py-3.5 border-b border-[var(--wasat-border)] flex items-center justify-between gap-3 bg-[var(--wasat-surface-muted)]/60">
          <div className="flex items-center gap-2 min-w-0">
            <BookOpen className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
            <h3 className="text-sm font-extrabold truncate">{title}</h3>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <div
              role="group"
              aria-label="切換教學語言"
              className="inline-flex items-center p-0.5 rounded-full bg-[var(--wasat-surface)] border border-[var(--wasat-border)]"
            >
              {LANG_OPTIONS.map((opt) => {
                const active = lang === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setLang(opt.value)}
                    className={`px-2.5 py-1 rounded-full text-[11px] font-bold transition-colors ${
                      active
                        ? "bg-[#D97757] dark:bg-[#E88D6D] text-white shadow-sm"
                        : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>

            <button
              type="button"
              onClick={onClose}
              aria-label="關閉教學視窗"
              className="p-1.5 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface)] transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          {loading ? (
            <div className="py-12 flex items-center justify-center gap-2 text-xs text-[var(--wasat-text-muted)]">
              <Loader2 className="w-4 h-4 animate-spin text-[#D97757]" />
              <span>{lang === "en" ? "Loading guide..." : "載入完整設定教學中..."}</span>
            </div>
          ) : error ? (
            <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-xs">
              {error}
            </div>
          ) : (
            <SimpleMarkdown
              content={content}
              imageBasePath="/assets/guides/images/"
              className="space-y-1.5 text-xs text-[var(--wasat-text)]"
            />
          )}
        </div>

        <div className="px-5 py-3 border-t border-[var(--wasat-border)] flex justify-end bg-[var(--wasat-surface-muted)]/40">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold transition-colors"
          >
            {lang === "en" ? "Close" : "關閉"}
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
};
