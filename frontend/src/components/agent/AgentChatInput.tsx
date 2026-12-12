import React from "react";
import { Send } from "lucide-react";

interface Props {
  inputMsg: string;
  isStreaming: boolean;
  textareaRef: React.RefObject<HTMLTextAreaElement | null>;
  onChange: (val: string) => void;
  onKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  onSend: () => void;
}

export const AgentChatInput: React.FC<Props> = ({
  inputMsg,
  isStreaming,
  textareaRef,
  onChange,
  onKeyDown,
  onSend,
}) => {
  return (
    <div className="p-3 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 flex flex-col gap-1.5">
      <div className="flex items-end gap-2">
        <textarea
          ref={textareaRef}
          rows={1}
          placeholder="請指示記帳、習慣打卡或排程（例：幫我記一筆午餐 15.5 歐元）..."
          value={inputMsg}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={isStreaming}
          className="flex-1 px-4 py-2.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-none max-h-36 leading-relaxed"
        />
        <button
          type="button"
          onClick={onSend}
          disabled={isStreaming || !inputMsg.trim()}
          className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs flex items-center gap-1.5 disabled:opacity-50 shadow-sm shrink-0 h-10"
        >
          <Send className="w-3.5 h-3.5" />
          <span>發送</span>
        </button>
      </div>
      <div className="text-[10px] text-slate-400 px-1 font-medium">
        Enter 換行 · Ctrl + Enter 發送
      </div>
    </div>
  );
};
