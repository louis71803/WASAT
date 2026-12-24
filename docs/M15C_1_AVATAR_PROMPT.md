# Milestone 15C 美術資源與自動化產圖規格書（Asset Specification）

> **適用對象**：Stable Diffusion 產圖規劃、Antigravity「產圖 -> 自動檢查 -> 重畫」管線，以及後續 M15C 前端實作。  
> **核心理念**：**資料驅動（Manifest-Driven）＋ 官方／自定義雙層隔離**——前端由 Vite 外掛自動掃描 `official/`（開源內建）與 `custom/`（個人自定義／二創，受 `.gitignore` 隔離）下的所有角色與寵物包，完全依據各包的 `manifest.json` 動態載入，**不寫死圖檔數量**！

---

## 一、全域檔案與雙主題相容規範（必讀）

W.A.S.A.T. 同時有 **☀️ 暖陽淺色（底色 `#EFEAE0` / 卡片 `#FFFDF9`）** 與 **🌙 暖炭深色（底色 `#151311` / 卡片 `#211E1B`）** 兩種模式，所有美術資源必須遵守以下底層規格：

| 項目 | 統一標準 | 原因與防呆說明 |
| :--- | :--- | :--- |
| **檔案格式** | **透明背景 `WebP`（RGBA，品質 `88–92`）**<br>*(像素風小貓改用無損 `lossless=True`)* | 體積僅 PNG 的 1/4–1/3、支援完整半透明柔邊（Alpha Channel），載入速度極快 |
| **雙主題輪廓線防呆** | 角色與小貓線稿建議採用 **深暖褐（`#3A2E28`～`#4A3830`）**，小貓外圍可選擇性帶極細微柔光／貼紙邊 | 避免純黑細線在深炭模式隱形，也避免純白邊在淺米白卡片突兀；去背後禁止殘留白色鋸齒毛邊（White Halo） |
| **檔名規範** | 全小寫英文 + 底線 + 兩位數字（如 `walk_01.webp`） | 跨 Windows / Linux / Docker 零大小寫路徑踩坑 |
| **存放根目錄** | `frontend/public/assets/`（分層 `official/` 與 `custom/`） | 透過 Vite 自動掃描外掛產生 `catalog.json`，放入新包重整即自動解鎖，且 `custom/` 不會誤推公開 GitHub |

### 預定目錄結構（多角色／多花色雙層架構）

```text
frontend/public/assets/
├── avatar/
│   ├── official/                    # 未來官方開源原創角色包（受 Git 版本追蹤）
│   │   └── <char_slug>/
│   │       ├── manifest.json
│   │       └── ...
│   └── custom/                      # 個人自定義／二創角色包（由 .gitignore 隔離，不推 GitHub）
│       ├── README.md
│       └── megumin/                 # 範例：單一角色完整包
│           ├── manifest.json        # 頭像表情、眼動參數與狀態對照表
│           ├── default/             # 基準表情（完整 3 層眼動）
│           │   ├── base.webp        # 頭身、臉部、乾淨眼白（無瞳孔）
│           │   ├── pupils.webp      # 僅含雙眼瞳孔（透明底，置中平視）
│           │   └── overlay.webp     # 眼皮、睫毛、遮住眼眶的前瀏海（透明底）
│           ├── blink.webp           # 基準姿勢閉眼差分（單張，供隨機眨眼）
│           ├── happy.webp           # 單張扁平表情
│           ├── playful/             # 共用或獨立 3 層眼動資料夾
│           │   └── base.webp
│           └── ...
└── pets/
    ├── official/                    # 未來官方開源邊框小貓／寵物包（受 Git 追蹤）
    │   └── warm-ginger-cat/
    │       ├── manifest.json
    │       ├── walk_01.webp
    │       └── ...
    └── custom/                      # 個人自定義寵物花色包（受 .gitignore 隔離）
        └── <pet_slug>/
            └── ...
```

---

## 二、夥伴頭像規格（Companion Avatar ＋ 滑鼠眼動追蹤）

### 1. 畫布尺寸與圓形裁切安全區

* **畫布尺寸**：**`512x512` px**（正方形，1:1；前端在側邊欄以 `44px–56px` 圓形顯示，懸停或聊天／設定預覽可放大至 `96px–128px`，512px 在 2x–3x Retina 螢幕下非常銳利）。
* **構圖與圓形安全區（超重要）**：
  * 角色採 **大頭胸像／肩上特寫（Bust / Headshot，正面微偏或正正面）**。
  * 因為頭像會被裁切在 **`rounded-full` 圓形框** 裡，請確保：
    * **臉部中心** 落在畫布 `(X: 50%, Y: 48%)`。
    * **雙眼中心線** 落在畫布 **`Y = 44%–52%`**。
    * **帽子、呆毛、耳朵等關鍵特徵** 盡量留在內切圓（直徑約 `88%`）範圍內，避免被圓框切掉頭頂。
  * **背景處理**：推薦 **透明底（RGBA）**，讓前端能依照深淺主題或情緒自動鋪設柔和暖光背景底盤（如開心暖陶橘暈、專注鼠尾草綠暈、深夜暖琥珀暈）。

