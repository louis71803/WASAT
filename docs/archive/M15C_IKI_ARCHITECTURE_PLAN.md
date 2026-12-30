# W.A.S.A.T. — `zeikar/iki` 2.5D 互動角色引擎 ＋ Decision 表情導演架構規劃書（定案版）

> **對應基準**：`w_a_s_a_t_iki_2_5d.md`、`docs/ARCHITECTURE.md` (v2.10)、`v0.15.2`  
> **已拍板核心決策**：
> 1. **全面轉向 `zeikar/iki` WebGL2 2.5D 模型**：放棄舊版 3 層靜態 WebP 路線，掃描器只讀取 `.iki` 檔（可直接將 `megumin_final.iki` 放入 `frontend/public/assets/avatar/custom/`，舊版純 WebP 資料夾自動忽略不影響）。
> 2. **「穩定版 (`0.60.0`) vs. 最新版（線上預覽）」雙軌切換**：`package.json` 鎖定精確穩定版（`0.60.0`）保離線與 Docker 零翻車；設定頁提供一鍵切換「最新版（透過 `esm.sh` 動態載入 `@latest`）」供搶先體驗，遇異常自動 Fail-Open 退回穩定版，並提供 `pnpm run upgrade:iki` 一鍵升版腳本。
> 3. **單實例「飛移放大說話舞台」**：徹底移除聊天室頂部重複小頭像與每則氣泡旁的橘色機器人圖示；全站共用 **1 個持續運行的 2.5D WebGL2 角色**，點開對話時由左側欄左下角平滑飛移至聊天區左下角（輸入框上方、對話氣泡旁）放大陪伴說話，切離對話或切至日記時平滑縮回側邊欄停靠。
> 4. **兩輪切片交付**：`M15C-Iki-1`（前端 2.5D 引擎、飛移舞台、雙軌版本與 2.5D 工作室）→ `M15C-Iki-2`（後端 Decision Gate 4 表演導演與動態能力擴展）。

---

## 一、單實例「側邊欄 ↔ 聊天室左下角」飛移放大舞台設計

```text
[其他分頁：總覽 / 時間線 / 習慣 / 設定]           [點擊進入生活助理（💬 對話模式）]
┌────┬─────────────────────────────┐            ┌────┬──────┬──────────────────────┐
│ W  │                             │            │ W  │ 對話 │ 惠惠  2026-12-25 對話  │ (無重複小頭像)
│ 總 │      (頁面主內容區)          │            │ 總 │ 日記 ├──────────────────────┤
│ 時 │                             │            │ 時 │      │        ┌────────────┐│ (無橘色機器人)
│ 習 │                             │            │ 習 │ 歷史 │        │ 氣泡 1 ... ││
│    │                             │            │    │ 會話 │        └────────────┘│
│ ⚙  │                             │            │ ⚙  │      │ ┌────┐ ┌────────────┐│
│(頭)│🔔 ← 46px 圓框停靠 + 搖晃鈴鐺  │  平滑飛移   │ 🔔 │      │ │ 2.5│ │ 氣泡 2 ... ││
└────┴─────────────────────────────┘  ───────▶  └────┴──────┴─┤ D  ├─┴────────────┘│
                                      放大 148px              │ 惠惠│ [ 附加圖片/PDF ]
                                                              └────┴─[ 輸入框... 發送]
```

### 為什麼「單一共享 WebGL2 實例」是最優雅解法？
1. **視覺零割裂、真正有在對話的感覺**：從左下角飛到對話氣泡旁邊放大，角色眼神持續追蹤你的滑鼠，沒有重複的頭像與冰冷的機器人 icon 干擾視線。
2. **效能最佳化（永遠只開 1 顆主 WebGL2 Context）**：不會因為切頁反覆銷毀／重載 3MB `.iki` 貼圖，也不會在畫面上同時跑 2–3 顆 WebGL 畫布吃 GPU。
3. **文字絕不被擋住**：在桌面版（`md+`）聊天區內為左下角角色舞台保留獨立左側欄位（並附極簡收合鈕讓看長表格／程式碼時可一鍵縮回側欄）；側欄左下角於角色出勤時保留乾淨的鈴鐺按鈕（`z-40`），隨時能開通知抽屜。

