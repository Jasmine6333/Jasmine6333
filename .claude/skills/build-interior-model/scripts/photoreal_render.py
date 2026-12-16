"""以 Blender Cycles 從場景 JSON 建立照片級室內渲染（真實光影、PBR 材質、Poly Haven 家具）。
用法：python photoreal_render.py scene.json 素材目錄 輸出目錄 --case 家具配置.py
      [--only 客廳,餐廳] [--res 1920x1080] [--samples 96] [--exposure 1.2]
      [--walk 路徑.json]  改為輸出第一人稱漫遊動畫影格（輸出目錄/frames/0001.png…），可中斷後續跑
路徑 JSON：{"fps":12,"lens":18,"keys":[{"t":秒,"eye":[x,y,z],"look":[x,y,z]},…]}，公尺；
相同位置連續兩鍵即停留。位置與視線以三次 Hermite 平滑插值，視線保持水平（兩點透視）。
素材目錄由 polyhaven_get.py 下載（tex/、models/、hdri/）。家具配置檔逐案撰寫，需定義：
  X(px), Y(py)    平面圖像素 → 公尺
  SKIP            場景 JSON 中要以真實家具取代、不直接建模的「家具設備」名稱關鍵字
  SMALL_ROOMS     需用 14mm 廣角的小空間名稱
  furnish()       放家具、浴室壁磚等（可用 boxm、boxp、cylm、cushion、door_fronts、asset、art_mat、tile_room）
  lights()        軌道燈、嵌燈、吊燈等（可用 spot、track）
參考範例：photoreal_case_example.py
"""
import bpy, bmesh, json, math, sys, glob, os
from mathutils import Vector, Matrix

argv = sys.argv[1:]
def opt(k, d=None):
    if k in argv:
        i = argv.index(k); v = argv[i + 1]; del argv[i:i + 2]; return v
    return d
CASE = opt('--case'); WALK = opt('--walk'); STEP = int(opt('--step', '1')); ONLY = opt('--only'); RES = opt('--res', '1920x1080'); SAMPLES = int(opt('--samples', '256'))
SCENE, PH, OUT = argv[:3]
spec = json.load(open(SCENE, encoding='utf-8'))
os.makedirs(OUT, exist_ok=True)

H = 2.8

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection

# ---------------- 材質 ----------------
MATS = {}
def tex_nodes(nt, name, scale, color_mul=None, rot=0.0, hue=None, sat=None, val=None):
    n = nt.nodes; l = nt.links
    tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / scale, 1 / scale, 1 / scale)
    mp.inputs['Rotation'].default_value = (0, 0, rot)
    geo = n.new('ShaderNodeNewGeometry'); l.new(geo.outputs['Position'], mp.inputs['Vector'])
    out = {}
    for k in ('diff', 'rough', 'nor'):
        f = glob.glob(f'{PH}/tex/{name}/{k}.*')
        if not f: continue
        im = n.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(f[0], check_existing=True)
        im.projection = 'BOX'; im.projection_blend = 0.25
        if k != 'diff': im.image.colorspace_settings.name = 'Non-Color'
        l.new(mp.outputs['Vector'], im.inputs['Vector']); out[k] = im
    return out

def pbr(key, tex=None, scale=1.0, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, tint=None, rot=0.0,
        coat=0.0, bright=1.0, bump=1.0, sheen=0.0):
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(key); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; l = nt.links
    b = n['Principled BSDF']
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Coat Weight'].default_value = coat
    if sheen: b.inputs['Sheen Weight'].default_value = sheen
    if tex:
        t = tex_nodes(nt, tex, scale, rot=rot)
        if 'diff' in t:
            src = t['diff'].outputs['Color']
            if tint or bright != 1.0:
                hs = n.new('ShaderNodeHueSaturation'); hs.inputs['Value'].default_value = bright
                hs.inputs['Saturation'].default_value = 1.0 if tint is None else tint[0]
                l.new(src, hs.inputs['Color']); src = hs.outputs['Color']
                if tint is not None and len(tint) > 1:
                    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
                    mx.inputs['Factor'].default_value = 1.0; mx.inputs[7].default_value = (*tint[1], 1)
                    l.new(src, mx.inputs[6]); src = mx.outputs[2]
            l.new(src, b.inputs['Base Color'])
        if 'rough' in t:
            mr = n.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = rough * 0.6
            mr.inputs['To Max'].default_value = min(1, rough * 1.4)
            l.new(t['rough'].outputs['Color'], mr.inputs['Value']); l.new(mr.outputs['Result'], b.inputs['Roughness'])
        if 'nor' in t:
            nm = n.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = bump
            l.new(t['nor'].outputs['Color'], nm.inputs['Color']); l.new(nm.outputs['Normal'], b.inputs['Normal'])
    MATS[key] = m; return m

