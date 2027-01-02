import React, { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import {
  CalendarClock,
  Check,
  Flame,
  FolderInput,
  History,
  Pencil,
  Plus,
  Trash2,
  Unlink,
} from "lucide-react";

interface GoalItemMenuProps {
  x: number;
  y: number;
  isLinkedSchedule: boolean;
  isLinkedHabit: boolean;
  hasAdjustmentLog?: boolean;
  canAssignParent?: boolean;
  onAddChild?: () => void;
  onEdit: () => void;
  onLinkSchedule: () => void;
  onOpenLinkHabit: () => void;
  onToggleAssignParent?: () => void;
  onUnlinkParent?: () => void;
  onToggleLog?: () => void;
  onRequestDelete: () => void;
  onClose: () => void;
}

const MENU_WIDTH = 186;
const PAD = 10;

export const GoalItemMenu: React.FC<GoalItemMenuProps> = ({
  x,
  y,
  isLinkedSchedule,
  isLinkedHabit,
  hasAdjustmentLog = false,
  canAssignParent = false,
  onAddChild,
  onEdit,
  onLinkSchedule,
  onOpenLinkHabit,
  onToggleAssignParent,
  onUnlinkParent,
  onToggleLog,
  onRequestDelete,
  onClose,
}) => {
  const menuRef = useRef<HTMLDivElement | null>(null);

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

  const estHeight =
    170 +
    (onAddChild ? 34 : 0) +
    (canAssignParent ? 34 : 0) +
    (onUnlinkParent ? 34 : 0) +
    (hasAdjustmentLog ? 34 : 0);
  const left = Math.min(Math.max(PAD, x), Math.max(PAD, window.innerWidth - MENU_WIDTH - PAD));
  const top = Math.min(Math.max(PAD, y), Math.max(PAD, window.innerHeight - estHeight - PAD));

  const itemCls =
    "w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-xs font-medium text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] transition-colors";

  const run = (fn: () => void) => (e: React.MouseEvent) => {
    e.stopPropagation();
    fn();
    onClose();
  };

  return createPortal(
    <div
      ref={menuRef}
      role="menu"
      style={{ left, top, width: MENU_WIDTH }}
      onClick={(e) => e.stopPropagation()}
      className="fixed z-[86] rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#FFFDF9]/95 dark:bg-[#211E1B]/95 backdrop-blur-md shadow-xl p-1"
    >
      {onAddChild && (
        <button type="button" role="menuitem" onClick={run(onAddChild)} className={itemCls}>
          <Plus className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
          <span>新增子行動</span>
        </button>
      )}

      <button type="button" role="menuitem" onClick={run(onEdit)} className={itemCls}>
        <Pencil className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
        <span>編輯目標</span>
      </button>

      {isLinkedSchedule ? (
        <div className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-xs font-medium text-[#4F8A6E] dark:text-[#6EB08F] opacity-85 select-none">
          <Check className="w-3.5 h-3.5 shrink-0" />
          <span>已排入回看提醒</span>
        </div>
      ) : (
        <button type="button" role="menuitem" onClick={run(onLinkSchedule)} className={itemCls}>
          <CalendarClock className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F] shrink-0" />
          <span>寫入回看提醒</span>
        </button>
      )}

      <button type="button" role="menuitem" onClick={run(onOpenLinkHabit)} className={itemCls}>
        <Flame className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
        <span>{isLinkedHabit ? "變更關聯習慣" : "關聯／轉為習慣"}</span>
      </button>

      {canAssignParent && onToggleAssignParent && (
        <button type="button" role="menuitem" onClick={run(onToggleAssignParent)} className={itemCls}>
          <FolderInput className="w-3.5 h-3.5 text-[#D4954A] dark:text-[#E5AD61] shrink-0" />
          <span>歸屬至母目標…</span>
        </button>
      )}

      {onUnlinkParent && (
        <button type="button" role="menuitem" onClick={run(onUnlinkParent)} className={itemCls}>
          <Unlink className="w-3.5 h-3.5 text-[#D4954A] dark:text-[#E5AD61] shrink-0" />
          <span>移出母目標</span>
        </button>
      )}

      {hasAdjustmentLog && onToggleLog && (
        <button type="button" role="menuitem" onClick={run(onToggleLog)} className={itemCls}>
          <History className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
          <span>檢視調整紀錄</span>
        </button>
      )}

      <div className="my-1 border-t border-[#EAE1D3] dark:border-[#342F2A]" />

      <button
        type="button"
        role="menuitem"
        onClick={run(onRequestDelete)}
        className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-left text-xs font-medium text-[#C4554D] dark:text-[#E07A73] hover:bg-[#C4554D]/10 transition-colors"
      >
        <Trash2 className="w-3.5 h-3.5 shrink-0" />
        <span>刪除目標</span>
      </button>
    </div>,
    document.body
  );
};
