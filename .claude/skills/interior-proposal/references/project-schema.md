# project.json 格式

一份 project.json 描述一個住宅案：建築、隔間、門窗、空間、家具、風格、人視角相機與簡報文字。
所有腳本都只讀這一份檔案。完整範例：`examples/C-201.json`（三房兩衛＋練琴空間，已實際跑過全流程）。

## 目錄
1. 座標系統
2. meta
3. style（風格）
4. building / columns / shafts / balconies
5. openingTypes / walls（門窗與牆）
6. floors / rooms
7. furniture（家具型別一覽）
8. storage / cameras
9. deck（簡報文字）

## 1. 座標系統
- 單位公尺。原點＝平面西南角柱外緣（或圖面上最西南的結構外緣），**X 向東、Y 向北**。
- 矩形一律寫成 `[x0, x1, y0, y1]`，且 x0 < x1、y0 < y1。
- 牆以**中心線**描述；外牆常見：柱 0.8、外牆 RC 0.15 置中於柱中心線 → 外牆中心線距柱外緣 0.4。
- 3D 中 Three.js 的 x = X、z = −Y；SketchUp 匯出時轉回 X 東、Y 北、Z 上。

## 2. meta
```json
"meta": {"id": "C-201", "title": "C-201 住宅", "date": "2026.12", "designer": "設計師或事務所名稱",
         "modelUrl": "（發布後填入 3D 模型網址；有值時簡報會放 QR Code）", "brief": "一句話需求摘要"}
```
`id` 會用在輸出檔名（`C-201_3D模型.html`、`C-201_SketchUp.dae`、`C-201_提案簡報.pptx`）。

## 3. style
| 欄位 | 用途 | 範例 |
|---|---|---|
| name | 面板與簡報副標 | "現代簡約．淺橡木 × 暖白" |
| wall | 牆面色 | "#f1ebe1" |
| floor | 木地板 HSL 與板寬 | {"h":32,"s":38,"l":62,"plank":0.2} |
| wood | 櫃體木皮底色 | "#cfb48d" |
| white / fabric / fabricLight / rug / metal / counter / stone | 家具白、沙發布、淺布、地毯、金屬、檯面、浴室石材 | hex |
| accent | 重點色（featureWall、書背點綴、北向箭頭） | "#7a2e2e" |
| background / exposure | 3D 背景色、曝光 | "#e2ded8", 0.82 |
| renderStyle / lighting | AI 渲染提示詞（英文較穩） | 見範例 |
| deck.font / deck.colors | 簡報字型與 12 個主題色（6 位 hex 不含 #） | 見範例 |

常見風格對照（起點，依業主調整）：
| 風格 | wall | floor (h,s,l) | wood | accent | 簡報 accent1/2 |
|---|---|---|---|---|---|
| 現代簡約．淺橡木 | #f1ebe1 | 32,38,62 | #cfb48d | 依需求 | C9A77C / 9C7A4E |
| 北歐 | #f4f3ef | 38,30,70 | #dcc6a2 | #7f9aa5 灰藍 | D8C3A0 / 7F9AA5 |
| 日式無印 | #eee8dc | 35,35,66 | #d6bf99 | #6b7d5c 抹茶綠 | CDB58E / 6B7D5C |
| 侘寂 | #e4ddd2 | 30,22,58 | #b9a184 | #8a6f5a 陶土 | B9A184 / 8A6F5A |
| 工業風 | #d9d6d1 | 25,30,40 | #8b6a4a | #2b2b2b 黑鐵 | 8B6A4A / 2B2B2B |
| 輕奢 | #f2efea | 30,15,55 | #a58c72 | #b08d57 香檳金 | B08D57 / 3E3A39 |
| 深木．胡桃 | #efe9e0 | 25,35,38 | #7b5a41 | 依需求 | 9C7A5C / 5B4332 |

## 4. building / columns / shafts / balconies
```json
"building": {"extent": [0, 11.8, 0, 10.9], "height": 3.3, "cut": 1.2, "columnSize": 0.8},
"columns": [[0,0], [4.2,0], [11.0,0, 0.8, 0.6]],      // 西南角 [x,y]，可加 [w,d] 覆寫尺寸
"shafts":  [[4.755, 5.55, 9.75, 10.50]],              // 管道間、RC 牆墩等實心塊
"balconies": [{"rect": [-0.725, 0.325, 6.95, 10.10], "open": "E"}]   // open＝貼建築那一側，不做女兒牆
```
`extent` 是樓板外框（結構外緣）；`height` 室內淨高；`cut` 剖切高度。
不規則平面（玄關外凸、廚房內縮）：`building.slab` 寫多個矩形取代 extent 當樓板，`floors.main` 也可寫多個矩形，避免牆外出現木地板。
`balconies[].open` 可寫多邊，例如 `"WS"`（西側貼室內、南側有門的工作陽台）。

## 5. openingTypes / walls
```json
"openingTypes": {
  "W1":  {"sill": 0.6, "h": 1.8, "glass": true, "panels": 2, "transom": 0.4},
  "DW1": {"sill": 0.1, "h": 2.3, "glass": true, "panels": 3},
  "D1":  {"sill": 0,   "h": 2.2},
  "d":   {"sill": 0,   "h": 2.1}                       // 室內門（未定義時預設就是這個）
},
"walls": [
  {"id": "EW-N1", "a": [0.8, 10.5], "b": [4.2, 10.5], "t": 0.15, "ops": [["W1", 1.80, 3.20]]},
  {"id": "IW-1",  "a": [0.40, 6.90], "b": [4.83, 6.90], "t": 0.12, "ext": 0.06, "ops": [["d", 1.60, 2.40]]}
]
```
- 牆只支援水平或垂直。`ops` 的起訖值沿牆方向（水平牆是 X、垂直牆是 Y），必須落在牆段內。
- `ext`：兩端各延伸（內隔間用 t/2 讓牆角接起來）。外牆在柱間斷開、從柱邊畫到柱邊。
- `glass: true` 會做玻璃與框；門只挖洞。開口需要不同高度時寫 `["d", s, e, 2.4]`。