### 2. 滑鼠眼動追蹤技術：3 層疊圖法與「差分省工秘訣」

前端會把三個同尺寸（`512x512`）透明圖層精準重疊，並依滑鼠相對頭像的向量平滑平移中間的 `pupils.webp`（預設最大位移約畫布的 $\pm 1.5\%$～$2.2\%$，即在 `512px` 畫布上平移 `7–11 px`）：

```text
  [Layer 3: overlay.webp]  ← 最上層：上眼瞼、睫毛、垂落眼眶前的瀏海（遮住移動中的眼珠邊緣，才不會穿幫！）
  [Layer 2: pupils.webp]   ← 中間層：只有左右眼瞳孔與高光，原始位置為「正視正前方」，隨滑鼠平滑平移
  [Layer 1: base.webp]     ← 最底層：整個人物（含臉、耳朵、身體、衣服、以及塗成乾淨眼白的眼眶，無瞳孔！）
```

> **SD 自動化產圖省工大絕招（強烈推薦！）**：
> 1. **固定構圖差分法（Fixed-Pose Differential）**：先用 SD 抽到一張最滿意的基準圖 `default` 鎖定姿勢，後續所有表情用 **局部重繪（Inpaint 眉毛／嘴巴／臉紅／配件）** 產生！
>    - 好處：只要「頭與眼眶位置完全不跑位」，所有**睜眼表情都可以直接共用同一組 `overlay.webp`（甚至同一組 `pupils.webp`）**，你在 `manifest.json` 只要指定 `"inheritEyesFrom": "default"`，前端自動複用眼動層，產圖工作量直接砍掉 70%！
> 2. **混合雙模式支援（不強迫每張都拆 3 層）**：
>    - **閉眼表情**（`blink`、`sleepy`、`happy`、`break_breathe`）天然不需要眼動，直接給**單張扁平 `WebP`** 即可。
>    - 若某個睜眼表情一時來不及拆 3 層，先放單張扁平 `WebP` 前端也能正常顯示，之後補上 3 層資料夾立刻無縫升級！

### 3. 夥伴頭像完整表情清單（1:1 對應 W.A.S.A.T. 真實系統狀態）

#### Tier 1：核心必備（先畫這 8 組，整套系統就活起來了！）

| 表情 ID | 觸發時機（對應系統真實狀態） | 眼動需求 | 畫面建議與差分重點 |
| :--- | :--- | :---: | :--- |
| **`default`** | 平常待機、一般對話 | **3 層（必拆）** | 自然微笑、放鬆眼神正視前方（作為全套基準姿勢） |
| **`blink`** | 待機隨機自然眨眼（每 3–6 秒閃 120ms） | 單張閉眼 | **與 `default` 姿勢 100% 相同，僅雙眼自然閉合** |
| **`happy`** | 習慣打卡成功、記帳完成、正面回饋、早安 | 3 層 或 閉眼笑 | 眼睛彎彎笑眼（若畫成閉眼笑 `^_^` 免拆眼動超省事！） |
| **`thinking`** | Agent 思考中、呼叫工具中（SSE 串流期間） | 3 層 或 單張 | 歪頭或手指點下巴（`thinking_chin`）、眼神微斜 |
| **`sleepy`** | 深夜免打擾時段、系統長時間待機（含 `sleepy_yawn` / `sleepy_doze`） | 單張（半閉/閉眼） | 睡眼惺忪、揉眼／掩嘴打哈欠／安靜打瞌睡 |
| **`focused`** | 番茄鐘 `POMODORO` 專注倒數進行中 | 3 層（共用） | 認真專注眼神、微抿嘴 |
| **`caring`** | Decision Gate 偵測到 `tired_low` / `stressed`（討拍安慰） | 3 層（共用） | 溫柔微皺眉關懷、柔和安心微笑 |
| **`surprised`** | 預算超支警示、新提醒彈出、滑鼠突然戳頭像 | 3 層（共用） | 睜大眼、小驚訝嘴型、微泛紅 |

#### Tier 2：性格魅力與 20-20-20 護眼專屬（自動化管線推薦一次補齊！）

| 表情 ID | 觸發時機（對應系統真實狀態） | 眼動需求 | 畫面建議與差分重點 |
| :--- | :--- | :---: | :--- |
| **`playful`** | Decision Gate `playful` / 傲嬌嘴砲吐槽 | 3 層（共用） | 得意壞笑、單邊挑眉、自信滿滿 |
| **`shy`** | 被誇獎、連點頭像觸發互動彩蛋 | 3 層（共用） | 臉頰泛紅、眼神微飄 |
| **`happy_smile`** | 溫和微笑、日常問候 | 3 層（共用） | 睜眼溫和微笑 |
| **`disgusted`** | 連點頭像彩蛋 / 傲嬌吐槽嫌棄臉 | 單張 | 額頭暗影嫌棄神情 |
| **`break_water`** | M13C `BREAK_COMPANION` (`avatar_action: drink_water`) | 單張 | 拿著馬克杯／水杯喝水（直接陪你做 20-20-20 微休息！） |
| **`break_look_far`** | M13C `BREAK_COMPANION` (`avatar_action: look_far`) | 單張 | 望向遠方窗外放鬆眼睛 |
| **`break_stretch`** | M13C `BREAK_COMPANION` (`avatar_action: stretch`) | 單張 | 舉手伸懶腰、放鬆肩膀 |
| **`break_breathe`** | M13C `BREAK_COMPANION` (`avatar_action: breathe`) | 單張閉眼 | 閉眼微笑深呼吸 |