---

## 二、資料夾結構與「未來無限擴展新表情」機制

```text
frontend/public/assets/avatar/
├── official/                       # 未來官方開源 .iki 角色（受 Git 追蹤）
│   └── .gitkeep
└── custom/                         # 個人自定義 .iki 角色（.gitignore 隔離，Docker 保留打包）
    ├── .gitkeep
    ├── README.md
    ├── megumin_final.iki           # ← 直接丟進來就自動偵測！
    └── megumin_final.meta.json     # 【選配】未來新增第 17+ 組表情想補充中文語意給 Decision 時才需放
```

* **零舊包干擾**：`avatarCatalog` Vite 外掛**只掃描 `.iki` 檔案**（支援直放 `custom/<name>.iki` 或子資料夾 `custom/<slug>/<name>.iki`），舊的純 WebP `custom/megumin/` 資料夾自動略過。
* **動態能力抽取**：外掛在 Node 端輕量讀取 `.iki` 頂層 JSON 的 `expressions[].id`、`motions[].id`、`loops[].id` 與 `ParamFx*` 清單寫進極小 `catalog.json`（不把貼圖塞進清單），前端工作室與第二輪後端 Decision Gate 4 皆動態吃這份清單——**未來新增任意新表情都零改碼自動解鎖**！

---

## 三、引擎版本雙軌切換（穩定版 `0.60.0` vs. 最新版線上預覽）

| 模式 | 載入來源 | 特點與安全網 |
| :--- | :--- | :--- |
| **穩定版（預設，`v0.60.0`）** | `package.json` `--save-exact` 鎖定本機套件 | 100% 離線可用、Docker 建置穩定、零外部依賴風險 |
| **最新版（線上預覽）** | 執行期動態載入 `esm.sh/@ikijs/engine@latest` ＋ `@ikijs/format@latest` | 6 秒逾時＋完整性校驗；若上游新版有 Bug 或無外網，**自動 Fail-Open 退回穩定版**並於設定頁顯示友善原因 |
| **一鍵升級本機穩定版** | `pnpm --dir frontend run upgrade:iki` | 測完最新版覺得滿意，一鍵把最新精確版本鎖進本機 `package.json` |

---

## 四、兩輪切片交付計畫

| 輪次 | 版本 | 範圍與核心產出 |
| :--- | :---: | :--- |
| **Round 1：`M15C-Iki-1`** | `v0.16.0` | ① 安裝精確版 `@ikijs/engine@0.60.0` & `@ikijs/format@0.60.0` ＋ 穩定／最新雙軌載入器<br>② 升級 `avatarCatalog` 只掃描 `.iki`（支援直放 `custom/megumin_final.iki`）＋ Nginx gzip / cache 優化<br>③ 實作 `IkiAvatarCanvas`（WebGL2、視線追蹤、`motion.update()` 後寫入 FX 與口型預留、自動暫停與釋放）＋ `AvatarFxOverlay`（外圍 `Zzz`/`♪`/`✨` 粒子）<br>④ 實作 **單實例飛移放大舞台（Sidebar ↔ Chat 左下角）** 並清除聊天頂部重複頭像與氣泡機器人圖示<br>⑤ 升級設定頁為 **2.5D 夥伴工作室**（16 表情 / 10 動作 / 4 循環 / 5 漫畫 FX 滑桿 / 對嘴遮罩測試滑桿 / 穩定與最新版切換鈕） |
| **Round 2：`M15C-Iki-2`** | `v0.16.1` | ① 後端新增 `decision/avatar_schemas.py` & `avatar_director.py`（Gate 4 表情與動作導演：System One ＋ Chat JSON ＋ 零成本啟發式降級）<br>② 新增 `GET/PUT /api/v1/decision/avatar-capabilities` 讓前端把目前 `.iki` 能力清單自動同步給後端（支援未來無限擴展新表情）<br>③ 串接 `agent/loop.py` SSE `event: avatar_cue` 與 `ProactiveMessageEvent` 讓惠惠每回完一句話就自動演出對應顏藝與動作<br>④ 設定頁 `DecisionGatePanel` 新增第 4 顆獨立開關「夥伴表情與動作導演」 |