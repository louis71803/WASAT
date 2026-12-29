import React, { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { Copy, CornerUpLeft } from "lucide-react";

interface BubbleContextMenuProps {
  x: number;
  y: number;
  canReply: boolean;
  canCopy: boolean;
  onReply: () => void;
  onCopy: () => void;
  onClose: () => void;
}

const MENU_WIDTH = 168;
const MENU_HEIGHT = 88;
const VIEWPORT_PAD = 10;

export const BubbleContextMenu: React.FC<BubbleContextMenuProps> = ({
  x,
  y,
  canReply,
  canCopy,
  onReply,
  onCopy,
  onClose,
}) => {
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const handlePointerDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        onClose();
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    const handleViewportChange = () => onClose();

    window.addEventListener("mousedown", handlePointerDown);
    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("scroll", handleViewportChange, true);
    window.addEventListener("resize", handleViewportChange);
    return () => {
      window.removeEventListener("mousedown", handlePointerDown);
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("scroll", handleViewportChange, true);
      window.removeEventListener("resize", handleViewportChange);
    };
  }, [onClose]);

  if (typeof document === "undefined") return null;

  const maxLeft = Math.max(VIEWPORT_PAD, window.innerWidth - MENU_WIDTH - VIEWPORT_PAD);
  const maxTop = Math.max(VIEWPORT_PAD, window.innerHeight - MENU_HEIGHT - VIEWPORT_PAD);
  const left = Math.min(Math.max(VIEWPORT_PAD, x), maxLeft);
  const top = Math.min(Math.max(VIEWPORT_PAD, y), maxTop);

  return createPortal(
    <div
      ref={menuRef}
      role="menu"
      style={{ left, top }}
      className="fixed z-[75] w-[164px] rounded-xl border border-[#E5DDD0] dark:border-[#3A342E] bg-[#FFFDF9]/95 dark:bg-[#26221F]/95 backdrop-blur-sm shadow-lg p-1 text-xs text-[var(--wasat-text)]"
    >
      {canReply && (
        <button
          type="button"
          role="menuitem"
          onClick={() => {
            onReply();
            onClose();
          }}
          className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-left transition-colors"
        >
          <CornerUpLeft className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
          <span className="font-medium">回覆這一句</span>
        </button>
      )}
      {canCopy && (
        <button
          type="button"
          role="menuitem"
          onClick={() => {
            onCopy();
            onClose();
          }}
          className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-left transition-colors"
        >
          <Copy className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
          <span className="font-medium">複製文字</span>
        </button>
      )}
    </div>,
    document.body
  );
};
