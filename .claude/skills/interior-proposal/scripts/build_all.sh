#!/usr/bin/env bash
# 一鍵產出：3D 互動模型 HTML、SketchUp (.dae)、截圖、（選用）AI 渲染、提案簡報 .pptx
# 用法：bash build_all.sh project.json 輸出資料夾 [--render] [--only-model]
#   --render      用影像生成模型把人視角與鳥瞰截圖轉成寫實渲染圖（需要可連到 generativelanguage.googleapis.com）
#   --only-model  只產生 HTML 與截圖（調整座標時快速檢查用）
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJ="$(realpath "$1")"; OUT="$(realpath -m "$2")"; shift 2
RENDER=0; ONLY_MODEL=0
for a in "$@"; do case "$a" in --render) RENDER=1;; --only-model) ONLY_MODEL=1;; esac; done

ID=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1],encoding='utf-8'))['meta'].get('id','project'))" "$PROJ")
mkdir -p "$OUT/work"
[ -d "$HERE/node_modules/pptxgenjs" ] || (cd "$HERE" && npm install --silent)

echo "== 1/5 3D 模型 HTML"
python3 "$HERE/build_model.py" "$PROJ" "$OUT/${ID}_3D模型.html"

echo "== 2/5 截圖（平面、鳥瞰、人視角）與網格"
node "$HERE/capture.js" "$OUT/${ID}_3D模型.html" "$OUT/work"
[ "$ONLY_MODEL" = 1 ] && { echo "完成（只產生模型）：$OUT"; exit 0; }

echo "== 3/5 SketchUp（COLLADA .dae）"
python3 "$HERE/export_dae.py" "$OUT/work/scene_mesh.json" "$OUT/${ID}_SketchUp.dae"

if [ "$RENDER" = 1 ]; then
  echo "== 4/5 AI 寫實渲染"
  python3 "$HERE/render.py" "$PROJ" "$OUT/work" "$OUT/work/renders" --birdseye
  python3 "$HERE/render.py" "$PROJ" "$OUT/work" "$OUT/work/renders"
  mkdir -p "$OUT/${ID}_透視圖"; cp "$OUT/work/renders/"*.jpg "$OUT/${ID}_透視圖/" 2>/dev/null || true
else
  echo "== 4/5 略過 AI 渲染（簡報使用模型截圖）"
fi

echo "== 5/5 提案簡報"
R=(); [ -d "$OUT/work/renders" ] && R=(--renders "$OUT/work/renders")
node "$HERE/build_deck.js" "$PROJ" "$OUT/work" "$OUT/${ID}_提案簡報.pptx" "${R[@]}"
echo "完成：$OUT"
ls -1 "$OUT"
