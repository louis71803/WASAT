import React from "react";
import { Bot, User, Wrench } from "lucide-react";
import type { ToolExecutionCard } from "@/api/agent";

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

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-bold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="px-1 py-0.5 rounded bg-black/10 dark:bg-white/10 font-mono text-[11px]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function renderMarkdownBlocks(content: string): React.ReactNode {
  const lines = content.split("\n");
  const elements: React.ReactNode[] = [];
  let listItems: string[] = [];

  const flushList = (keyBase: number) => {
    if (listItems.length === 0) return;
    elements.push(
      <ul key={`ul-${keyBase}`} className="list-disc pl-4 space-y-1 my-1">
        {listItems.map((item, i) => (
          <li key={i}>{renderInlineMarkdown(item)}</li>
        ))}
      </ul>
    );
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    const bulletMatch = /^[-*]\s+(.+)$/.exec(trimmed);
    const numMatch = /^\d+\.\s+(.+)$/.exec(trimmed);

    if (bulletMatch || numMatch) {
      listItems.push((bulletMatch?.[1] || numMatch?.[1]) ?? "");
      return;
    }

    flushList(idx);
    if (!trimmed) {
      elements.push(<div key={`br-${idx}`} className="h-1.5" />);
    } else if (trimmed.startsWith("### ")) {
      elements.push(
        <p key={`h3-${idx}`} className="font-extrabold text-[13px] mt-1">
          {renderInlineMarkdown(trimmed.slice(4))}
        </p>
      );
    } else if (trimmed.startsWith("## ")) {
      elements.push(
        <p key={`h2-${idx}`} className="font-extrabold text-sm mt-1">
          {renderInlineMarkdown(trimmed.slice(3))}
        </p>
      );
    } else {
      elements.push(
        <p key={`p-${idx}`} className="leading-relaxed">
          {renderInlineMarkdown(rawLine)}
        </p>
      );
    }
  });

  flushList(lines.length);
  return elements;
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
            {renderMarkdownBlocks(bubbleText)}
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
