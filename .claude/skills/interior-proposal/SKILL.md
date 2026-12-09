---
name: interior-proposal
description: 室內設計提案一條龍：從平面圖素材（尺寸表、空間規劃表、需求清單）＋風格，產出可互動的 3D 網頁模型（HTML，可剖切/俯視/開關家具）、SketchUp 可匯入的 3D 檔（.dae）、人視角透視圖與鳥瞰圖，以及 16:9 提案簡報 .pptx。只要使用者給了住宅或店面的平面圖/尺寸圖/空間需求，並提到 3D 模型、SketchUp、透視圖、鳥瞰、提案簡報、設計提案、室內設計 PPT 任何一項，就使用這個 skill，即使只要求其中一部分（例如「把這張平面圖做成 3D」）。
---

# 室內設計提案：平面圖 → 3D 模型 → SketchUp → 簡報

輸入只有兩樣：**今天的素材**（平面尺寸圖、空間規劃/需求表、業主額外需求）與**風格**（例如「現代簡約，淺橡木地板、暖白牆面，暗紅點綴」）。
輸出（檔名以 `meta.id` 開頭，放在使用者的工作目錄）：

| 檔案 | 內容 |
|---|---|
| `<id>_3D模型.html` | 單一 HTML，Three.js 從 CDN 載入；拖曳旋轉、透視/俯視、剖切 1.2 m/全高、家具與標示開關，每個空間標名稱與面積（m²、坪） |
| `<id>_SketchUp.dae` | COLLADA，SketchUp「檔案 > 匯入」；公尺、Z 軸朝上、依「site / architecture / furniture/每件家具」分組、材質已命名上色 |
| `<id>_透視圖/` | （有 AI 渲染時）每個空間的人視角寫實透視圖＋鳥瞰圖 |
| `<id>_提案簡報.pptx` | 約 12 頁：封面、業主需求、設計概念、風格定位、平面配置（含 3D 模型 QR Code）、收納計畫、3D 鳥瞰、空間透視 ×3、材質色彩、結語 |

整個流程的核心是一份 **project.json**：所有腳本都只讀它。你的主要工作是把圖面正確轉成這份資料，其餘交給腳本。
格式見 `references/project-schema.md`；完整可運作的範例是 `examples/C-201.json`——先讀範例再寫新的，照它的結構改最快。

## 流程

### 1. 讀素材 → 座標表（先給使用者確認）
從圖面讀出並整理成表格（單位 m，原點＝西南角柱外緣，X 向東、Y 向北）：
1. 柱位（西南角座標、尺寸）
2. 牆（外牆、內隔間的中心線起訖、厚度）
3. 門窗（所在牆、起訖、窗台高、高度、型式）
4. 空間（範圍、面積、坪數）
5. 家具（位置、尺寸、正面朝向）

圖上沒標尺寸、靠比例或常規推估的數值標註「估算」。順手檢查衝突（門開在家具上、窗被管道間擋住、餐桌壓到主牆…），列出你的修正建議。
**停下來請使用者確認座標表**再往下做——後面所有圖面都從這張表長出來，這時改最便宜。

素材不足時（例如只有需求清單沒有尺寸），說明缺什麼並提出合理假設讓使用者同意，不要默默編造尺寸。

### 2. 寫 project.json
在工作目錄建立 `<id>.json`（以 `examples/C-201.json` 為範本）：
- 建築、牆、門窗、空間、家具：照確認過的座標表填。家具挑 schema 裡最接近的 `type`，沒有就用 `box`。
- **風格 → style**：把使用者的風格描述換成色值（schema 有常見風格對照表），accent 放業主指定的重點色。`renderStyle`/`lighting` 用英文寫，AI 渲染比較穩。
- **cameras**：每個主要空間一台人視角相機（站在門口或角落、看向房間對角）；`desc` 用英文寫這個視角看得到的牆、窗、家具與材質。
- **storage**：每處收納的位置（簡報收納頁用）。
- **deck**：設計概念（一句、10 字內的主題詞＋一句 30 字內說明）、業主需求關鍵字、色彩比例、材質 5 種、各頁一行說明。文字原則：每頁一個重點、說明不超過一行，細節寫進 notes。

