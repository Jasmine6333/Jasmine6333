#!/usr/bin/env python3
"""把 project.json 注入 3D 模型範本，產生單一 HTML 檔。

用法：python3 build_model.py project.json 輸出.html
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "model_template.html"

REQUIRED = ["meta", "style", "building", "walls", "rooms"]


def check(p):
    """抓出最常見的資料錯誤，讓錯誤在瀏覽器打開前就被看到。"""
    errs, warns = [], []
    for k in REQUIRED:
        if k not in p:
            errs.append(f"缺少欄位 {k}")
    ext = p.get("building", {}).get("extent")
    if not (isinstance(ext, list) and len(ext) == 4):
        errs.append("building.extent 必須是 [x0,x1,y0,y1]")
    types = set((p.get("openingTypes") or {}).keys()) | {"d"}
    for w in p.get("walls", []):
        a, b = w.get("a"), w.get("b")
        if not (a and b) or (abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6):
            errs.append(f"牆 {w.get('id')} 只支援水平或垂直：{a}→{b}")
            continue
        hor = abs(a[1] - b[1]) < 1e-6
        lo, hi = sorted([a[0], b[0]] if hor else [a[1], b[1]])
        for op in w.get("ops", []):
            if op[0] not in types:
                errs.append(f"牆 {w.get('id')} 的門窗型式 {op[0]} 未在 openingTypes 定義")
            if not (lo - 1e-6 <= op[1] < op[2] <= hi + 1e-6):
                warns.append(f"牆 {w.get('id')} 的開口 {op} 超出牆段 {lo}–{hi}")
    for f in p.get("furniture", []):
        r = f.get("rect", [])
        if len(r) != 4 or r[0] >= r[1] or r[2] >= r[3]:
            errs.append(f"家具 {f.get('type')} {f.get('label', '')} rect 需為 [x0<x1, y0<y1]：{r}")
        if f.get("face", "S") not in "NSEW":
            errs.append(f"家具 {f.get('type')} face 需為 N/S/E/W")
    return errs, warns


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    p = json.loads(src.read_text(encoding="utf-8"))
    errs, warns = check(p)
    for w in warns:
        print("注意：", w)
    if errs:
        for e in errs:
            print("錯誤：", e)
        sys.exit(1)
    meta, style = p["meta"], p["style"]
    title = f"{meta['title']} 3D 室內模型"
    search = (f"{meta['title']}的可互動 3D 室內模型，{style.get('name', '')}。可拖曳旋轉、縮放，切換透視與俯視、"
              f"剖切或全高牆體，並開關家具與空間標示；每個空間標出名稱與面積。")
    # </script> 不能出現在內嵌 JSON 裡
    data = json.dumps(p, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
    html = html.replace("__TITLE__", esc(title)).replace("__SEARCH__", esc(search)).replace("__PROJECT_JSON__", data)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
