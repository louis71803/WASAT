import React from "react";
import type { MessageSticker } from "@/api/stickers";

interface StickerBubbleProps {
  sticker: MessageSticker;
  animateIn?: boolean;
}

export const StickerBubble: React.FC<StickerBubbleProps> = ({
  sticker,
  animateIn = false,
}) => {
  if (!sticker.url) return null;

  return (
    <div className={`flex justify-start pt-0.5 ${animateIn ? "wasat-bubble-in" : ""}`}>
      <a
        href={sticker.url}
        target="_blank"
        rel="noreferrer"
        title={sticker.title || "點此檢視原圖"}
        className="inline-block rounded-2xl overflow-hidden focus:outline-none focus-visible:ring-2 focus-visible:ring-[#D97757]/60"
      >
        <img
          src={sticker.url}
          alt={sticker.title || "貼圖"}
          loading="lazy"
          className="max-w-[200px] max-h-[200px] rounded-2xl object-contain shadow-sm cursor-zoom-in block bg-transparent"
        />
      </a>
    </div>
  );
};
