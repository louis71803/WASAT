import React, { useState } from "react";
import { settingsApi, type LLMProviderResponse } from "@/api/settings";

interface Props {
  onImported: (provider: LLMProviderResponse) => Promise<void>;
  onError: (msg: string) => void;
}

export const LiteLLMYamlImporter: React.FC<Props> = ({ onImported, onError }) => {
  const [yamlName, setYamlName] = useState("Local LiteLLM Proxy");
  const [yamlBaseUrl, setYamlBaseUrl] = useState("http://127.0.0.1:8989/v1");
  const [yamlText, setYamlText] = useState("");
  const [importing, setImporting] = useState(false);

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") setYamlText(reader.result);
    };
    reader.readAsText(file);
  };

  const handleImport = async () => {
    if (!yamlText.trim()) return;
    setImporting(true);
    try {
      const imported = await settingsApi.importLiteLLMYaml({
        name: yamlName,
        base_url: yamlBaseUrl,
        yaml_content: yamlText,
        activate: true,
      });
      setYamlText("");
      await onImported(imported);
    } catch (err) {
      onError(err instanceof Error ? err.message : String(err));
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="p-4 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#D97757]/35 space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-xs font-bold text-[#B8593B] dark:text-[#E88D6D]">
          匯入 LiteLLM config.yaml（自動解析 model_list 並建立命名供應商）
        </span>
        <input type="file" accept=".yaml,.yml" onChange={handleFileUpload} className="text-[11px]" />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <input
          type="text"
          value={yamlName}
          onChange={(e) => setYamlName(e.target.value)}
          placeholder="供應商設定檔名稱"
          className="px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
        />
        <input
          type="text"
          value={yamlBaseUrl}
          onChange={(e) => setYamlBaseUrl(e.target.value)}
          placeholder="Proxy Base URL (例 http://127.0.0.1:8989/v1)"
          className="px-3 py-1.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
        />
      </div>
      <textarea
        rows={4}
        value={yamlText}
        onChange={(e) => setYamlText(e.target.value)}
        placeholder={"model_list:\n  - model_name: gemini-4-argon\n    litellm_params:\n      model: openai/gemini-4-argon"}
        className="w-full p-2.5 text-xs font-mono rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
      />
      <button
        type="button"
        disabled={importing || !yamlText.trim()}
        onClick={handleImport}
        className="px-4 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold disabled:opacity-50 transition-colors"
      >
        {importing ? "解析匯入中..." : "解析 YAML 並建立供應商"}
      </button>
    </div>
  );
};
