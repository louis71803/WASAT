import React, { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { Archive, ArchiveRestore, Pencil, Pin, PinOff, Trash2 } from "lucide-react";

interface ConversationItemMenuProps {
  x: number;
  y: number;
  isPinned: boolean;
  isArchived: boolean;
  onTogglePin: () => void;
  onStartRename: () => void;
  onToggleArchive: () => void;
  onDelete: () => void;
  onClose: () => void;
}

const MENU_WIDTH = 160;
const MENU_HEIGHT = 156;
const PAD = 10;

export const ConversationItemMenu: React.FC<ConversationItemMenuProps> = ({
  x, y, isPinned, isArchived, onTogglePin, onStartRename, onToggleArchive, onDelete, onClose,
}) => {
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onPointerDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) onClose();
    };
    const onKeyDown = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("scroll", onClose, true);
    window.addEventListener("resize", onClose);
    return () => {
      window.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("scroll", onClose, true);
      window.removeEventListener("resize", onClose);
    };
  }, [onClose]);

  if (typeof document === "undefined") return null;

  const left = Math.min(Math.max(PAD, x), Math.max(PAD, window.innerWidth - MENU_WIDTH - PAD));
  const top = Math.min(Math.max(PAD, y), Math.max(PAD, window.innerHeight - MENU_HEIGHT - PAD));
  const itemCls =
    "w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-xs font-medium text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors";

  return createPortal(
    <div
      ref={menuRef}
      role="menu"
      style={{ left, top, width: MENU_WIDTH }}
      className="fixed z-[75] rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#FFFDF9]/95 dark:bg-[#211E1B]/95 backdrop-blur-md shadow-xl p-1"
    >
      <button type="button" role="menuitem" onClick={() => { onTogglePin(); onClose(); }} className={itemCls}>
        {isPinned ? (
          <PinOff className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
        ) : (
          <Pin className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
        )}
        <span>{isPinned ? "取消釘選" : "釘選對話"}</span>
      </button>
      <button type="button" role="menuitem" onClick={() => { onStartRename(); onClose(); }} className={itemCls}>
        <Pencil className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
        <span>重新命名</span>
      </button>
      <button type="button" role="menuitem" onClick={() => { onToggleArchive(); onClose(); }} className={itemCls}>
        {isArchived ? (
          <ArchiveRestore className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
        ) : (
          <Archive className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
        )}
        <span>{isArchived ? "取消封存" : "封存對話"}</span>
      </button>
      <div className="my-1 border-t border-[#EAE1D3] dark:border-[#342F2A]" />
      <button
        type="button"
        role="menuitem"
        onClick={() => { onDelete(); onClose(); }}
        className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-xs font-medium text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition-colors"
      >
        <Trash2 className="w-3.5 h-3.5 shrink-0" />
        <span>刪除對話</span>
      </button>
    </div>,
    document.body
  );
};
