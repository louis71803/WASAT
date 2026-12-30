export type GuideSlug =
  | "firefly-setup"
  | "discord-setup"
  | "google-oauth-setup"
  | "ai-models-setup"
  | "presence-setup"
  | "role-chat"
  | "role-worker"
  | "role-embedding"
  | "role-vision"
  | "role-decision";

export type GuideLang = "zh-TW" | "en";

const guideCache = new Map<string, string>();

const BREADCRUMB_LINE_RE =
  /^(\[English\]\([^)]*\)|\[繁體中文\]\([^)]*\)).*(README|返回首頁|Back to README|繁體中文|English)/i;

function stripRepoBreadcrumb(markdown: string): string {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  let startIdx = 0;
  while (startIdx < lines.length && lines[startIdx].trim() === "") {
    startIdx += 1;
  }
  if (startIdx < lines.length && BREADCRUMB_LINE_RE.test(lines[startIdx].trim())) {
    startIdx += 1;
    while (startIdx < lines.length && lines[startIdx].trim() === "") {
      startIdx += 1;
    }
    return lines.slice(startIdx).join("\n");
  }
  return markdown;
}

export async function loadGuideDoc(
  slug: GuideSlug,
  lang: GuideLang = "zh-TW"
): Promise<string> {
  const cacheKey = `${lang}:${slug}`;
  const cached = guideCache.get(cacheKey);
  if (cached !== undefined) return cached;

  const res = await fetch(`/assets/guides/${lang}/${slug}.md`, {
    cache: "no-cache",
  });
  if (!res.ok) {
    throw new Error(
      lang === "en"
        ? `Failed to load guide document (HTTP ${res.status})`
        : `無法載入設定教學文件（HTTP ${res.status}）`
    );
  }
  const raw = await res.text();
  const trimmed = raw.trimStart().toLowerCase();
  if (trimmed.startsWith("<!doctype") || trimmed.startsWith("<html")) {
    throw new Error(
      lang === "en" ? "Guide document not found." : "找不到對應的設定教學文件"
    );
  }
  const cleaned = stripRepoBreadcrumb(raw);
  guideCache.set(cacheKey, cleaned);
  return cleaned;
}

export const guidesApi = {
  loadGuideDoc,
  fetchGuide: loadGuideDoc,
};