### 3. 先出模型、看截圖、修資料
```bash
bash <skill>/scripts/build_all.sh <id>.json <輸出資料夾> --only-model
```
（第一次會在 scripts/ 內 `npm install`；需要 Playwright 的 Chromium，雲端環境已內建。）
然後**看圖**：`work/overview.png`（斜俯視含標示）、`work/plan.png`（正俯視）、`work/eye/*.png`（人視角）。檢查：
- 牆角是否接好、門窗位置與圖面一致、沒有牆擋住門。
- 家具沒有互相穿插、沒有穿牆、朝向正確（沙發面向電視、床頭靠牆）。
- 人視角畫面有看到該空間的重點；被牆擋住或只拍到牆就移動相機（`eye`/`look`/`fov`）。
- 腳本列出的「頁面訊息」：未知家具型別、未定義門窗型式都要處理。
改 project.json → 重跑，直到乾淨。這一步通常要 1–3 輪，值得花時間：後面的 SketchUp、透視圖、簡報全部繼承它。

### 4. 完整產出
```bash
bash <skill>/scripts/build_all.sh <id>.json <輸出資料夾> [--render]
```
- 不加 `--render`：簡報的透視/鳥瞰用模型截圖，幾分鐘完成，適合內部討論。
- 加 `--render`：用影像生成模型（`generativelanguage.googleapis.com`，環境代管金鑰時不需設定）把截圖轉寫實圖，約 1 分鐘一張。提示詞要求「牆、窗、門、家具位置不變」，但 AI 仍可能在小空間多畫窗或走道——逐張檢查，不對的把 `desc` 寫得更嚴格（"do NOT invent any window…"）或換相機位置後單張重跑：
  `python3 scripts/render.py <id>.json <輸出>/work <輸出>/work/renders --ids 07_公共衛浴`
  然後只重建簡報：`node scripts/build_deck.js <id>.json <輸出>/work <輸出>/<id>_提案簡報.pptx --renders <輸出>/work/renders`
- 沒有網路或服務不可用時，render.py 會回報失敗，簡報自動退回截圖，流程不中斷。也可以讓使用者自備渲染圖：放進 `work/renders/<camera id>.jpg`（鳥瞰為 `birdseye.jpg`）再重建簡報。

### 5. 簡報檢查
有 pptx skill 時用它的 `validate.py` 驗證，並轉 PDF 看縮圖：文字不溢出、平面圖上的空間標籤與收納標籤不互相重疊（重疊就調 `rooms[].tagAt` 或 `storage[].at`）、透視圖標籤對得上空間。

### 6.（選用）發布 3D 模型＋QR Code
若環境有發布網頁的工具（例如 claude-artifacts 的 publish_files），把 `<id>_3D模型.html` 以 `index.html` 發布，網址填入 `meta.modelUrl`，重建簡報——平面配置頁就會出現可點擊的 QR Code。提醒使用者：發布後預設只有自己看得到，要在平台上開啟分享，業主掃碼才看得到。沒有發布工具時，HTML 可直接寄給業主用瀏覽器開啟（需連網載入 Three.js）。

## 交付時告訴使用者
- 各檔案位置與用途；SketchUp 用「檔案 > 匯入 > COLLADA (*.dae)」開啟，匯入後可用「合併共面」整理三角面邊線。.dae 是 SketchUp 原生支援的交換格式，若需要 .skp，匯入後另存即可。
- 哪些尺寸是「估算」、你做了哪些衝突修正。
- AI 透視圖是示意，細節（燈具、擺飾、窗外景）可能與模型略有出入；以 3D 模型與平面為準。
- 簡報字型預設微軟正黑體（`style.deck.font` 可改）。

## 檔案
- `scripts/build_all.sh` — 一鍵流程（模型 → 截圖 → .dae →〔渲染〕→ 簡報）
- `scripts/build_model.py` — project.json 注入 `assets/model_template.html`，含資料檢查
- `scripts/capture.js` — Playwright 截圖（overview、birdseye、plan＋標籤座標、人視角）與網格匯出
- `scripts/export_dae.py` — 網格 → COLLADA
- `scripts/render.py` — （選用）AI 寫實渲染
- `scripts/build_deck.js` — pptxgenjs 結構化簡報（主題色、版面、章節、講者備註）
- `references/project-schema.md` — project.json 全欄位、家具型別、風格色彩對照
- `examples/C-201.json` — 完整範例（三房兩衛＋練琴空間，現代簡約淺橡木＋暗紅）
