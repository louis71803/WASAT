import React from "react";

export function stripMarkdownPreview(text: string): string {
  return (text || "")
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/^>\s?/gm, "")
    .replace(/^\s*[-*+]\s+/gm, "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
}

export function renderInlineMarkdown(text: string): React.ReactNode[] {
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

export const SimpleMarkdown: React.FC<{ content: string; className?: string }> = ({
  content,
  className = "space-y-1 text-xs",
}) => {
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
    } else if (trimmed.startsWith("# ")) {
      elements.push(
        <p key={`h1-${idx}`} className="font-extrabold text-base mt-1">
          {renderInlineMarkdown(trimmed.slice(2))}
        </p>
      );
    } else if (trimmed.startsWith("> ")) {
      elements.push(
        <blockquote
          key={`bq-${idx}`}
          className="border-l-2 border-indigo-400/70 pl-2.5 italic text-slate-600 dark:text-slate-300"
        >
          {renderInlineMarkdown(trimmed.slice(2))}
        </blockquote>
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
  return <div className={className}>{elements}</div>;
};
