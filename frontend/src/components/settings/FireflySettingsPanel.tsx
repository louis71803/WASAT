import React, { useEffect, useState } from "react";
import {
  settingsApi,
  type AppSettingsResponse,
  type ConnectionTestResponse,
} from "@/api/settings";
import { WarmSelect } from "@/components/common/WarmSelect";
import {
  DismissibleNoticeBanner,
  NoticeFooterTriggers,
  useDismissibleNotice,
} from "@/components/settings/DismissibleNoticeBanner";
import { GuideDocModal } from "@/components/settings/GuideDocModal";
import { CheckCircle, Flame, RotateCw, Save, XCircle } from "lucide-react";

const CURRENCY_OPTIONS = [
  { value: "TWD", label: "TWD (新台幣)" },
  { value: "EUR", label: "EUR (歐元)" },
  { value: "USD", label: "USD (美元)" },
];

interface Props {
  initial: AppSettingsResponse;
  onUpdated: (updated: AppSettingsResponse) => void;
  onProbeResult?: (res: ConnectionTestResponse) => void;
}

export const FireflySettingsPanel: React.FC<Props> = ({
  initial,
  onUpdated,
  onProbeResult,
}) => {
  const [fireflyUrl, setFireflyUrl] = useState(initial.firefly_base_url);
  const [fireflyToken, setFireflyToken] = useState(initial.firefly_api_token);
  const [currency, setCurrency] = useState(initial.currency);
  const [saving, setSaving] = useState(false);
  const [testingFf, setTestingFf] = useState(false);
  const [fireflyTest, setFireflyTest] = useState<ConnectionTestResponse | null>(null);
  const [saveMsg, setSaveMsg] = useState<{ text: string; isErr: boolean } | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const [noticeDismissed, setNoticeDismissed] = useDismissibleNotice("firefly_setup_notice");

  useEffect(() => {
    setFireflyUrl(initial.firefly_base_url);
    setFireflyToken(initial.firefly_api_token);
    setCurrency(initial.currency);
  }, [initial.firefly_base_url, initial.firefly_api_token, initial.currency]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveMsg(null);
    try {
      const res = await settingsApi.updateSettings({
        currency,
        firefly_base_url: fireflyUrl,
        firefly_api_token: fireflyToken,
      });
      setFireflyToken(res.firefly_api_token);
      onUpdated(res);
      setSaveMsg({ text: "Firefly III 記帳連線設定已儲存！", isErr: false });
    } catch (err: unknown) {
      setSaveMsg({
        text: `儲存失敗: ${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTestFirefly = async () => {
    setTestingFf(true);
    const res = await settingsApi
      .testFirefly()
      .catch((e: unknown) => ({ ok: false, provider: "firefly", message: String(e) }));
    setFireflyTest(res);
    onProbeResult?.(res);
    setTestingFf(false);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-3.5 text-xs">
      <DismissibleNoticeBanner
        storageKey="firefly_setup_notice"
        title="快速連線指引"
        description="請到 Firefly III 個人設定 → OAuth 建立 Personal Access Token 貼入下方；若以 Docker 部署且連接宿主機實例，Base URL 請改用 http://host.docker.internal:<埠號>。"
        icon={<Flame className="w-4 h-4 shrink-0 mt-0.5 text-[#D97757] dark:text-[#E88D6D]" />}
        dismissed={noticeDismissed}
        onDismissedChange={setNoticeDismissed}
        hideWhenDismissed
        guideButton={{ label: "查看完整設定教學", onOpen: () => setGuideOpen(true) }}
      />

      {fireflyTest && (
        <div
          className={`p-2.5 rounded-xl text-[11px] font-mono flex items-center gap-2 ${
            fireflyTest.ok
              ? "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
              : "bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
          }`}
        >
          {fireflyTest.ok ? <CheckCircle className="w-3.5 h-3.5 shrink-0" /> : <XCircle className="w-3.5 h-3.5 shrink-0" />}
          <span>{fireflyTest.message}</span>
        </div>
      )}

      {saveMsg && (
        <div
          className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 ${
            saveMsg.isErr
              ? "bg-rose-50 text-rose-600 border border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
              : "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
          }`}
        >
          {saveMsg.isErr ? <XCircle className="w-4 h-4 shrink-0" /> : <CheckCircle className="w-4 h-4 shrink-0" />}
          <span>{saveMsg.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="md:col-span-2">
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
            Base URL
          </label>
          <input
            type="text"
            value={fireflyUrl}
            onChange={(e) => setFireflyUrl(e.target.value)}
            placeholder="例如：http://host.docker.internal:8080"
            className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
            預設記帳貨幣
          </label>
          <WarmSelect
            size="sm"
            ariaLabel="預設記帳貨幣"
            value={currency}
            options={CURRENCY_OPTIONS}
            onChange={setCurrency}
            className="font-mono"
          />
        </div>
        <div className="md:col-span-3">
          <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
            Personal Access Token（安全加密儲存，留空保留原值）
          </label>
          <input
            type="text"
            value={fireflyToken}
            onChange={(e) => setFireflyToken(e.target.value)}
            placeholder="貼上 Firefly III Personal Access Token"
            className="w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex flex-wrap items-center gap-2">
          {noticeDismissed && (
            <NoticeFooterTriggers
              onOpenGuide={() => setGuideOpen(true)}
              onReopenNotice={() => setNoticeDismissed(false)}
            />
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => void handleTestFirefly()}
            disabled={testingFf}
            className="px-3.5 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] text-xs font-bold flex items-center gap-1.5 disabled:opacity-50"
          >
            <RotateCw className={`w-3.5 h-3.5 ${testingFf ? "animate-spin" : ""}`} />
            <span>{testingFf ? "測試中..." : "測試連線"}</span>
          </button>
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors"
          >
            <Save className="w-3.5 h-3.5" />
            <span>{saving ? "儲存中..." : "儲存 Firefly III 設定"}</span>
          </button>
        </div>
      </div>

      <GuideDocModal
        open={guideOpen}
        slug="firefly-setup"
        title="Firefly III 完整設定教學"
        onClose={() => setGuideOpen(false)}
      />
    </form>
  );
};
