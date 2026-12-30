export interface ParsedReplyQuote {
  speaker: string;
  timeStr?: string;
  notificationId?: number;
  snippet: string;
}

export interface ReplyTarget {
  messageId: number;
  speaker: string;
  snippet: string;
  timeStr?: string;
}

const NESTED_QUOTE_RE = /^\s*\[引用回覆[^\n]*?」\]\s*/;
const NESTED_FALLBACK_RE = /^\s*\[引用回覆[^\n\]]*\]\s*/;
const REPLY_LINE_RE = /^\[引用回覆 ([^：「\n]+?)：「([^\n]*?)」\](?:\r?\n)?([\s\S]*)$/;
const NOTIF_RE = /\s*\|\s*通知\s*#(\d+)\s*$/;
const TIME_RE = /\s+(\d{1,2}:\d{2})$/;
const SINGLE_URL_RE = /^https?:\/\/[^\s<>「」\]\)"']+$/;
const URL_IN_TEXT_RE = /https?:\/\/[^\s<>「」\]\)"']+/g;
const GIF_IMAGE_HOSTS = ["giphy.com", "tenor.com", "klipy.com"] as const;
const GIF_IMAGE_EXTS = [".gif", ".webp", ".png", ".apng"] as const;
const LONG_URL_THRESHOLD = 48;

function isGifOrImageUrl(rawUrl: string): boolean {
  try {
    const parsed = new URL(rawUrl);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return false;
    const host = parsed.hostname.toLowerCase();
    if (GIF_IMAGE_HOSTS.some((dom) => host === dom || host.endsWith(`.${dom}`))) {
      return true;
    }
    const path = parsed.pathname.toLowerCase();
    return GIF_IMAGE_EXTS.some((ext) => path.endsWith(ext));
  } catch {
    return false;
  }
}

export function prettifyQuoteSnippet(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return "";
  if (SINGLE_URL_RE.test(trimmed) && isGifOrImageUrl(trimmed)) {
    return "[GIF 動圖]";
  }
  return trimmed.replace(URL_IN_TEXT_RE, (url) => {
    if (url.length <= LONG_URL_THRESHOLD) return url;
    try {
      const parsed = new URL(url);
      if (parsed.host) return `${parsed.protocol}//${parsed.host}/…`;
    } catch {
      return url;
    }
    return url;
  });
}

export function sanitizeReplySnippet(raw: string, maxLen = 160): string {
  if (!raw || maxLen <= 0) return "";
  let cleaned = raw;
  for (let i = 0; i < 6; i += 1) {
    const next = cleaned.replace(NESTED_QUOTE_RE, "").replace(NESTED_FALLBACK_RE, "");
    if (next === cleaned) break;
    cleaned = next;
  }
  cleaned = prettifyQuoteSnippet(cleaned.replace(/\|\|\|/g, " ").replace(/\s+/g, " ").trim());
  if (!cleaned || cleaned.length <= maxLen) return cleaned;
  return maxLen === 1 ? "…" : `${cleaned.slice(0, maxLen - 1).trimEnd()}…`;
}

export function formatLocalTimeHHMM(raw?: string): string {
  if (!raw?.trim()) return "";
  const trimmed = raw.trim();
  const iso = trimmed.includes("T") || trimmed.endsWith("Z") ? trimmed : `${trimmed.replace(" ", "T")}Z`;
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  return `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}`;
}

export function parseMessageWithReplyQuote(raw: string): { quote: ParsedReplyQuote | null; body: string } {
  const match = REPLY_LINE_RE.exec(raw);
  if (!match) return { quote: null, body: raw };
  let header = match[1].trim();
  const snippet = prettifyQuoteSnippet(match[2].trim());
  const body = match[3] ?? "";

  let notificationId: number | undefined;
  const notifMatch = NOTIF_RE.exec(header);
  if (notifMatch) {
    notificationId = Number.parseInt(notifMatch[1], 10);
    header = header.slice(0, notifMatch.index).trim();
  }

  let timeStr: string | undefined;
  const timeMatch = TIME_RE.exec(header);
  if (timeMatch) {
    timeStr = timeMatch[1];
    header = header.slice(0, timeMatch.index).trim();
  }

  return { quote: { speaker: header || "夥伴", timeStr, notificationId, snippet }, body };
}

export function buildOptimisticReplyMessage(target: ReplyTarget, body: string): string {
  const snippet = sanitizeReplySnippet(target.snippet);
  if (!snippet) return body;
  const speaker = target.speaker.trim() || "夥伴";
  const header = target.timeStr ? `${speaker} ${target.timeStr}` : speaker;
  const prefix = `[引用回覆 ${header}：「${snippet}」]`;
  return body ? `${prefix}\n${body}` : prefix;
}
