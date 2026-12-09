#!/usr/bin/env python3
"""（選用）用影像生成模型把模型截圖轉成寫實渲染圖。

用法：python3 render.py project.json 截圖資料夾 輸出資料夾 [--ids 01_玄關,02_客廳] [--birdseye] [--size 2K]

- 人視角：讀 截圖資料夾/eye/<id>.png，依 cameras[].desc 與 style 組提示詞，存 輸出資料夾/<id>.jpg
- --birdseye：讀 截圖資料夾/birdseye.png，存 輸出資料夾/birdseye.jpg
- 透過 generativelanguage.googleapis.com（環境若已代管金鑰，x-goog-api-key 用佔位值即可）
沒有這個服務時，簡報會自動改用模型截圖，流程不會中斷。
"""
import base64
import io
import json
import os
import pathlib
import sys
import urllib.request

MODEL = os.environ.get("RENDER_MODEL", "gemini-3-pro-image")
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
KEY = os.environ.get("GEMINI_API_KEY", "dummy")

EYE = """Turn this 3D model screenshot into a photorealistic interior photograph taken at human eye level (1.5 m). Keep exactly the same camera position, angle, lens and composition.
STRICT: keep every wall, column, door opening, window and every furniture item in exactly the same position, size and shape as in the screenshot. Do not add, remove or move any wall, window, door or major furniture. Do not invent windows, doorways or corridors that are not visible in the screenshot. Ceiling height {H} m: render a flat warm-white ceiling with slim recessed downlights.
Style: {style}.
Lighting: {light}.
Room: {desc}
Architectural interior photography, realistic materials and textures, high detail, natural colors, no people, no text, no watermark. 16:9."""

BIRD = """Turn this 3D model screenshot into a photorealistic 3D isometric bird's-eye cutaway rendering of the whole apartment floor with the ceiling removed.
STRICT: keep every partition wall, column, door and window opening and every furniture item exactly where it is in the screenshot; do not add or remove any wall. Keep the same viewing angle, camera distance and framing: the apartment must fill the frame exactly as large as in the screenshot, do not zoom out or add empty margins. Walls are cut at the same height as in the screenshot.
Style: {style}. Soft natural daylight, realistic materials, gentle shadows, clean architectural visualization, no text labels, no watermark. 16:9, high resolution."""


def call(png, prompt, size):
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/png", "data": base64.b64encode(png).decode()}},
                                    {"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9", "imageSize": size}}}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
    d = json.load(urllib.request.urlopen(req, timeout=400))
    for p in d["candidates"][0]["content"]["parts"]:
        if "inlineData" in p:
            return base64.b64decode(p["inlineData"]["data"])
    raise RuntimeError("回應沒有圖片：" + str(d)[:300])


def save(img, path):
    try:
        from PIL import Image
        Image.open(io.BytesIO(img)).convert("RGB").save(path, quality=90)
    except ImportError:
        path.with_suffix(".png").write_bytes(img)


def main():
    a = sys.argv[1:]
    if len(a) < 3:
        sys.exit(__doc__)
    proj = json.loads(pathlib.Path(a[0]).read_text(encoding="utf-8"))
    shots, out = pathlib.Path(a[1]), pathlib.Path(a[2])
    out.mkdir(parents=True, exist_ok=True)
    ids = a[a.index("--ids") + 1].split(",") if "--ids" in a else None
    size = a[a.index("--size") + 1] if "--size" in a else "2K"
    st = proj["style"]
    style = st.get("renderStyle") or st.get("name", "")
    light = st.get("lighting", "soft natural daylight")
    H = proj["building"].get("height", 3.3)
    jobs = []
    if "--birdseye" in a:
        jobs.append(("birdseye", shots / "birdseye.png", BIRD.format(style=style)))
    if ids is not None or "--birdseye" not in a:
        for c in proj.get("cameras", []):
            if ids and c["id"] not in ids:
                continue
            jobs.append((c["id"], shots / "eye" / f"{c['id']}.png",
                         EYE.format(H=H, style=style, light=c.get("lighting", light), desc=c.get("desc", c.get("room", "")))))
    failed = []
    for name, src, prompt in jobs:
        for attempt in range(3):
            try:
                save(call(src.read_bytes(), prompt, size), out / f"{name}.jpg")
                print("ok", name)
                break
            except Exception as e:  # 網路或模型偶發錯誤：重試
                print("retry", name, e)
        else:
            failed.append(name)
    if failed:
        print("失敗（簡報會用模型截圖代替）：", ",".join(failed))


if __name__ == "__main__":
    main()
