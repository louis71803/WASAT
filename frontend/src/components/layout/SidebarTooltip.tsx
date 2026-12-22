import React from "react";
import { createPortal } from "react-dom";

interface Props {
  label: string;
  sublabel?: string;
  anchorRect: DOMRect | null;
  visible: boolean;
}

export const SidebarTooltip: React.FC<Props> = ({
  label,
  sublabel,
  anchorRect,
  visible,
}) => {
  if (!visible || !anchorRect) return null;

  const top = anchorRect.top + anchorRect.height / 2;
  const left = anchorRect.right + 12;

  return createPortal(
    <div
      role="tooltip"
      style={{ top, left }}
      className="fixed z-[60] pointer-events-none wasat-tooltip-in"
    >
      <div className="px-3.5 py-1.5 rounded-full bg-[#2C2621] text-[#FFFDF9] dark:bg-[#F2ECE4] dark:text-[#211E1B] shadow-lg shadow-black/15 border border-black/5 dark:border-white/10 flex items-center gap-1.5 whitespace-nowrap">
        <span className="text-xs font-bold tracking-wide">{label}</span>
        {sublabel && (
          <span className="text-[10px] opacity-75 font-medium">{sublabel}</span>
        )}
      </div>
    </div>,
    document.body
  );
};
