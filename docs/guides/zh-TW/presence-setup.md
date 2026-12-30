[English](../en/presence-setup.md) | [繁體中文](../zh-TW/presence-setup.md) · [← 返回首頁](../../../README.zh-TW.md)

# 宿主機在席偵測與 20-20-20 微休息指引

W.A.S.A.T. 內建零外部依賴的宿主機在席心跳代理（`tools/presence_agent.py`），搭配致敬 [Stretchly](https://github.com/hovancik/stretchly) 的醫學實證 **20-20-20 護眼與每小時伸展微休息引擎**。微休息觸發時，虛擬模擬器（與未來實體 HoloCubic）會即時切換至 **`BREAK_COMPANION`** 倒數陪做畫面。

---

## 1. 透明隱私聲明（絕非鍵盤側錄器）

`tools/presence_agent.py` 完全使用 **Python 3.11+ 標準函式庫**撰寫（全檔不到 300 行，隨時可直接檢視原始碼），嚴守最小隱私邊界：

- **僅讀取兩項作業系統狀態值：**
  1. `idle_sec` — 距離上次滑鼠或鍵盤操作的「閒置整數秒數」。
  2. `is_fullscreen` — 目前是否處於全螢幕應用程式／遊戲／簡報模式（布林值）。
- **絕不讀取的內容：** 絕不側錄鍵盤按鍵文字、滑鼠座標、視窗標題、執行程式清單或螢幕畫面。
- **資料流向與儲存：** 僅透過本機 HTTP POST 傳送至您自己的本機端點（預設 `http://127.0.0.1:3000/api/v1/presence/heartbeat` 或 `localhost`），且高頻心跳以獨立雙槽位（宿主機／瀏覽器）僅存於後端記憶體 `PresenceTracker`，絕不每 15 秒寫入 SQLite。

---

## 2. 在 W.A.S.A.T. 設定頁啟用引擎

1. 進入 W.A.S.A.T. → **系統設定 → AI 供應商連線設定 → 主對話 (`Chat`) → 主動陪伴與在席健康合併面板**。
2. 勾選 **啟用微休息與久坐健康引擎**。
3. 若會執行宿主機腳本，一併勾選 **啟用宿主機在席偵測**。
4. 點擊 **儲存設定**。您也可隨時按下 **💧 試跑微休息** 或 **🧘 試跑長休息**，立即在 VirtualCubic / HoloCubic（與網頁版柔和浮動提示）預覽 `BREAK_COMPANION` 陪做互動。

<!-- 📸 TODO Screenshot: ![主動陪伴與在席健康合併設定面板](../images/guide-presence-merged-panel.png) -->

---

## 3. 各作業系統啟動 `tools/presence_agent.py`

### 指令列參數一覽

| 參數 | 預設值 | 說明 |
| :--- | :--- | :--- |
| `--url` | `http://127.0.0.1:3000` | 本機 W.A.S.A.T. 服務網址（預設使用 IPv4 回環位址避免 Windows `localhost` IPv6 延遲；若為本地開發模式未走 Docker，請改用 `http://127.0.0.1:8000`）。 |
| `--interval` | `15` | 心跳回報間隔秒數（下限 `5` 秒）。 |
| `--device-id` | 本機主機名稱 | 顯示於在席狀態的裝置識別名稱。 |
| `--once` | `false` | 單次發送一筆心跳後即退出（成功回傳 `0`，連線失敗回傳 `1`）。 |

### Windows（Tier-1 實機支援）

透過 `ctypes` 直接呼叫 Windows 原生 `user32.GetLastInputInfo()` 與 `shell32.SHQueryUserNotificationState()`，不需額外 `pip install`。

- **最簡單一鍵啟動：** 雙擊專案根目錄的 **`start-wasat.bat`** 即會自動啟動 Docker 容器**並**以 `pythonw` 於背景靜默執行 `tools/presence_agent.py`（停止時雙擊 **`stop-wasat.bat`** 會一併關閉）。
- **開機自動啟動精靈：** 雙擊 **`tools/setup-presence-autostart.bat`** 即可一鍵建立或移除 Windows 開機啟動捷徑，無需手動建立。

1. **單次連通測試**（於 `WASAT` 專案根目錄執行）：
   ```powershell
   python tools/presence_agent.py --once
   echo $LASTEXITCODE
   ```
   *(成功時會印出 `[OK] Heartbeat accepted -> ...` 並回傳 `0`；於合併面板即可看見綠燈 `宿主機精準在席 (Windows)`。)*

2. **背景靜默常駐（無黑色命令列視窗，支援 `pythonw` 安全無輸出模式）：**
   ```powershell
   pythonw tools/presence_agent.py
   ```
   *(若直連開發後端，請加上 `--url http://127.0.0.1:8000`。)*

3. **手動設定開機啟動（`shell:startup`，`setup-presence-autostart.bat` 之替代方案）：**
   - 按下 `Win + R`，輸入 `shell:startup` 並按 Enter 開啟啟動資料夾。
   - 在資料夾內按右鍵 → **新增 → 捷徑**。
   - 目標位置（Target）填入：
     ```text
     pythonw.exe "<path-to-WASAT>/tools/presence_agent.py" --url http://127.0.0.1:3000
     ```
     *(請將 `<path-to-WASAT>` 替換為您本機實際的 WASAT 目錄路徑，或直接指定 Python 環境中的 `pythonw.exe`。)*
   - 命名為 `WASAT Presence Agent` 並完成建立。

### macOS / Linux（社群 Best-Effort 備援與瀏覽器自動降級）

- **macOS：** 透過 `ioreg -c IOHIDSystem` 解析 `HIDIdleTime`（`is_fullscreen` 預設為 `false`），可執行 `python3 tools/presence_agent.py` 或透過 `launchd` 常駐。
- **Linux（X11）：** 依序嘗試 `xprintidle` 與 `libXss.so.1`（`is_fullscreen` 預設為 `false`）；於 Wayland 或無桌面環境時自動優雅降級不崩潰。
- **瀏覽器活動自動降級（雙槽位優先權）：** 即使未執行宿主機腳本，只要瀏覽器開著 W.A.S.A.T. 頁面，前端也會自動發送輕量的 `source: "browser"` 活動心跳，讓微休息引擎開箱即可運作。當宿主機腳本運行中時，後端會給予宿主機槽位嚴格 60 秒優先權，確保網頁分頁絕不會覆蓋精準的作業系統在席狀態。

---

## 4. 醫學實證預設節奏與健康優先暫停開關

| 項目 | 預設值 | 運作行為 |
| :--- | :--- | :--- |
| **微休息（20-20-20 護眼法則）** | 每 `20` 分鐘休息 `20` 秒 | 提醒眺望 6 公尺遠處放鬆眼部睫狀肌並補水（零 LLM 消耗）。 |
| **長休息（每小時伸展）** | 每 `60` 分鐘休息 `5` 分鐘（`300` 秒） | 引導起身伸展肩頸、活動筋骨、遠離螢幕。 |
| **自然離席暫停門檻** | `120` 秒（`2` 分鐘） | 短暫離開座位時自動暫停累計久坐時間。 |
| **自然離席歸零門檻** | `300` 秒（`5` 分鐘） | 真正離席超過 5 分鐘（或超過 60 秒無心跳）時自動將連續在席計時歸零。 |
| **延後（Snooze）時間** | `5` 分鐘 | 手邊正在收尾時可一鍵延後本次休息。 |

### 健康優先可選暫停開關

- **全螢幕時暫停（`break_pause_during_fullscreen`）— 預設：`關閉（false）`**
  採「健康優先」原則，避免因長時間打遊戲或看影片而忽略護眼；若需要在簡報或觀影時嚴格防打擾，可於設定頁自行開啟。
- **番茄鐘期間暫停（`break_pause_during_pomodoro`）— 預設：`關閉（false）`**
  預設不因長時間專注而犧牲護眼與喝水；若希望極致心流完全不中斷，可自行勾選暫停。
- **外出行程自動靜默（`break_pause_during_away_schedule`）— 預設：`開啟（true）`**
  與時間線／Google 日曆行程守衛（以及選配 Decision Gate 3 O(1) 語意行程快取）聯動，當目前處於外出、運動或聚餐行程時自動靜默不打擾。
- **桌前提醒合併連通在席狀態：**
  主動陪伴規則中標記為 **僅限桌前（`desk_only`）** 的提醒（如喝水關懷）會整合即時在席狀態，離座時自動靜默不打擾；微休息觸發時亦可透過橋接器以夥伴人設語氣融入今日共享主串。

### HoloCubic / VirtualCubic `BREAK_COMPANION` 互動控制

微休息啟動時，68×46 mm 終端會進入 **`BREAK_COMPANION`** 畫面，顯示即時倒數進度條與角色陪做動作（`drink_water` / `look_far` / `stretch` / `breathe`）：

- **短按 `HOME`：** 標記 **已完成（`done`）** 並歸位回 `IDLE`。
- **短按 `RIGHT`：** **延後（`snooze`）** 預設 `5` 分鐘。
- **短按 `LEFT`：** **略過本次（`skip`）**。

<!-- 📸 TODO Screenshot: ![Virtual HoloCubic BREAK_COMPANION 陪做倒數畫面](../images/presence-cubic-break.png) -->

所有休息完成與略過紀錄皆會寫入獨立 **通知中心**（`source_type='break'`），並納入 30 天履約統計與夜間 L4 做夢覆盤。