### 4. 單一角色包內 `manifest.json` 參考格式

```json
{
  "version": 1,
  "name": "Megumin",
  "canvasSize": 512,
  "defaultMood": "default",
  "eyeTracking": {
    "enabled": true,
    "maxShiftPx": 9,
    "smoothing": 0.16,
    "blinkMood": "blink",
    "blinkIntervalMs": [3200, 6800],
    "blinkDurationMs": 130
  },
  "moods": {
    "default": {
      "mode": "layered",
      "base": "default/base.webp",
      "pupils": "default/pupils.webp",
      "overlay": "default/overlay.webp"
    },
    "blink": {
      "mode": "flat",
      "image": "blink.webp"
    },
    "happy": {
      "mode": "flat",
      "image": "happy.webp"
    },
    "playful": {
      "mode": "layered",
      "base": "playful/base.webp",
      "inheritEyesFrom": "default"
    },
    "break_water": {
      "mode": "flat",
      "image": "break_water.webp"
    }
  }
}
```

---

## 三、邊框散步小貓精靈規格（Border Cat Pet — M15C-2）

### 1. 尺寸、貼地基準與方向鐵律

| 規則 | 強制規格 | 原因 |
| :--- | :--- | :--- |
| **單幀畫布尺寸** | **`128x128` px**（透明無損 `WebP` `lossless=True`） | 畫面實際顯示約 **`36px–48px`** 高（很小隻、療癒不擋字）；像素風無損壓縮最銳利 |
| **畫風建議** | **精緻像素風（Pixel Art）或簡潔 Q 版貼紙風**，1px `#3A2E28` 深暖褐外框 | 在 40px 迷你尺寸下剪影清晰、淺／深雙主題皆融洽 |
| **預設朝向鐵律** | **所有水平移動動作一律「面朝右方（`->`）」繪製** | 往左走時前端直接用 CSS `scaleX(-1)` 水平翻轉，**畫量直接省一半**！ |
| **嚴格貼地基準（Ground Line）** | **貓咪腳掌最底端必須緊貼畫布最底緣（`Y = height - 2px` 以內）** | 走在視窗底邊或卡片上邊框時，腳才不會「浮在半空中」或「沉進框裡」 |
| **水平置中基準** | 身體重心固定在 `X = 50%` | 切換動作與左右翻轉時不會瞬間跳格 |
| **幀儲存方式** | **單幀獨立檔（`walk_01.webp`, `walk_02.webp`...）** | 自動化檢查只要單獨重畫不合格的那 1 幀即可 |

### 2. 小貓動作清單（不限組數，完全資料驅動）

* **Tier 1（最小可愛閉環）**：`walk`（4–6 幀）、`idle`（2–4 幀）、`sleep`（2–4 幀）、`peek`（2–3 幀）。
* **Tier 2（互動驚喜組）**：`run`（4–6 幀）、`groom`（4 幀）、`stretch`（3–4 幀，同步 20-20-20 休息）、`surprised`（2–3 幀）、`happy`（2–4 幀）。
* **多花色擴充**：未來依同樣結構放於 `pets/official/<pet_slug>/` 或 `pets/custom/<pet_slug>/` 即可在設定頁自由換貓咪花色！

---

## 四、給自動化產圖管線的驗收標準（Auto-QA Rubric）

### 關卡 A：Python（Pillow / NumPy）硬性程式檢查
1. **尺寸與色彩模式**：必須為 `RGBA`；頭像嚴格 `512x512`，小貓嚴格 `128x128`。
2. **真透明背景檢核**：四個角落 `8x8` 區域平均 Alpha 必須 `== 0`；整體透明像素比例介於 `15%–85%`。
3. **頭像 3 層專屬檢核**：`pupils.webp` 非透明像素面積約 `0.5%–6%` 且對稱於眼線區；疊合後靜止置中不溢出眼眶。
4. **小貓貼地與置中檢核**：`height - max_y <= 3 px`，高度佔畫布 `65%–92%`。
5. **雙底色合成預覽圖**：貼在 `#EFEAE0`（淺米底）與 `#151311`（深炭底）左右對比，抓白邊與消失線稿。

### 關卡 B：VLM 視覺一致性檢查
1. **角色一致性**：髮色、瞳色、衣領或毛色斑紋與基準圖 100% 相同。
2. **差分對齊度（頭像）**：與 `default/base.webp` 臉型與頭身位置偏移不超過 2%。
3. **無怪異雜物與多肢體**：手指清晰、小貓四肢完整無雜點。
4. **縮圖可讀性（小貓）**：縮至 `42x42 px` 仍一眼辨識動作。