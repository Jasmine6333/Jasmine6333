"""將公尺制場景輸出為互動網頁與 SketchUp 原生檔。"""
import argparse
import base64
import html
import json
import math
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from openskp import create, SkpFile

def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).replace('<',r'\u003c')

EYE_HEIGHT, LOOK_HEIGHT = 1.6, 1.15

def eye_views(spec, rooms):
    """每個空間一組人視角：預設站在最靠近整層中心、且未被高家具或牆擋住的角落（內縮），看向對角。
    場景 JSON 可用 views 覆寫：[{"n":名稱,"eye":[x,y,z],"target":[x,y,z]}]，單位公尺。"""
    if 'views' in spec:
        views = spec['views']
        for v in views:
            assert v['n'] and len(v['eye']) == 3 and len(v['target']) == 3 and v['eye'] != v['target']
        return views
    cx = (min(r[1] for r in rooms) + max(r[3] for r in rooms)) / 2
    cy = (min(r[2] for r in rooms) + max(r[4] for r in rooms)) / 2
    blocks = []  # 高過 1 公尺、會擋住眼睛的家具與牆的平面外框
    for o in spec['objects']:
        if o['l'] in ('家具設備', '牆體下段', '牆體上段') and max(v[2] for v in o['v']) > 1:
            xs, ys = [v[0] for v in o['v']], [v[1] for v in o['v']]
            blocks.append((min(xs) - .15, min(ys) - .15, max(xs) + .15, max(ys) + .15))
    free = lambda px, py: not any(a < px < A and b < py < B for a, b, A, B in blocks)
    views = []
    for name, x, y, X, Y in rooms:
        ix, iy = min(.45, (X - x) / 4), min(.45, (Y - y) / 4)
        corners = sorted(((ex, ey) for ex in (x + ix, X - ix) for ey in (y + iy, Y - iy)),
                         key=lambda e: (e[0] - cx) ** 2 + (e[1] - cy) ** 2)
        ex, ey = next((e for e in corners if free(*e)), corners[0])
        tx, ty = x + X - ex, y + Y - ey
        views.append({'n': name, 'eye': [round(ex, 3), round(ey, 3), EYE_HEIGHT], 'target': [round(tx, 3), round(ty, 3), LOOK_HEIGHT]})
    return views

def export(spec, prefix, three=None):
    objects, rooms = spec['objects'], spec['rooms']
    assert objects and rooms, '缺少物件或空間'
    row_data = []
    for name, x, y, X, Y in rooms:
        assert x < X and y < Y
        row_data.append([name,x,-Y,X,-y])
    model = create()
    materials = {}
    for o in objects:
        rgb, opacity = o['c'], o.get('opacity',1)
        assert re.fullmatch('[0-9a-fA-F]{6}',rgb) and 0 < opacity <= 1
        assert all(len(v)==3 and all(math.isfinite(n) for n in v) for v in o['v'])
        key=(rgb,opacity)
        if key not in materials:
            materials[key]=model.add_material(o.get('material','材質')+' '+rgb+' '+str(opacity),[*bytes.fromhex(rgb),255],opacity=opacity)
    layers={name:model.add_layer(name,hidden=name=='牆體上段') for name in dict.fromkeys(o['l'] for o in objects)}
    for i,o in enumerate(objects,1):
        mat=materials[o['c'],o.get('opacity',1)]
        with model.add_group(f"{o['n']} {i}", layer=layers[o['l']]) as group:
            for face in o['f']:
                assert len(set(face))>=3 and all(0<=j<len(o['v']) for j in face)
                group.add_face([tuple(n/.0254 for n in o['v'][j]) for j in face],material=mat,back_material=mat)
    axes=list(zip(*(p for o in objects for p in o['v'])))
    target=tuple((min(a)+max(a))/.0508 for a in axes)
    span=math.sqrt(sum((max(a)-min(a))**2 for a in axes))/.0254
    for name,offset,cut in [('剖切鳥瞰',(.4,-1,1),True),('平面俯視',(0,0,1),True),('完整牆高',(.4,-1,1),False)]:
        eye=tuple(a+span*b for a,b in zip(target,offset))
        model.add_scene(name,eye,target,up=(0,1,0) if offset==(0,0,1) else None,perspective=False,ortho_height=1.15*span,hidden_layers=[layers['牆體上段']] if cut and '牆體上段' in layers else [])
    views=eye_views(spec,rooms)
    for v in views:
        model.add_scene('人視角－'+v['n'],tuple(n/.0254 for n in v['eye']),tuple(n/.0254 for n in v['target']),perspective=True,fov=60)
    template=(Path(__file__).resolve().parents[1]/'assets/viewer.html').read_text()
    replacements={'TITLE':html.escape(spec['title']),'STYLE':html.escape(spec['style']),'NOTE':html.escape(spec['note']),'OBJECTS':encode(objects),'ROOMS':encode(row_data),'VIEWS':encode(views)}
    output=re.sub(r'__(TITLE|STYLE|NOTE|OBJECTS|ROOMS|VIEWS)__',lambda m:replacements[m[1]],template)
    if three:  # 將 Three.js 內嵌為 data URL，網頁離線也能開
        data=lambda f:'data:text/javascript;base64,'+base64.b64encode((Path(three)/f).read_bytes()).decode()
        imports={'three':data('build/three.module.js'),'three/addons/controls/OrbitControls.js':data('examples/jsm/controls/OrbitControls.js')}
        output=re.sub(r'<script type="importmap">.*?</script>',lambda m:'<script type="importmap">'+json.dumps({'imports':imports})+'</script>',output,flags=re.S)
    prefix.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=prefix.parent) as tmp:
        skp=Path(tmp)/'model.skp';model.save(str(skp))
        assert len(SkpFile.open(str(skp)).parse().definitions)==len(objects),'原生檔回讀失敗'
        web=Path(tmp)/'model.html';web.write_text(output,encoding='utf-8')
        for f in [web,skp]:f.replace(prefix.parent/(prefix.name+f.suffix))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene',type=Path);p.add_argument('prefix',type=Path)
    p.add_argument('--three',type=Path,help='本機 three@0.160.1 套件目錄；提供時內嵌 Three.js，網頁可離線開啟')
    args=p.parse_args();export(json.loads(args.scene.read_text(encoding='utf-8')),args.prefix,args.three)
