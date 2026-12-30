import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown, Search } from "lucide-react";

export interface WarmSelectOption {
  value: string;
  label: string;
  group?: string;
  disabled?: boolean;
  description?: string;
}

export interface WarmSelectProps {
  value: string;
  options: WarmSelectOption[];
  onChange: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  size?: "sm" | "md";
  searchable?: boolean;
  ariaLabel?: string;
}

interface MenuPos {
  left: number;
  minWidth: number;
  top?: number;
  bottom?: number;
}

export const WarmSelect: React.FC<WarmSelectProps> = ({
  value,
  options,
  onChange,
  placeholder = "請選擇…",
  disabled = false,
  className = "",
  size = "sm",
  searchable,
  ariaLabel,
}) => {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [highlightIdx, setHighlightIdx] = useState(-1);
  const [pos, setPos] = useState<MenuPos | null>(null);

  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const searchRef = useRef<HTMLInputElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);

  const showSearch = searchable === true || (searchable !== false && options.length >= 12);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter(
      (o) =>
        o.label.toLowerCase().includes(q) ||
        o.value.toLowerCase().includes(q) ||
        (o.description?.toLowerCase().includes(q) ?? false) ||
        (o.group?.toLowerCase().includes(q) ?? false)
    );
  }, [options, query]);

  const selectedOpt = useMemo(
    () => options.find((o) => o.value === value) ?? null,
    [options, value]
  );

  const computePos = useCallback((): MenuPos | null => {
    const el = triggerRef.current;
    if (!el) return null;
    const rect = el.getBoundingClientRect();
    const minWidth = Math.max(rect.width, 160);
    const estHeight = showSearch ? 284 : 244;
    const spaceBelow = window.innerHeight - rect.bottom;
    const flipUp = spaceBelow < estHeight && rect.top > spaceBelow;
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - minWidth - 8));
    return flipUp
      ? { left, minWidth, bottom: window.innerHeight - rect.top + 6 }
      : { left, minWidth, top: rect.bottom + 6 };
  }, [showSearch]);

  const openMenu = () => {
    if (disabled) return;
    setPos(computePos());
    setQuery("");
    const curIdx = options.findIndex((o) => o.value === value && !o.disabled);
    setHighlightIdx(curIdx >= 0 ? curIdx : options.findIndex((o) => !o.disabled));
    setOpen(true);
  };

  const closeMenu = () => { setOpen(false); setQuery(""); };

  const pickOption = (opt: WarmSelectOption) => {
    if (opt.disabled) return;
    onChange(opt.value);
    closeMenu();
    triggerRef.current?.focus();
  };

  useEffect(() => {
    if (!open) return;
    if (showSearch) window.requestAnimationFrame(() => searchRef.current?.focus());
    const onPointerDown = (e: PointerEvent) => {
      const t = e.target as Node | null;
      if (!t || triggerRef.current?.contains(t) || menuRef.current?.contains(t)) return;
      closeMenu();
    };
    const onScroll = (e: Event) => {
      if (menuRef.current && e.target instanceof Node && menuRef.current.contains(e.target)) return;
      closeMenu();
    };
    const onResize = () => setPos(computePos());
    window.addEventListener("pointerdown", onPointerDown, true);
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("pointerdown", onPointerDown, true);
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onResize);
    };
  }, [open, showSearch, computePos]);

  const moveHighlight = (dir: 1 | -1) => {
    if (filtered.length === 0) return;
    let idx = highlightIdx;
    for (let step = 0; step < filtered.length; step++) {
      idx = (idx + dir + filtered.length) % filtered.length;
      if (!filtered[idx].disabled) {
        setHighlightIdx(idx);
        listRef.current?.querySelector<HTMLElement>(`[data-opt-idx="${idx}"]`)?.scrollIntoView({ block: "nearest" });
        return;
      }
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!open) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); openMenu(); }
      return;
    }
    if (e.key === "Escape") { e.preventDefault(); closeMenu(); triggerRef.current?.focus(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); moveHighlight(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); moveHighlight(-1); }
    else if (e.key === "Enter") {
      e.preventDefault();
      const active = filtered[highlightIdx];
      if (active && !active.disabled) pickOption(active);
    }
  };

  const sizeCls = size === "md" ? "px-3 py-1.5 text-sm" : "px-2.5 py-1.5 text-xs";
  const widthCls = /(?:^|\s)(?:!?)w-/.test(className) ? "" : "w-full";

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        role="combobox"
        aria-label={ariaLabel}
        aria-expanded={open}
        aria-haspopup="listbox"
        disabled={disabled}
        onClick={() => (open ? closeMenu() : openMenu())}
        onKeyDown={handleKeyDown}
        className={`${widthCls} inline-flex items-center justify-between gap-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#F7F3EB]/85 hover:bg-[#F3EDE2] dark:bg-[#2A2622]/90 dark:hover:bg-[#322D28] text-[var(--wasat-text)] transition-all focus:outline-none focus:ring-2 focus:ring-[#D97757]/25 focus:border-[#D97757]/60 disabled:opacity-50 disabled:cursor-not-allowed ${
          open ? "ring-2 ring-[#D97757]/25 border-[#D97757]/60" : ""
        } ${sizeCls} ${className}`}
      >
        <span className={`truncate pr-1 text-left flex-1 ${selectedOpt ? "" : "text-[var(--wasat-text-muted)]"}`}>
          {selectedOpt ? selectedOpt.label : placeholder}
        </span>
        <ChevronDown className={`w-3.5 h-3.5 shrink-0 text-[var(--wasat-text-muted)] transition-transform duration-150 ${open ? "rotate-180 text-[#D97757] dark:text-[#E88D6D]" : ""}`} />
      </button>

      {open && pos && createPortal(
        <div
          ref={menuRef}
          role="listbox"
          onKeyDown={handleKeyDown}
          style={{ left: pos.left, minWidth: pos.minWidth, maxWidth: "min(360px, calc(100vw - 16px))", top: pos.top, bottom: pos.bottom }}
          className="fixed z-[70] rounded-2xl bg-[#FFFDF9]/95 dark:bg-[#231F1C]/95 backdrop-blur-md border border-[#DFD4C4] dark:border-[#3A342E] shadow-[0_12px_32px_-8px_rgba(44,38,33,0.18)] dark:shadow-[0_14px_34px_-8px_rgba(0,0,0,0.55)] wasat-select-in overflow-hidden"
        >
          {showSearch && (
            <div className="p-1.5 border-b border-[var(--wasat-border)]">
              <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-[var(--wasat-surface-muted)]">
                <Search className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
                <input
                  ref={searchRef}
                  type="text"
                  value={query}
                  onChange={(e) => { setQuery(e.target.value); setHighlightIdx(0); }}
                  placeholder="篩選選項…"
                  className="w-full bg-transparent text-xs text-[var(--wasat-text)] placeholder:text-[var(--wasat-text-muted)] focus:outline-none"
                />
              </div>
            </div>
          )}
          <div ref={listRef} className="max-h-60 overflow-y-auto p-1.5 space-y-0.5">
            {filtered.length === 0 ? (
              <div className="py-4 text-center text-xs text-[var(--wasat-text-muted)]">無符合項目</div>
            ) : (
              filtered.map((opt, idx) => {
                const isSelected = opt.value === value;
                const isHighlighted = idx === highlightIdx;
                const showGroup = opt.group && (idx === 0 || filtered[idx - 1].group !== opt.group);
                return (
                  <React.Fragment key={`${opt.value}-${idx}`}>
                    {showGroup && (
                      <div className="px-2.5 pt-2 pb-1 text-[10px] font-bold tracking-wider uppercase text-[var(--wasat-text-muted)]">
                        {opt.group}
                      </div>
                    )}
                    <button
                      type="button"
                      role="option"
                      data-opt-idx={idx}
                      aria-selected={isSelected}
                      disabled={opt.disabled}
                      onMouseEnter={() => !opt.disabled && setHighlightIdx(idx)}
                      onClick={() => pickOption(opt)}
                      className={`w-full flex items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs transition-colors disabled:opacity-45 disabled:cursor-not-allowed ${
                        isSelected
                          ? "bg-[#D97757]/15 dark:bg-[#E88D6D]/20 text-[#C46344] dark:text-[#E88D6D] font-bold"
                          : isHighlighted
                          ? "bg-[#D97757]/10 text-[var(--wasat-text)]"
                          : "text-[var(--wasat-text)] hover:bg-[#D97757]/10"
                      }`}
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block truncate">{opt.label}</span>
                        {opt.description && (
                          <span className="block text-[10px] text-[var(--wasat-text-muted)] truncate">{opt.description}</span>
                        )}
                      </span>
                      {isSelected && <Check className="w-3.5 h-3.5 shrink-0" />}
                    </button>
                  </React.Fragment>
                );
              })
            )}
          </div>
        </div>,
        document.body
      )}
    </>
  );
};