def glass_mat(key='窗玻璃', reflect=0.08):
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; nt = m.node_tree; n = nt.nodes; l = nt.links
    n.remove(n['Principled BSDF']); o = n['Material Output']
    tr = n.new('ShaderNodeBsdfTransparent'); gl = n.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.02
    fr = n.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5
    mx = n.new('ShaderNodeMixShader'); l.new(fr.outputs[0], mx.inputs[0])
    l.new(tr.outputs[0], mx.inputs[1]); l.new(gl.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], o.inputs['Surface'])
    MATS[key] = m; return m

def emit_mat(key, color, strength):
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; nt = m.node_tree; n = nt.nodes
    n.remove(n['Principled BSDF']); e = n.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1); e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], n['Material Output'].inputs['Surface']); MATS[key] = m; return m

def art_mat(key, seed):
    """抽象水墨畫布（參考圖風格），程序紋理。"""
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; nt = m.node_tree; n = nt.nodes; l = nt.links
    b = n['Principled BSDF']; b.inputs['Roughness'].default_value = 0.8
    tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); mp.inputs['Location'].default_value = (seed, seed * 2, 0)
    l.new(tc.outputs['Object'], mp.inputs['Vector'])
    ns = n.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 1.6; ns.inputs['Detail'].default_value = 8
    ns.inputs['Distortion'].default_value = 1.2; l.new(mp.outputs[0], ns.inputs['Vector'])
    cr = n.new('ShaderNodeValToRGB'); e = cr.color_ramp
    e.elements[0].position = 0.38; e.elements[0].color = (0.02, 0.02, 0.025, 1)
    e.elements[1].position = 0.62; e.elements[1].color = (0.85, 0.85, 0.83, 1)
    mid = e.elements.new(0.5); mid.color = (0.25, 0.27, 0.29, 1)
    l.new(ns.outputs['Fac'], cr.inputs['Fac']); l.new(cr.outputs['Color'], b.inputs['Base Color'])
    MATS[key] = m; return m

M = {
    'wall': lambda: pbr('清水模牆', 'concrete_wall_006', 2.4, rough=0.85, bright=2.3, tint=(0.35,), bump=0.35),
    'ceil': lambda: pbr('清水模天花', 'concrete_wall_006', 2.4, rough=0.9, bright=1.3, tint=(0.3,), bump=0.3),
    'tvwall': lambda: pbr('深灰水泥板', 'brushed_concrete', 1.6, rough=0.8, bright=0.9, tint=(0.2,), bump=0.4),
    'floor': lambda: pbr('橡木地板', 'wood_floor', 2.0, rough=0.45, bump=0.6, coat=0.1, tint=(0.75,)),
    'floor_r': lambda: pbr('橡木地板轉向', 'wood_floor', 2.0, rough=0.45, bump=0.6, coat=0.1, tint=(0.75,), rot=math.pi / 2),
    'tile': lambda: pbr('深灰磚', 'grey_tiles', 1.2, rough=0.35, bright=1.3, tint=(0.15,), bump=0.25),
    'ctile': lambda: pbr('水泥磚', 'brushed_concrete', 1.4, rough=0.6, bright=1.15, tint=(0.25,)),
    'oak': lambda: pbr('橡木皮', 'oak_veneer_01', 1.0, rough=0.4, coat=0.15, bright=0.95),
    'walnut': lambda: pbr('胡桃木', 'smoked_walnut_veneer', 1.0, rough=0.35, coat=0.3, bright=0.55),
    'black': lambda: pbr('黑色烤漆木作', None, color=(0.025, 0.026, 0.028), rough=0.42),
    'iron': lambda: pbr('黑鐵', None, color=(0.03, 0.03, 0.032), rough=0.35, metal=1.0),
    'charcoal': lambda: pbr('炭灰木作', None, color=(0.07, 0.072, 0.075), rough=0.55),
    'sofa': lambda: pbr('炭灰布', 'poly_wool_herringbone', 0.25, rough=0.9, tint=(0.0, (0.13, 0.135, 0.145)), bump=0.5, sheen=0.4),
    'linen': lambda: pbr('白亞麻', 'rough_linen', 0.3, rough=0.85, tint=(0.0, (1.0, 0.98, 0.95)), bump=0.4, sheen=0.3),
    'greylinen': lambda: pbr('灰亞麻', 'rough_linen', 0.3, rough=0.85, tint=(0.0, (0.45, 0.45, 0.45)), bump=0.4, sheen=0.3),
    'leather': lambda: pbr('炭灰皮革', None, color=(0.05, 0.05, 0.052), rough=0.45, coat=0.1),
    'rug': lambda: pbr('羊毛地毯', 'poly_wool_herringbone', 0.6, rough=0.95, bright=1.25, tint=(0.1,), sheen=0.5),
    'counter': lambda: pbr('水泥檯面', 'brushed_concrete', 1.0, rough=0.5, bright=1.1, tint=(0.2,), coat=0.2),
    'steel': lambda: pbr('不鏽鋼', None, color=(0.75, 0.75, 0.75), rough=0.25, metal=1.0),
    'ceramic': lambda: pbr('白陶瓷', None, color=(0.92, 0.92, 0.9), rough=0.08, coat=0.5),
    'mirror': lambda: pbr('鏡面', None, color=(0.95, 0.95, 0.95), rough=0.01, metal=1.0),
    'screen': lambda: pbr('螢幕', None, color=(0.005, 0.005, 0.006), rough=0.05, coat=1.0),
    'hob': lambda: pbr('玻璃爐面', None, color=(0.01, 0.01, 0.01), rough=0.05, coat=1.0),
    'brass': lambda: pbr('黃銅', None, color=(0.75, 0.55, 0.3), rough=0.3, metal=1.0),
    'glass': lambda: glass_mat(),
    'shower': lambda: glass_mat('淋浴玻璃', 0.1),
}
def mat(k): return M[k]()