## 6. floors / rooms
```json
"floors": {"main": [0.4, 11.4, 0.4, 10.5], "stone": [[3.49, 5.54, 7.90, 10.50]]},   // main 也可為 [[...],[...]]
"rooms": [{"name": "主臥房", "rects": [[0.40,3.49,6.90,10.50],[3.49,4.83,6.90,7.90]], "tagAt": [1.9, 7.5]}]
```
- 面積＝rects 加總（牆中心線計），自動換算坪（÷3.3058）。L 形空間用多個 rect。可用 `"area"` 直接指定。
- `tagAt`：簡報平面圖標籤位置（避免壓到家具）；`at`：3D 模型標籤位置。名稱含「陽台」的不在簡報平面上標示。

## 7. furniture
```json
{"type": "sofa", "rect": [7.99, 10.97, 0.71, 1.70], "face": "N", "label": "L型沙發", "opt": {"armL": false, "pillows": true}}
```
- `rect` 是家具在平面上佔的外框；`face` 是**家具正面朝向**（沙發面朝哪、櫃門朝哪、床尾朝哪）。
  face 為 E/W 時，寬度沿 Y、深度沿 X。
- `opt.mat` 可指定材質名稱：wall, wood, white, fabric, fabricL, black, gloss, steel, quartz, accent, stone…
- `opt.y`：離地高度（吊櫃以外的懸空物件）。

| type | 說明 | 常用 opt |
|---|---|---|
| sofa | 沙發／單椅（寬 < 1 m 即單椅） | armL, armR, back, pillows |
| coffeeTable, sideTable, rug, floorLamp, plant | 茶几、邊几＋桌燈、地毯、立燈、盆栽 | plant: s（縮放） |
| tvWall | 木格柵電視牆＋懸浮櫃＋電視 | — |
| featureWall | 重點色主牆＋矮櫃＋層板（accent 色） | — |
| table, chair, pendant | 餐桌、餐椅、線型吊燈 | — |
| counter | 一字型廚具（爐、水槽） | hobAt, sinkAt：爐／槽中心的平面座標（沿檯面長向） |
| upperCab, hood, fridge | 吊櫃（離地 1.5）、排油煙機、冰箱 | — |
| tallCab | 高櫃 | h, mat, niche（電器櫃） |
| wardrobe | 衣櫃 | h, mat |
| shoeCab | 到頂鞋櫃（下櫃＋燈槽＋上櫃） | h |
| bed, nightstand | 床（預設雙人）、床頭櫃 | bed: single |
| piano, pianoBench | 直立鋼琴、琴椅 | — |
| desk, officeChair | 書桌、辦公椅 | desk: lamp |
| wallBed | 掀床櫃 | h |
| shelf | 書櫃（含書） | h, mat, books:false |
| rack | 儲藏層架＋收納箱 | — |
| vanityDesk | 化妝台＋鏡＋圓凳 | — |
| toilet, vanity, shower, tub | 馬桶、浴櫃＋鏡、淋浴間、浴缸 | shower: side（側面玻璃） |
| washer, heater | 洗衣機、熱水器 | — |
| box | 通用方塊（沒有專屬造型時用） | h, mat |

需要新造型時，在 `assets/model_template.html` 的家具造型庫加一個 `function xxx(g, w, d, o)`
（正面＝+z、底＝0、寬 w 沿 x、深 d 沿 z），並加入 `BUILDERS`。

## 8. storage / cameras
```json
"storage": [{"name": "鞋櫃", "at": [6.66, 1.82]}],
"cameras": [{"id": "01_玄關", "room": "玄關", "eye": [5.75, 0.75], "look": [5.6, 4.5], "fov": 62,
             "desc": "英文描述：此視角看得到的牆、窗、家具與材質（給 AI 渲染）"}]
```
- `storage`：簡報「收納計畫」頁的編號標籤位置（平面座標）。
- `cameras`：人視角相機，眼高 1.5（可用 eyeHeight 覆寫）、注視高 1.3。`id` 同時是檔名與簡報引用名。
  相機放在門口或角落、朝房間對角看；小空間（衛浴、儲藏）用 70–75° 廣角、站在門口。

## 9. deck
| 欄位 | 頁面 |
|---|---|
| title, concept, subtitle, coverImage | 封面（coverImage＝camera id） |
| needs [{icon, text}], needsCaption, needsNotes | 業主需求（icon 用 react-icons/lu 名稱，如 LuPackage、LuTrees、LuSquare、LuMusic、LuBaby、LuDog、LuSun） |
| concept, conceptText, conceptImage, conceptNotes | 設計概念 |
| styleTitle, ratio [[名稱, %, 色]], moods [[camera id, 標籤]], styleCaption | 風格定位（色可寫主題槽名 accent1…/dk2 或 hex） |
| planCaption, planNotes | 平面配置（有 meta.modelUrl 會放 QR Code，否則放坪數） |
| storageHeadline, storageCaption | 收納計畫 |
| birdseyeCaption | 3D 鳥瞰 |
| perspectivePages [{title, layout, images, caption, notes}] | 空間透視，layout：grid（2–4 張）、bigLeft、bigRight（1 大＋最多 3 小） |
| materials [[名稱, 用途, 色]], materialsCaption | 材質與色彩計畫（最多 6 種） |
| closing, closingImage, steps | 結語與下一步 |

每頁文字原則：標題一行、說明一行（30 字內），細節放 notes（講者備註）。
