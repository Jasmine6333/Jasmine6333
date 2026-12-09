#!/usr/bin/env python3
"""把 capture.js 匯出的 scene_mesh.json 轉成 COLLADA (.dae)，SketchUp 用「檔案 > 匯入」開啟。

用法：python3 export_dae.py scene_mesh.json 輸出.dae

- 單位：公尺（<unit meter="1">），Z 軸朝上，原點＝平面座標原點（西南角柱外緣）
- 分組：site（樓板/地坪/陽台）、architecture（牆柱門窗）、furniture/每件家具各一組
- 材質：依模型材質命名（wall、floor、wood、accent…），玻璃帶透明度
SketchUp 匯入時勾選「合併共面」可減少多餘的三角面邊線。
"""
import json
import sys
from xml.sax.saxutils import escape


def rgb(hexs):
    h = hexs.lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def safe_id(s):
    return "".join(c if c.isalnum() or c in "_-" else "_" for c in s)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    out = sys.argv[2]
    mats = data["materials"]
    mid = {k: f"m{i}_{safe_id(k)}" for i, k in enumerate(mats)}

    w = []
    a = w.append
    a('<?xml version="1.0" encoding="utf-8"?>\n')
    a('<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">\n')
    a(f'<asset><contributor><authoring_tool>interior-proposal skill</authoring_tool></contributor>'
      f'<title>{escape(data.get("title", ""))}</title><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n')

    a("<library_effects>\n")
    for k, m in mats.items():
        r, g, b = rgb(m["hex"])
        op = m.get("opacity", 1)
        tr = f'<transparent opaque="A_ONE"><color>1 1 1 {op:.3f}</color></transparent><transparency><float>1</float></transparency>' if op < 1 else ""
        a(f'<effect id="{mid[k]}-fx"><profile_COMMON><technique sid="c"><lambert>'
          f'<diffuse><color>{r:.4f} {g:.4f} {b:.4f} 1</color></diffuse>{tr}</lambert></technique></profile_COMMON></effect>\n')
    a("</library_effects>\n<library_materials>\n")
    for k in mats:
        a(f'<material id="{mid[k]}" name="{escape(k)}"><instance_effect url="#{mid[k]}-fx"/></material>\n')
    a("</library_materials>\n<library_geometries>\n")

    nodes = {}
    for i, m in enumerate(data["meshes"]):
        gid = f"g{i}"
        p, idx = m["positions"], m["indices"]
        pos = " ".join(f"{v:g}" for v in p)
        a(f'<geometry id="{gid}"><mesh><source id="{gid}-p"><float_array id="{gid}-pa" count="{len(p)}">{pos}</float_array>'
          f'<technique_common><accessor source="#{gid}-pa" count="{len(p) // 3}" stride="3">'
          f'<param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>'
          f'<vertices id="{gid}-v"><input semantic="POSITION" source="#{gid}-p"/></vertices>'
          f'<triangles material="mat" count="{len(idx) // 3}"><input semantic="VERTEX" source="#{gid}-v" offset="0"/>'
          f'<p>{" ".join(map(str, idx))}</p></triangles></mesh></geometry>\n')
        nodes.setdefault(m["node"], []).append((gid, mid[m["material"]]))
    a("</library_geometries>\n")

    # 階層：furniture/01_sofa → furniture 群組底下的子群組
    tree = {}
    for name, geos in nodes.items():
        parts = name.split("/")
        cur = tree
        for pt in parts[:-1]:
            cur = cur.setdefault(pt, {})
        cur.setdefault(parts[-1], {})["__geo__"] = geos

    def emit(name, sub, depth):
        nid = f"n{len(w)}"
        a(f'<node id="{nid}" name="{escape(name)}">')
        for gid, mm in sub.get("__geo__", []):
            a(f'<instance_geometry url="#{gid}"><bind_material><technique_common>'
              f'<instance_material symbol="mat" target="#{mm}"/></technique_common></bind_material></instance_geometry>')
        for k, v in sub.items():
            if k != "__geo__":
                emit(k, v, depth + 1)
        a("</node>\n")

    a('<library_visual_scenes><visual_scene id="scene" name="scene">\n')
    for k, v in tree.items():
        emit(k, v, 0)
    a('</visual_scene></library_visual_scenes>\n<scene><instance_visual_scene url="#scene"/></scene>\n</COLLADA>\n')
    with open(out, "w", encoding="utf-8") as f:
        f.write("".join(w))
    tris = sum(len(m["indices"]) // 3 for m in data["meshes"])
    print(f"wrote {out}: {len(data['meshes'])} parts, {tris} triangles, {len(mats)} materials")


if __name__ == "__main__":
    main()