# ---------------- 幾何工具 ----------------
def mesh_obj(name, verts, faces, m, bevel=0.0, subsurf=0, smooth=False):
    c = [sum(v[i] for v in verts) / len(verts) for i in range(3)]
    verts = [(v[0] - c[0], v[1] - c[1], v[2] - c[2]) for v in verts]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); col.objects.link(o); o.location = c
    o.data.materials.append(m)
    if bevel:
        bv = o.modifiers.new('bevel', 'BEVEL'); bv.width = bevel; bv.segments = 3; bv.limit_method = 'ANGLE'
        bv.harden_normals = False
    if subsurf:
        ss = o.modifiers.new('sub', 'SUBSURF'); ss.levels = ss.render_levels = subsurf
    if smooth or bevel or subsurf:
        for p in me.polygons: p.use_smooth = True
    return o

BOXF = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
def boxm(name, x0, y0, x1, y1, z0, z1, m, bevel=0.0, subsurf=0):
    a, b = sorted((x0, x1)); c, d = sorted((y0, y1))
    v = [(a, c, z0), (b, c, z0), (b, d, z0), (a, d, z0), (a, c, z1), (b, c, z1), (b, d, z1), (a, d, z1)]
    return mesh_obj(name, v, BOXF, mat(m) if isinstance(m, str) else m, bevel, subsurf)
def boxp(name, px0, py0, px1, py1, z0, z1, m, **k):
    return boxm(name, X(px0), Y(py0), X(px1), Y(py1), z0, z1, m, **k)

def cylm(name, cx, cy, r, z0, z1, m, seg=32, bevel=0.0):
    v = [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z) for z in (z0, z1) for i in range(seg)]
    f = [list(range(seg - 1, -1, -1)), list(range(seg, 2 * seg))] + [[i, (i + 1) % seg, seg + (i + 1) % seg, seg + i] for i in range(seg)]
    return mesh_obj(name, v, f, mat(m) if isinstance(m, str) else m, bevel, smooth=True)

def cushion(name, x0, y0, x1, y1, z0, z1, m, r=0.05):
    """軟墊：圓角方塊（倒角 + 細分）。"""
    o = boxm(name, x0, y0, x1, y1, z0, z1, m, bevel=r)
    o.modifiers['bevel'].segments = 4
    ss = o.modifiers.new('sub', 'SUBSURF'); ss.levels = ss.render_levels = 1
    return o

