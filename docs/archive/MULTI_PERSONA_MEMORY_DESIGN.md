# 多人格記憶分層與切換架構設計（定案版 v3 — 已融合唯讀健檢結論）

> **核心拍板**：
> 1. **正式版不塞測試沙盒開關**：測新模型／新寫人格一律沿用獨立目錄與各自 `.env` 隔離的開發環境與測試 Bot，正式版保持極致乾淨。
> 2. **正式版聚焦「層 A（客觀生活共用）＋ 層 B（按 `persona_id` 隔離對話、相處策略、訊號與外觀）」**，單一 SQLite 零拆庫、舊資料與 160+ 既有測試 100% 零破壞。
> 3. **採兩輪乾淨切片交付**：`M15D-1`（純後端遷移、隔離、交接與雙軌做夢）→ `M15D-2`（純前端快速切換、`.iki` 零衝突綁定、專屬對話框連動與做夢中心按人格檢視）。

---

## 一、三環節分層總覽（不只是寫在做夢裡）

```text
  [1. 即時對話與切換層]              [2. 訊號標記層]                [3. L4 夜間做夢雙軌層]
  ────────────────────             ────────────────               ──────────────────────
  切換人格 A -> B 時：              對話與互動落盤時：              重新整理記憶時 (單一 Watermark)：
  • 保留今日 A 主串不封存 (方案甲)  • conversations 記 persona_id   • 【軌道 A — 全域共用 (1 次呼叫)】
    開啟/接續 B 今日專屬主串        • Discord 氣泡/通知快取擴充為    全量新對話標註 assistant(人格名)
    (同日切回 A 無縫續聊且不掉草稿)   3-tuple + DB 反查寫入         不注入任何 SOUL/Policies，嚴格以
  • 注入極簡「跨人格交接背景」        interaction_signals.persona_id 客觀中性語氣更新 facts/people/brief
    標註說話者並禁模仿前任口癖      • 主動陪伴/提醒/微休息/月報     • 【軌道 B — 按人格獨立覆盤】
  • 舊會話續聊鎖定原會話 persona_id   生成前先鎖定 persona_id 防競態  只對有新訊息或新訊號的 persona_id
  • 只載入該人格自己的相處策略      • L2 檢索動態 JOIN 補上          各自單獨呼叫精簡覆盤 (只看自己的
  • (M15D-2) 主動切換時選配換 .iki    「與 <人格名> 的對話」標記     SOUL + 對話 + 訊號 + 既有策略)
```

---

## 二、唯讀健檢鎖定的 5 項關鍵工程決策

1. **切換人格 A → B 採「方案甲：同日保留 A 主串不封存」**：
   - 今日每位聊過的人格各持有最多 1 條未封存主串（`(channel='main', persona_id)`，標題為 `YYYY-MM-DD · <人格名>`），隔日 04:00 換日線且靜置 $\ge 2$ 小時再統一歸檔。
   - **優點**：同日 A → B → A 無縫續聊、不把左側歷史清單切碎，且徹底避免觸發 M13C `BUG-012`（封存會話會過濾待確認 HITL 記帳草稿）。
2. **`relationship_policies` 安全建新表遷移（零資料遺失 ＋ 無硬性 FK）**：
   - 在 `init_db` 交易內重建為 `persona_id INTEGER NOT NULL DEFAULT 1` ＋ `UNIQUE(persona_id, policy_key)`，原封不動保留舊 `id` 並將既有策略回填給升級當下的活躍人格。
   - **刻意不加 SQLite 硬性 `FOREIGN KEY (persona_id) REFERENCES personas(id)`**（改在 `delete_persona` 顯式清理該人格策略），徹底避免既有測試在 `personas` 空表時裸 `INSERT` 撞上 `PRAGMA foreign_keys=ON` 報錯。
3. **L4 雙軌做夢採「單一 Watermark ＋ 層 A 一次共用 ＋ 層 B 按活躍人格分次覆盤」**：
   - 層 A 與層 B 全部完成後才推進 `consolidation_watermark_msg_id` 與 `mark_signals_processed`。
   - 層 B 分次呼叫確保人格 A 與 B 的 `SOUL`、對話、Reaction 訊號、8 條活躍上限與 5 條 `paused` GC **100% 物理隔離零串味**，且沒開聊的人格 0 次額外呼叫。
4. **舊會話續聊防串味鎖 ＋ 安全遺忘維持全域**：
   - 點開左側歷史舊對話（如人格 A 的舊串）續聊時，只要該會話綁定的 `persona_id` 仍存在，優先沿用原人格回應不染味。
   - `forget_service.py` 與 `forgotten_tombstones` 維持**跨所有人格全域清理與封鎖**，守護使用者隱私權。
5. **`.iki` 外觀綁定零衝突準則（M15D-2 前端）**：
   - 僅在「明確切換啟用人格」或「儲存當前啟用人格且綁定非空 `avatar_pack_id`」當下才呼叫 `useAvatarStore.selectPack(...)` 換裝並同步 Gate 4 能力；網頁重整時不覆蓋使用者在設定頁手動挑選的頭像偏好。

---

## 三、兩輪切片開發計畫

| 輪次 | 版本 | 範圍與核心產出 |
| :--- | :---: | :--- |
| **Round 1：`M15D-1`** | `v0.17.0` | **純後端**：高危檔拆分減壓（`migrations.py`, `continuity.py`, `policy_store.py`, `dreamer_policies.py`, `discord/reactions.py`, `history_sanitize.py`）＋ 4 表遷移與回填 ＋ 方案甲按人格主串與跨人格交接背景 ＋ 舊串防串味 ＋ 主動陪伴/月報鎖定 `persona_id` ＋ Discord 3-tuple 反應追蹤 ＋ L2 檢索附帶說話者人格名 ＋ L4 雙軌做夢與 `crud`/`cleanup`/`overview`/`exporter`/`router` 按 `persona_id` 隔離 ＋ 完整 pytest 回歸。 |
| **Round 2：`M15D-2`** | `v0.17.1` | **純前端**：高危元件拆分減壓（`PersonaEditorModal`, `MemoryDreamingPanel`, `AgentPage`, `api/agent.ts`）＋ 人格設定頁綁定 `.iki` 外觀 ＋ 聊天室快速切換人格下拉 ＋ 切換人格自動切入專屬今日對話框（無則乾淨清空新串）與零衝突換裝 ＋ 做夢中心明確標註並只顯示／操作當前人格的相處策略。 |