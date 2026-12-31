import React from "react";
import { AlertCircle, CheckCircle2 } from "lucide-react";
import type { ToolReceipt } from "@/api/agent";

interface ToolReceiptPillsProps {
  receipts?: ToolReceipt[];
}

export const ToolReceiptPills: React.FC<ToolReceiptPillsProps> = ({ receipts }) => {
  if (!receipts || receipts.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
      {receipts.map((item, idx) => {
        const isOk = item.status === "ok";
        const fullText = item.detail ? `${item.label} · ${item.detail}` : item.label;
        const toneClass = isOk
          ? "bg-[#4F8A6E]/10 text-[#3B6D55] border-[#4F8A6E]/25 dark:bg-[#6EB08F]/[0.12] dark:text-[#8FC9AA] dark:border-[#6EB08F]/25"
          : "bg-[#C85A47]/10 text-[#A84231] border-[#C85A47]/25 dark:bg-[#E07A66]/[0.14] dark:text-[#F09A89] dark:border-[#E07A66]/30";

        return (
          <span
            key={`${item.tool}-${idx}`}
            title={fullText}
            className={`inline-flex items-center gap-1 max-w-full rounded-full border px-2 py-0.5 text-[11px] leading-tight font-medium ${toneClass}`}
          >
            {isOk ? (
              <CheckCircle2 className="w-3 h-3 shrink-0" />
            ) : (
              <AlertCircle className="w-3 h-3 shrink-0" />
            )}
            <span className="truncate">
              <span>{item.label}</span>
              {item.detail && (
                <span className="opacity-80 font-normal"> · {item.detail}</span>
              )}
            </span>
          </span>
        );
      })}
    </div>
  );
};
