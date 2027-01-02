import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Archive, ArchiveRestore, NotebookPen, Pencil, Trash2 } from "lucide-react";

interface HabitItemMenuProps {
  x: number;
  y: number;
  isArchived: boolean;
  onWriteNote?: () => void;
  onEdit: () => void;
  onToggleArchive: () => void;
  onDelete: () => void;
  onClose: () => void;
}

const MENU_WIDTH = 172;
const MENU_HEIGHT = 168;
const PAD = 10;

export const HabitItemMenu: React.FC<HabitItemMenuProps> = ({
  x,
  y,
  isArchived,
  onWriteNote,
  onEdit,
  onToggleArchive,
  onDelete,
  onClose,
}) => {
  const menuRef = useRef<HTMLDivElement | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    const onPointerDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) onClose();
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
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
      className="fixed z-[86] rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#FFFDF9]/95 dark:bg-[#211E1B]/95 backdrop-blur-md shadow-xl p-1"
    >
      {onWriteNote && (
        <button
          type="button"
          role="menuitem"
          onClick={() => {
            onWriteNote();
            onClose();
          }}
          className={itemCls}
        >
          <NotebookPen className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F] shrink-0" />
          <span>寫一筆心得紀錄</span>
        </button>
      )}

      <button
        type="button"
        role="menuitem"
        onClick={() => {
          onEdit();
          onClose();
        }}
        className={itemCls}
      >
        <Pencil className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
        <span>編輯習慣</span>
      </button>

      <button
        type="button"
        role="menuitem"
        onClick={() => {
          onToggleArchive();
          onClose();
        }}
        className={itemCls}
      >
        {isArchived ? (
          <ArchiveRestore className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F] shrink-0" />
        ) : (
          <Archive className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
        )}
        <span>{isArchived ? "恢復追蹤" : "封存習慣"}</span>
      </button>

      <div className="my-1 border-t border-[#EAE1D3] dark:border-[#342F2A]" />

      {confirmDelete ? (
        <div className="flex items-center gap-1 px-1 py-1">
          <button
            type="button"
            onClick={() => {
              onDelete();
              onClose();
            }}
            className="flex-1 py-1.5 rounded-lg bg-[#C4554D] hover:bg-[#B04740] text-white text-[11px] font-bold transition-colors"
          >
            確定刪除
          </button>
          <button
            type="button"
            onClick={() => setConfirmDelete(false)}
            className="px-2 py-1.5 rounded-lg border border-[#E5DDD0] dark:border-[#342F2A] text-[11px] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
          >
            取消
          </button>
        </div>
      ) : (
        <button
          type="button"
          role="menuitem"
          onClick={() => setConfirmDelete(true)}
          className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-xs font-medium text-[#C4554D] dark:text-[#E07A73] hover:bg-[#C4554D]/10 transition-colors"
        >
          <Trash2 className="w-3.5 h-3.5 shrink-0" />
          <span>刪除習慣</span>
        </button>
      )}
    </div>,
    document.body
  );
};