def door_fronts(name, x0, y0, x1, y1, z0, z1, m, face, n, gap=0.004, handle=None):
    """櫃體：本體 + 正面分割門片（face 為 '+y' '-y' '+x' '-x'，座標為公尺）。"""
    boxm(name + '櫃體', x0, y0, x1, y1, z0, z1, m, bevel=0.002)
    t = 0.018
    horiz = face in ('+y', '-y')
    lo, hi = (x0, x1) if horiz else (y0, y1)
    lo, hi = min(lo, hi), max(lo, hi)
    w = (hi - lo) / n
    for i in range(n):
        a, b = lo + i * w + gap / 2, lo + (i + 1) * w - gap / 2
        if face == '+y': boxm(name + '門片', a, max(y0, y1), b, max(y0, y1) + t, z0 + gap, z1 - gap, m, bevel=0.0015)
        if face == '-y': boxm(name + '門片', a, min(y0, y1) - t, b, min(y0, y1), z0 + gap, z1 - gap, m, bevel=0.0015)
        if face == '+x': boxm(name + '門片', max(x0, x1), a, max(x0, x1) + t, b, z0 + gap, z1 - gap, m, bevel=0.0015)
        if face == '-x': boxm(name + '門片', min(x0, x1) - t, a, min(x0, x1), b, z0 + gap, z1 - gap, m, bevel=0.0015)
        if handle:
            hz0, hz1 = handle
            c = (a + 0.03) if i % 2 == 0 else (b - 0.03)
            if face == '+y': boxm('把手', c - 0.006, max(y0, y1) + t, c + 0.006, max(y0, y1) + t + 0.025, hz0, hz1, 'iron')
            if face == '-y': boxm('把手', c - 0.006, min(y0, y1) - t - 0.025, c + 0.006, min(y0, y1) - t, hz0, hz1, 'iron')
            if face == '+x': boxm('把手', max(x0, x1) + t, c - 0.006, max(x0, x1) + t + 0.025, c + 0.006, hz0, hz1, 'iron')
            if face == '-x': boxm('把手', min(x0, x1) - t - 0.025, c - 0.006, min(x0, x1) - t, c + 0.006, hz0, hz1, 'iron')

