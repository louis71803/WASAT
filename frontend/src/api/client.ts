export class ApiError extends Error {
  status: number;
  code?: string;
  detail?: string;

  constructor(status: number, message: string, code?: string, detail?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

export function extractErrorDetail(data: unknown): string | undefined {
  if (!data || typeof data !== "object") return undefined;
  const record = data as Record<string, unknown>;
  const rawDetail = record.detail;
  if (typeof rawDetail === "string" && rawDetail.trim()) {
    return rawDetail.trim();
  }
  if (Array.isArray(rawDetail)) {
    const msgs = rawDetail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          const msg = (item as { msg?: unknown }).msg;
          return typeof msg === "string" ? msg.trim() : "";
        }
        return "";
      })
      .filter(Boolean);
    if (msgs.length > 0) return msgs.join("；");
  }
  const rawMessage = record.message;
  if (typeof rawMessage === "string" && rawMessage.trim()) {
    return rawMessage.trim();
  }
  return undefined;
}

export async function extractResponseErrorDetail(res: Response): Promise<string | undefined> {
  try {
    const rawText = await res.text();
    if (!rawText.trim()) return undefined;
    const parsed: unknown = JSON.parse(rawText);
    return extractErrorDetail(parsed);
  } catch {
    return undefined;
  }
}

export async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return {} as T;
  }

  let data: unknown;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    const record = data && typeof data === "object" ? (data as Record<string, unknown>) : null;
    const code = typeof record?.code === "string" ? record.code : undefined;
    const detail = extractErrorDetail(data);
    const fallback =
      res.status === 413
        ? "上傳檔案超過伺服器單檔大小上限（20 MB），請壓縮或拆分後再試。"
        : `HTTP ${res.status}: ${res.statusText}`;
    throw new ApiError(res.status, detail || fallback, code, detail);
  }

  return data as T;
}
