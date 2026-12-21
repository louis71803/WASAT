import React from "react";
import { Bot, User, Wrench } from "lucide-react";
import type { ToolExecutionCard } from "@/api/agent";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";

interface BubbleProps {
  role: string;
  content: string;
  isStreaming?: boolean;
}

function splitAssistantBubbles(content: string): string[] {
  if (!content.includes("|||")) {
    return [content];
  }
  const parts: string[] = [];
  let buf = "";
  let inFence = false;
  let i = 0;

  while (i < content.length) {
    if (content.startsWith("```", i)) {
      inFence = !inFence;
      buf += "```";
      i += 3;
      continue;
    }
    if (!inFence && content.startsWith("|||", i)) {
      const trimmed = buf.trim();
      if (trimmed) parts.push(trimmed);
      buf = "";
      i += 3;
      continue;
    }
    buf += content[i];
    i += 1;
  }
  const tail = buf.trim();
  if (tail) parts.push(tail);
  return parts.length > 0 ? parts : [content];
}

export const ChatMessageBubble: React.FC<BubbleProps> = ({
  role,
  content,
  isStreaming = false,
}) => {
  const isUser = role === "user";

  if (isUser) {
    return (
      <div className="flex gap-3 justify-end">
        <div className="max-w-[80%] rounded-2xl p-3.5 text-xs space-y-1 bg-indigo-600 text-white rounded-br-none">
          <p className="whitespace-pre-wrap leading-relaxed">{content}</p>
        </div>
        <div className="w-7 h-7 rounded-xl bg-slate-200 dark:bg-slate-700 flex items-center justify-center shrink-0">
          <User className="w-4 h-4" />
        </div>
      </div>
    );
  }

  const bubbles = splitAssistantBubbles(content);

  return (
    <div className="space-y-1.5">
      {bubbles.map((bubbleText, idx) => (
        <div key={idx} className="flex gap-3 justify-start">
          {idx === 0 ? (
            <div
              className={`w-7 h-7 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0 ${
                isStreaming ? "animate-pulse" : ""
              }`}
            >
              <Bot className="w-4 h-4" />
            </div>
          ) : (
            <div className="w-7 shrink-0" />
          )}
          <div className="max-w-[80%] rounded-2xl p-3.5 text-xs space-y-1 bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-slate-100 rounded-bl-none border border-slate-200 dark:border-slate-700/60">
            <SimpleMarkdown content={bubbleText} />
          </div>
        </div>
      ))}
    </div>
  );
};

interface ToolCardProps {
  tool: ToolExecutionCard;
}

export const DevToolDebugCard: React.FC<ToolCardProps> = ({ tool }) => (
  <div className="bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl p-2.5 text-[11px] font-mono space-y-1">
    <div className="flex items-center gap-1.5 text-indigo-600 dark:text-indigo-400 font-bold">
      <Wrench className="w-3.5 h-3.5" />
      <span>Tool: {tool.tool_name}</span>
    </div>
    <div className="text-slate-500 truncate">Args: {JSON.stringify(tool.arguments)}</div>
  </div>
);