def asset(name, x, y, z=0.0, rot=0.0, scale=1.0, fit=None):
    """匯入 Poly Haven glTF，放到平面座標 (x,y)；rot 為繞 Z 旋轉（度）；fit=(軸,公尺) 依尺寸縮放。"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glob.glob(f'{PH}/models/{name}/*.gltf')[0])
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(name, None); col.objects.link(root)
    for o in new:
        if o.parent is None: o.parent = root
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    if fit: scale = fit[1] / (mx - mn)['xyz'.index(fit[0])]
    off = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
    for o in new:
        if o.parent is root: o.location -= off
    root.scale = (scale, scale, scale); root.rotation_euler = (0, 0, math.radians(rot)); root.location = (x, y, z)
    return root

# 浴室牆面磁磚（貼於室內側）
def tile_room(px0, py0, px1, py1, h=2.4, sides='nsew'):
    """浴室壁磚（貼室內側）；sides 只列沒有門的牆：n 北、s 南、e 東、w 西。"""
    t = 0.008
    x0, x1, y0, y1 = X(px0), X(px1), Y(py1), Y(py0)
    if 'w' in sides: boxm('壁磚', x0, y0, x0 + t, y1, 0, h, 'tile')
    if 'e' in sides: boxm('壁磚', x1 - t, y0, x1, y1, 0, h, 'tile')
    if 'n' in sides: boxm('壁磚', x0, y1 - t, x1, y1, 0, h, 'tile')
    if 's' in sides: boxm('壁磚', x0, y0, x1, y0 + t, 0, h, 'tile')
def spot(x, y, energy=60, size=0.05, angle=50, temp=(1.0, 0.82, 0.62), z=H - 0.02):
    L = bpy.data.lights.new('嵌燈', 'SPOT'); L.energy = energy; L.color = temp
    L.spot_size = math.radians(angle); L.spot_blend = 0.5; L.shadow_soft_size = size
    o = bpy.data.objects.new('嵌燈', L); col.objects.link(o); o.location = (x, y, z)
    cylm('燈筒', x, y, 0.04, z - 0.12, H, 'iron', seg=16)
    return o
def track(px0, py0, px1, py1, n, energy=160):
    x0, y0, x1, y1 = X(px0), Y(py0), X(px1), Y(py1)
    boxm('軌道', min(x0, x1) - .02, min(y0, y1) - .02, max(x0, x1) + .02, max(y0, y1) + .02, H - 0.04, H, 'iron')
    for i in range(n):
        t = (i + 0.5) / n; spot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, energy, z=H - 0.06)
# ---------------- 個案配置 ----------------
exec(open(CASE, encoding='utf-8').read(), globals())

# ---------------- 建築：牆、窗、地坪 ----------------
for o in spec['objects']:
    n = o['n']
    if o['l'] == '家具設備' and any(s in n for s in SKIP): continue
    if '淋浴玻璃' in n: continue
    if o['l'] == '地坪':
        if any(k in n for k in ('浴',)): m = 'tile'
        elif any(k in n for k in ('玄關', '廚房', '陽台')): m = 'ctile'
        elif any(k in n for k in ('次臥', '走道')): m = 'floor_r'
        else: m = 'floor'
    elif '玻璃' in n: m = 'glass'
    elif '鐵框' in n or '扶手' in n: m = 'iron'
    elif '封板' in n: m = 'oak'
    elif '電視壁面' in n: m = 'tvwall'
    else: m = 'wall'
    mesh_obj(n, [tuple(v) for v in o['v']], o['f'], mat(m))

# 天花板（含外露風管與軌道燈）
xs = [v[0] for o in spec['objects'] for v in o['v']]; ys = [v[1] for o in spec['objects'] for v in o['v']]
boxm('天花板', min(xs) - .2, min(ys) - .2, max(xs) + .2, max(ys) + .2, H, H + 0.15, 'ceil')
# 戶外地面（窗外看出去的樓下地面不可見；以 HDRI 天空為主）

furnish()

# ---------------- 燈光 ----------------
w = bpy.data.worlds.new('天空'); sc.world = w; w.use_nodes = True
nt = w.node_tree; env = nt.nodes.new('ShaderNodeTexEnvironment')
env.image = bpy.data.images.load(glob.glob(f'{PH}/hdri/*.hdr')[0])
mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord')
mp.inputs['Rotation'].default_value = (0, 0, math.radians(120))
nt.links.new(tc.outputs['Generated'], mp.inputs['Vector']); nt.links.new(mp.outputs[0], env.inputs['Vector'])
nt.links.new(env.outputs['Color'], nt.nodes['Background'].inputs['Color'])
nt.nodes['Background'].inputs['Strength'].default_value = 1.6

sun = bpy.data.objects.new('太陽', bpy.data.lights.new('太陽', 'SUN')); col.objects.link(sun)
sun.data.energy = 3.2; sun.data.angle = math.radians(1.5); sun.data.color = (1.0, 0.93, 0.82)
sun.rotation_euler = (math.radians(58), 0, math.radians(-75))   # 午後西曬

# 窗戶光門戶（portal）
for o in spec['objects']:
    if '玻璃' in o['n'] and o['n'].endswith('玻璃') and '淋浴' not in o['n'] and o['l'] == '牆體上段':
        vs = o['v']; xs_ = [v[0] for v in vs]; ys_ = [v[1] for v in vs]
        cx, cy = (min(xs_) + max(xs_)) / 2, (min(ys_) + max(ys_)) / 2
        wlen = max(max(xs_) - min(xs_), max(ys_) - min(ys_))
        L = bpy.data.lights.new('窗光門戶', 'AREA'); L.shape = 'RECTANGLE'; L.cycles.is_portal = True
        L.size = wlen; L.size_y = 1.4
        po = bpy.data.objects.new('窗光門戶', L); col.objects.link(po)
        po.location = (cx, cy, 1.5)
        vertical = (max(xs_) - min(xs_)) < (max(ys_) - min(ys_))
        # portal 朝室內
        inside = Vector((spec_cx := (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 1.5))
        d = Vector((1 if inside.x > cx else -1, 0, 0)) if vertical else Vector((0, 1 if inside.y > cy else -1, 0))
        po.rotation_euler = (-d).to_track_quat('Z', 'Y').to_euler()

lights()
for n_, x0_, y0_, x1_, y1_ in spec['rooms']:
    L = bpy.data.lights.new('天花補光', 'AREA'); L.shape = 'RECTANGLE'; L.size = (x1_ - x0_) * .7; L.size_y = (y1_ - y0_) * .7
    L.energy = 7 * (x1_ - x0_) * (y1_ - y0_); L.color = (1.0, 0.9, 0.78)
    o = bpy.data.objects.new('天花補光', L); col.objects.link(o); o.location = ((x0_ + x1_) / 2, (y0_ + y1_) / 2, H - 0.03)
    o.visible_glossy = False; o.visible_camera = False

# ---------------- 渲染設定 ----------------
sc.render.engine = 'CYCLES'; cy_ = sc.cycles
cy_.device = 'CPU'; cy_.samples = SAMPLES; cy_.use_adaptive_sampling = True; cy_.adaptive_threshold = 0.015
cy_.use_denoising = True; cy_.denoiser = 'OPENIMAGEDENOISE'
cy_.max_bounces = 8; cy_.diffuse_bounces = 4; cy_.glossy_bounces = 4; cy_.transparent_max_bounces = 16
cy_.caustics_reflective = False; cy_.caustics_refractive = False; cy_.sample_clamp_indirect = 8
w_, h_ = map(int, RES.split('x')); sc.render.resolution_x = w_; sc.render.resolution_y = h_
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.view_settings.exposure = float(opt('--exposure', '1.2'))
sc.render.threads_mode = 'AUTO'

cam = bpy.data.objects.new('相機', bpy.data.cameras.new('相機')); col.objects.link(cam); sc.camera = cam
cam.data.sensor_width = 36; cam.data.clip_start = 0.05
small = SMALL_ROOMS
def walk_frames(path):
    w = json.load(open(path, encoding='utf-8')); fps = w.get('fps', 12); K = w['keys']
    T = [k['t'] for k in K]
    def herm(key, t):
        P = [Vector(k[key]) for k in K]
        i = max(0, min(len(K) - 2, next((j for j in range(len(K) - 1) if T[j] <= t <= T[j + 1]), len(K) - 2)))
        def tan(j):
            if j == 0 or j == len(K) - 1 or P[j - 1] == P[j] or P[j + 1] == P[j]: return Vector((0, 0, 0))
            return (P[j + 1] - P[j - 1]) / (T[j + 1] - T[j - 1])
        h = T[i + 1] - T[i]; u = (t - T[i]) / h
        h00, h10, h01, h11 = 2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2
        return h00 * P[i] + h10 * h * tan(i) + h01 * P[i + 1] + h11 * h * tan(i + 1)
    n = int(T[-1] * fps) + 1; out = []; yaw0 = None
    for f in range(n):
        t = f / fps; e = herm('eye', t); l = herm('look', t); d = l - e
        yaw = math.atan2(d.y, d.x)
        if yaw0 is not None:
            while yaw - yaw0 > math.pi: yaw -= 2 * math.pi
            while yaw - yaw0 < -math.pi: yaw += 2 * math.pi
        yaw0 = yaw; out.append((e, yaw))
    return out, fps, w.get('lens', 18)

if WALK:
    frames, fps, lens = walk_frames(WALK)
    cam.data.lens = lens
    sc.render.fps = fps; sc.frame_start = 1; sc.frame_end = len(frames)
    for f, (e, yaw) in enumerate(frames, 1):
        cam.location = e; cam.rotation_euler = (math.radians(90), 0, yaw - math.pi / 2)
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
    sc.frame_step = STEP
    sc.render.use_persistent_data = True; sc.render.use_overwrite = False; sc.render.use_placeholder = True
    sc.render.filepath = os.path.join(OUT, 'frames', '####')
    print('WALK frames', len(frames), 'fps', fps, flush=True)
    bpy.ops.render.render(animation=True)
    sys.exit(0)

for i, v in enumerate(spec['views']):
    if ONLY and v['n'] not in ONLY.split(','): continue
    eye, tgt = Vector(v['eye']), Vector(v['target'])
    cam.location = eye; cam.rotation_euler = (tgt - eye).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 14 if v['n'] in small else 18
    # 兩點透視：垂直線保持垂直
    d = tgt - eye; d.z = 0; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam.data.shift_y = (tgt.z - eye.z) / max(d.length, 0.5) * 0.0  # 保持水平視線
    sc.render.filepath = os.path.join(OUT, f'{i + 1:02d}_{v["n"]}.png')
    bpy.ops.render.render(write_still=True)
    print('RENDERED', sc.render.filepath, flush=True)
if '--blend' in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'scene.blend'))
