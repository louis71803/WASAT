import { IkiMotion, IkiPlayer } from "@ikijs/engine";
import { loadIkiModel, StandardParameter, type IkiModel } from "@ikijs/format";

export type IkiRuntimeChannel = "stable" | "latest";

export interface IkiRuntimeModules {
  IkiPlayer: typeof IkiPlayer;
  IkiMotion: typeof IkiMotion;
  loadIkiModel: (json: string) => IkiModel;
  StandardParameter: typeof StandardParameter;
}

export interface IkiRuntimeResult {
  runtime: IkiRuntimeModules;
  activeChannel: IkiRuntimeChannel;
  versionLabel: string;
  fallbackReason: string | null;
}

export const IKI_RUNTIME_CHANNEL_KEY = "wasat_iki_runtime_channel";

const LATEST_ENGINE_URL = "https://esm.sh/@ikijs/engine@latest";
const LATEST_FORMAT_URL = "https://esm.sh/@ikijs/format@latest";
const REMOTE_TIMEOUT_MS = 6000;

const STABLE_MODULES: IkiRuntimeModules = {
  IkiPlayer,
  IkiMotion,
  loadIkiModel,
  StandardParameter,
};

let cachedChannel: IkiRuntimeChannel | null = null;
let cachedPromise: Promise<IkiRuntimeResult> | null = null;

export function getStableIkiVersion(): string {
  return typeof __IKI_STABLE_VERSION__ === "string" && __IKI_STABLE_VERSION__.trim()
    ? __IKI_STABLE_VERSION__
    : "0.17.0";
}

export function readStoredIkiChannel(): IkiRuntimeChannel {
  try {
    return localStorage.getItem(IKI_RUNTIME_CHANNEL_KEY) === "latest" ? "latest" : "stable";
  } catch {
    return "stable";
  }
}

export function saveStoredIkiChannel(channel: IkiRuntimeChannel): void {
  try {
    localStorage.setItem(IKI_RUNTIME_CHANNEL_KEY, channel);
  } catch {
    // ignore storage errors
  }
}

export function resetIkiRuntimeCache(): void {
  cachedChannel = null;
  cachedPromise = null;
}

const isRecord = (v: unknown): v is Record<string, unknown> =>
  Boolean(v) && typeof v === "object" && !Array.isArray(v);

function validateRemotePair(engineMod: unknown, formatMod: unknown): IkiRuntimeModules | string {
  if (!isRecord(engineMod) || !isRecord(formatMod)) return "線上套件回傳格式不正確";
  if (typeof engineMod.IkiPlayer !== "function") return "線上最新版缺少 IkiPlayer 匯出";
  if (typeof engineMod.IkiMotion !== "function") return "線上最新版缺少 IkiMotion 匯出";
  if (typeof formatMod.loadIkiModel !== "function") return "線上最新版缺少 loadIkiModel 匯出";
  return {
    IkiPlayer: engineMod.IkiPlayer as typeof IkiPlayer,
    IkiMotion: engineMod.IkiMotion as typeof IkiMotion,
    loadIkiModel: formatMod.loadIkiModel as (json: string) => IkiModel,
    StandardParameter: isRecord(formatMod.StandardParameter)
      ? (formatMod.StandardParameter as typeof StandardParameter)
      : StandardParameter,
  };
}

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = window.setTimeout(
      () => reject(new Error(`連線逾時 (${Math.round(ms / 1000)}s)`)),
      ms
    );
    promise.then(
      (v) => {
        window.clearTimeout(timer);
        resolve(v);
      },
      (err: unknown) => {
        window.clearTimeout(timer);
        reject(err);
      }
    );
  });
}

function makeStableResult(fallbackReason: string | null): IkiRuntimeResult {
  return {
    runtime: STABLE_MODULES,
    activeChannel: "stable",
    versionLabel: `v${getStableIkiVersion()} (穩定版)`,
    fallbackReason,
  };
}

async function fetchLatestRuntime(): Promise<IkiRuntimeResult> {
  try {
    const [engineMod, formatMod] = await withTimeout(
      Promise.all([
        import(/* @vite-ignore */ LATEST_ENGINE_URL),
        import(/* @vite-ignore */ LATEST_FORMAT_URL),
      ]),
      REMOTE_TIMEOUT_MS
    );
    const validated = validateRemotePair(engineMod, formatMod);
    if (typeof validated === "string") {
      return makeStableResult(`${validated}，已自動切回本機穩定版`);
    }
    return {
      runtime: validated,
      activeChannel: "latest",
      versionLabel: "latest (線上預覽)",
      fallbackReason: null,
    };
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : "無法連線至 esm.sh";
    return makeStableResult(`線上最新版載入失敗（${msg}），已自動切回本機穩定版`);
  }
}

export function loadIkiRuntime(channel: IkiRuntimeChannel): Promise<IkiRuntimeResult> {
  if (cachedPromise && cachedChannel === channel) return cachedPromise;
  cachedChannel = channel;
  cachedPromise =
    channel === "stable" ? Promise.resolve(makeStableResult(null)) : fetchLatestRuntime();
  return cachedPromise;
}
