import React from "react";
import {
  MarkdownImage,
  renderInlineMarkdown,
  resolveMarkdownImageSrc,
} from "@/components/common/markdownInline";

export { renderInlineMarkdown };

export function stripMarkdownPreview(text: string): string {
  return (text || "")
    .replace(/<!--[\s\S]*?-->/g, " ")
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

function parseTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

const STANDALONE_IMG_RE = /^!\[([^\]]*)\]\(([^)]+)\)$/;

export const SimpleMarkdown: React.FC<{
  content: string;
  className?: string;
  imageBasePath?: string;
}> = ({ content, className = "space-y-1.5 text-xs", imageBasePath }) => {
  const sanitized = content.replace(/\r\n/g, "\n").replace(/<!--[\s\S]*?-->/g, "");
  const lines = sanitized.split("\n");
  const inlineOpts = { imageBasePath };

  const elements: React.ReactNode[] = [];
  let listItems: string[] = [];
  let tableLines: string[] = [];
  let inCodeBlock = false;
  let codeLines: string[] = [];

  const flushList = (keyBase: number) => {
    if (listItems.length === 0) return;
    elements.push(
      <ul key={`ul-${keyBase}`} className="list-disc pl-4 space-y-1 my-1">
        {listItems.map((item, i) => (
          <li key={i}>{renderInlineMarkdown(item, inlineOpts, `li-${keyBase}-${i}`)}</li>
        ))}
      </ul>
    );
    listItems = [];
  };

  const flushTable = (keyBase: number) => {
    if (tableLines.length < 2) {
      tableLines.forEach((raw, i) =>
        elements.push(
          <p key={`tp-${keyBase}-${i}`} className="leading-relaxed">
            {renderInlineMarkdown(raw, inlineOpts, `tp-${keyBase}-${i}`)}
          </p>
        )
      );
      tableLines = [];
      return;
    }
    const headers = parseTableRow(tableLines[0]);
    const bodyRows = tableLines.slice(2).map(parseTableRow);
    elements.push(
      <div key={`tbl-${keyBase}`} className="overflow-x-auto my-2 rounded-xl border border-[var(--wasat-border)]">
        <table className="w-full text-[11px] text-left border-collapse">
          <thead className="bg-[var(--wasat-surface-muted)]">
            <tr>
              {headers.map((h, idx) => (
                <th key={idx} className="px-2.5 py-1.5 font-bold border-b border-[var(--wasat-border)]">
                  {renderInlineMarkdown(h, inlineOpts, `th-${keyBase}-${idx}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--wasat-border)]">
            {bodyRows.map((row, rIdx) => (
              <tr key={rIdx}>
                {row.map((cell, cIdx) => (
                  <td key={cIdx} className="px-2.5 py-1.5 align-top leading-relaxed">
                    {renderInlineMarkdown(cell, inlineOpts, `td-${keyBase}-${rIdx}-${cIdx}`)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
    tableLines = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    if (trimmed.startsWith("```")) {
      flushList(idx);
      flushTable(idx);
      if (inCodeBlock) {
        elements.push(
          <pre
            key={`pre-${idx}`}
            className="p-2.5 my-1.5 rounded-xl bg-slate-900 text-slate-100 text-[11px] font-mono overflow-x-auto leading-relaxed"
          >
            <code>{codeLines.join("\n")}</code>
          </pre>
        );
        codeLines = [];
        inCodeBlock = false;
      } else {
        inCodeBlock = true;
      }
      return;
    }
    if (inCodeBlock) {
      codeLines.push(rawLine);
      return;
    }
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      flushList(idx);
      tableLines.push(rawLine);
      return;
    }
    flushTable(idx);

    const imgMatch = STANDALONE_IMG_RE.exec(trimmed);
    if (imgMatch) {
      flushList(idx);
      elements.push(
        <MarkdownImage
          key={`img-${idx}`}
          src={resolveMarkdownImageSrc(imgMatch[2], imageBasePath)}
          alt={imgMatch[1]}
        />
      );
      return;
    }

    const bulletMatch = /^[-*]\s+(.+)$/.exec(trimmed);
    const numMatch = /^\d+\.\s+(.+)$/.exec(trimmed);
    if (bulletMatch || numMatch) {
      listItems.push((bulletMatch?.[1] || numMatch?.[1]) ?? "");
      return;
    }

    flushList(idx);
    if (!trimmed) {
      elements.push(<div key={`br-${idx}`} className="h-1" />);
    } else if (/^-{3,}$/.test(trimmed)) {
      elements.push(<hr key={`hr-${idx}`} className="my-2.5 border-dashed border-[var(--wasat-border)]" />);
    } else if (trimmed.startsWith("### ")) {
      elements.push(<p key={`h3-${idx}`} className="font-extrabold text-[13px] pt-1.5">{renderInlineMarkdown(trimmed.slice(4), inlineOpts, `h3-${idx}`)}</p>);
    } else if (trimmed.startsWith("## ")) {
      elements.push(<p key={`h2-${idx}`} className="font-extrabold text-sm pt-2">{renderInlineMarkdown(trimmed.slice(3), inlineOpts, `h2-${idx}`)}</p>);
    } else if (trimmed.startsWith("# ")) {
      elements.push(<p key={`h1-${idx}`} className="font-extrabold text-base pt-1">{renderInlineMarkdown(trimmed.slice(2), inlineOpts, `h1-${idx}`)}</p>);
    } else if (trimmed.startsWith("> ")) {
      elements.push(
        <blockquote key={`bq-${idx}`} className="border-l-2 border-[#D97757]/70 pl-2.5 italic text-[var(--wasat-text-muted)]">
          {renderInlineMarkdown(trimmed.slice(2), inlineOpts, `bq-${idx}`)}
        </blockquote>
      );
    } else {
      elements.push(<p key={`p-${idx}`} className="leading-relaxed">{renderInlineMarkdown(rawLine, inlineOpts, `p-${idx}`)}</p>);
    }
  });

  flushList(lines.length);
  flushTable(lines.length);
  return <div className={className}>{elements}</div>;
};
