import React from "react";
import {
  MarkdownImage,
  renderInlineMarkdown,
  resolveMarkdownImageSrc,
  type InlineMarkdownOptions,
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

export function parseTableRow(line: string): string[] {
  let trimmed = line.trim();
  if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
  if (trimmed.endsWith("|") && !trimmed.endsWith("\\|")) {
    trimmed = trimmed.slice(0, -1);
  }
  const cells: string[] = [];
  let current = "";
  for (let i = 0; i < trimmed.length; i += 1) {
    const ch = trimmed[i];
    if (ch === "\\" && i + 1 < trimmed.length && trimmed[i + 1] === "|") {
      current += "|";
      i += 1;
      continue;
    }
    if (ch === "|") {
      cells.push(current.trim());
      current = "";
      continue;
    }
    current += ch;
  }
  cells.push(current.trim());
  return cells;
}

interface ListEntry {
  indent: number;
  ordered: boolean;
  startNum?: number;
  content: string;
}

interface ListNode extends ListEntry {
  children: ListNode[];
}

function buildListTree(entries: ListEntry[]): ListNode[] {
  const roots: ListNode[] = [];
  const stack: ListNode[] = [];
  for (const entry of entries) {
    const node: ListNode = { ...entry, children: [] };
    while (stack.length > 0 && stack[stack.length - 1].indent >= entry.indent) {
      stack.pop();
    }
    if (stack.length === 0) {
      roots.push(node);
    } else {
      stack[stack.length - 1].children.push(node);
    }
    stack.push(node);
  }
  return roots;
}

function renderListNodes(
  nodes: ListNode[],
  inlineOpts: InlineMarkdownOptions,
  keyPrefix: string,
  depth = 0
): React.ReactNode[] {
  const groups: React.ReactNode[] = [];
  let i = 0;
  while (i < nodes.length) {
    const isOrdered = nodes[i].ordered;
    const groupNodes: ListNode[] = [];
    while (i < nodes.length && nodes[i].ordered === isOrdered) {
      groupNodes.push(nodes[i]);
      i += 1;
    }
    const items = groupNodes.map((node, idx) => (
      <li
        key={`${keyPrefix}-li-${i}-${idx}`}
        value={isOrdered && node.startNum !== undefined ? node.startNum : undefined}
        className="leading-relaxed"
      >
        {renderInlineMarkdown(node.content, inlineOpts, `${keyPrefix}-${i}-${idx}`)}
        {node.children.length > 0 && (
          <div className="mt-1 space-y-1">
            {renderListNodes(node.children, inlineOpts, `${keyPrefix}-sub-${i}-${idx}`, depth + 1)}
          </div>
        )}
      </li>
    ));
    const spacingCls = depth === 0 ? "my-1.5 space-y-1.5" : "space-y-1";
    groups.push(
      isOrdered ? (
        <ol
          key={`${keyPrefix}-ol-${i}`}
          start={groupNodes[0].startNum}
          className={`list-decimal pl-5 ${spacingCls}`}
        >
          {items}
        </ol>
      ) : (
        <ul
          key={`${keyPrefix}-ul-${i}`}
          className={`${depth > 0 ? "list-[circle]" : "list-disc"} pl-5 ${spacingCls}`}
        >
          {items}
        </ul>
      )
    );
  }
  return groups;
}

const STANDALONE_IMG_RE = /^!\[([^\]]*)\]\(([^)]+)\)$/;
const LIST_ITEM_RE = /^(\s*)(?:([-*+])|(\d+)\.)\s+(.+)$/;

export const SimpleMarkdown: React.FC<{
  content: string;
  className?: string;
  imageBasePath?: string;
}> = ({ content, className = "space-y-1.5 text-xs", imageBasePath }) => {
  const sanitized = content.replace(/\r\n/g, "\n").replace(/<!--[\s\S]*?-->/g, "");
  const lines = sanitized.split("\n");
  const inlineOpts: InlineMarkdownOptions = { imageBasePath };

  const elements: React.ReactNode[] = [];
  let listEntries: ListEntry[] = [];
  let tableLines: string[] = [];
  let inCodeBlock = false;
  let codeLines: string[] = [];

  const flushList = (keyBase: number) => {
    if (listEntries.length === 0) return;
    const tree = buildListTree(listEntries);
    elements.push(...renderListNodes(tree, inlineOpts, `lst-${keyBase}`));
    listEntries = [];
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

    const listMatch = LIST_ITEM_RE.exec(rawLine);
    if (listMatch) {
      const indent = listMatch[1].replace(/\t/g, "  ").length;
      const ordered = listMatch[3] !== undefined;
      listEntries.push({
        indent,
        ordered,
        startNum: ordered ? Number(listMatch[3]) : undefined,
        content: listMatch[4],
      });
      return;
    }

    flushList(idx);
    if (!trimmed) {
      elements.push(<div key={`br-${idx}`} className="h-1" />);
    } else if (/^-{3,}$/.test(trimmed)) {
      elements.push(<hr key={`hr-${idx}`} className="my-2.5 border-dashed border-[var(--wasat-border)]" />);
    } else if (trimmed.startsWith("#### ")) {
      elements.push(<p key={`h4-${idx}`} className="text-[13px] font-semibold text-[var(--wasat-text)] pt-1.5">{renderInlineMarkdown(trimmed.slice(5), inlineOpts, `h4-${idx}`)}</p>);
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
  return <div className={`min-w-0 max-w-full break-words [overflow-wrap:anywhere] ${className}`}>{elements}</div>;
};
