/**
 * Frontend assistant bubble splitter aligned 1:1 with backend/app/agent/bubbles.py (BUG-013).
 * Protects fenced code blocks, Markdown lists, tables, and heading/colon lead-ins.
 */

const BUBBLE_SEP = "|||";
const STRUCTURAL_LINE_RE = /^\s*(?:[-*•]\s+|\d+[.)]\s+|\|)/;
const HEADING_LINE_RE = /^\s*#{1,6}\s+/;

export function splitPreservingCodeBlocks(text: string): string[] {
  const parts: string[] = [];
  let buf = "";
  let inFence = false;
  for (let i = 0; i < text.length; ) {
    if (text.startsWith("```", i)) {
      inFence = !inFence;
      buf += "```";
      i += 3;
    } else if (!inFence && text.startsWith(BUBBLE_SEP, i)) {
      parts.push(buf);
      buf = "";
      i += BUBBLE_SEP.length;
    } else {
      buf += text[i];
      i += 1;
    }
  }
  parts.push(buf);
  return parts;
}

function isStructuralBlock(block: string): boolean {
  if (block.includes("```")) return true;
  const lines = block.split("\n").filter((ln) => ln.trim().length > 0);
  return lines.length > 0 && (STRUCTURAL_LINE_RE.test(lines[0]) || STRUCTURAL_LINE_RE.test(lines[lines.length - 1]));
}

function isLeadInBlock(block: string): boolean {
  const lines = block.trim().split("\n").filter((ln) => ln.trim().length > 0);
  if (lines.length === 0) return false;
  const last = lines[lines.length - 1].trimEnd();
  return HEADING_LINE_RE.test(lines[0]) || last.endsWith(":") || last.endsWith("：");
}

function splitBlankLineParagraphs(text: string): string[] {
  const rawBlocks: string[] = [];
  let curLines: string[] = [];
  let inFence = false;

  for (const line of text.replace(/\r\n/g, "\n").split("\n")) {
    if (line.trimStart().startsWith("```")) {
      inFence = !inFence;
      curLines.push(line);
      continue;
    }
    if (!inFence && line.trim().length === 0) {
      const joined = curLines.join("\n").trim();
      if (joined) rawBlocks.push(joined);
      curLines = [];
      continue;
    }
    curLines.push(line);
  }
  const tail = curLines.join("\n").trim();
  if (tail) rawBlocks.push(tail);
  if (rawBlocks.length <= 1) return rawBlocks;

  const merged: string[] = [];
  for (const block of rawBlocks) {
    const prev = merged[merged.length - 1];
    if (prev && isStructuralBlock(block) && (isStructuralBlock(prev) || isLeadInBlock(prev))) {
      merged[merged.length - 1] = `${prev}\n\n${block}`;
    } else {
      merged.push(block);
    }
  }
  return merged;
}

export function splitAssistantBubbles(text: string, enabled = true, maxBubbles = 5): string[] {
  const cleaned = text.trim();
  if (!cleaned) return [];

  let rawParts = splitPreservingCodeBlocks(cleaned).map((p) => p.trim()).filter(Boolean);
  if (rawParts.length === 0) return [];
  if (!enabled) return [rawParts.join("\n\n")];

  if (rawParts.length === 1 && cleaned.replace(/\r\n/g, "\n").includes("\n\n")) {
    const fallbackParts = splitBlankLineParagraphs(cleaned);
    if (fallbackParts.length > 1) rawParts = fallbackParts;
  }

  const cap = Math.max(1, maxBubbles);
  if (rawParts.length <= cap) return rawParts;
  return [...rawParts.slice(0, cap - 1), rawParts.slice(cap - 1).join("\n\n")];
}
