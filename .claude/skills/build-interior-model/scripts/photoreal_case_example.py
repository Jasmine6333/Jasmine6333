"""個案家具配置：工業風兩房（平面圖像素座標）。供 photoreal_render.py --case 使用。"""
S = 0.9 / 105; OX, OY = 326, 234
def X(px): return (px - OX) * S
def Y(py): return -(py - OY) * S
SMALL_ROOMS = ('主浴', '客浴', '玄關', '陽台', '更衣室', '廚房')
SKIP = ('雙人床', '床頭板', '床頭櫃', '地毯', '玻璃茶几', '茶几', 'L 型沙發', '沙發', '落地燈', '餐桌', '餐椅', '吊燈',
        '電視', '收納', '拉門衣櫃', '鞋櫃', '大門', '廚具', '水槽', '爐台', '電器高櫃', '神桌', '洗手檯', '檯面', '馬桶',
        '主浴鏡', '邊櫃', '臥榻', '半開放書櫃', '標準雙人床', '淋浴玻璃')

def furnish():
    tile_room(879, 257, 1066, 567, sides='new')
    tile_room(1079, 306, 1282, 501, sides='new')
    tile_room(1079, 257, 1181, 306, sides='nw')

    # ---------------- 家具 ----------------
    # 主臥
    def bed(px0, py0, px1, py1, head_py, duvet='linen', throw='greylinen'):
        x0, x1 = X(px0), X(px1); yt, yb = Y(py0), Y(py1)  # yt 床頭（北），yb 床尾
        boxm('床架', x0, yb, x1, yt - 0.06, 0.08, 0.3, 'sofa', bevel=0.02)
        boxm('床腳', x0 + .05, yb + .05, x1 - .05, yt - .1, 0, 0.08, 'iron')
        cushion('床頭板', x0 - .02, yt - 0.08, x1 + .02, yt, 0.1, 1.15, 'sofa', r=0.03)
        cushion('床墊', x0 + .03, yb + .03, x1 - .03, yt - .08, 0.3, 0.52, 'linen', r=0.04)
        cushion('被子', x0 + .0, yb + .0, x1 - .0, yt - .55, 0.42, 0.58, duvet, r=0.07)
        cushion('床尾毯', x0 - .01, yb - .01, x1 + .01, yb + .55, 0.5, 0.6, throw, r=0.05)
        w = (x1 - x0 - .2) / 2
        for i in range(2):
            a = x0 + .1 + i * w
            o = cushion('枕頭', a + .03, yt - .58, a + w - .03, yt - .12, 0.52, 0.7, 'linen', r=0.05)
            o.rotation_euler = (math.radians(-18), 0, 0)
        o = cushion('靠枕', (x0 + x1) / 2 - .25, yt - .55, (x0 + x1) / 2 + .25, yt - .4, 0.55, 0.95, 'sofa', r=0.06)
    bed(518, 272, 739, 493, 272)
    asset('side_table_01', X(481), Y(298), fit=('x', 0.5))
    asset('side_table_01', X(776), Y(298), fit=('x', 0.5))
    asset('industrial_wall_sconce', X(470), Y(268) - 0.0, z=1.25, rot=180, fit=('z', 0.32))
    asset('industrial_wall_sconce', X(787), Y(268) - 0.0, z=1.25, rot=180, fit=('z', 0.32))
    asset('potted_plant_02', X(820), Y(640), fit=('z', 0.8))
    boxm('主臥掛畫', X(860), Y(480), X(863), Y(330), 1.1, 1.9, art_mat('畫布1', 1.3))

    # 主浴
    def vanity(px0, py0, px1, py1, face):
        x0, x1, y0, y1 = X(px0), X(px1), Y(py1), Y(py0)
        door_fronts('洗手檯', x0, y0, x1, y1, 0.15, 0.82, 'oak', face, 2)
        boxm('洗手檯面', x0 - .01, y0 - .01, x1 + .01, y1 + .01, 0.82, 0.86, 'counter', bevel=0.004)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cylm('面盆', cx, cy, 0.19, 0.86, 1.0, 'ceramic', bevel=0.01)
        cylm('面盆內', cx, cy, 0.17, 0.89, 1.001, 'ceramic')
        return cx, cy
    cx, cy = vanity(1003, 365, 1066, 434, '-x')
    boxm('鏡子', X(1062), cy - .3, X(1066), cy + .3, 1.15, 1.85, 'mirror', bevel=0.002)
    cylm('龍頭', X(1050), cy, 0.012, 0.86, 1.12, 'iron')
    def toilet(cx, cy, facing):
        """facing：(dx,dy) 前方方向。"""
        dx, dy = facing
        def P(a, b): return (cx + a * dx - b * dy, cy + a * dy + b * dx)
        o = cushion('馬桶座', *P(-0.05, -0.19), *P(0.4, 0.19), 0, 0.42, 'ceramic', r=0.06)
        boxm('水箱', *P(-0.25, -0.2), *P(-0.05, 0.2), 0.0, 0.8, 'ceramic', bevel=0.02)
    toilet(X(1005), Y(476), (-1, 0))
    boxm('淋浴龍頭', X(940), Y(262), X(950), Y(258), 0.9, 2.1, 'iron')
    boxm('主浴淋浴玻璃', X(879), Y(366), X(1066), Y(364), 0.02, 2.0, 'shower')

    # 客浴
    cx, cy = vanity(1185, 306, 1282, 372, '-y')
    boxm('鏡子', cx - .35, Y(309), cx + .35, Y(306), 1.15, 1.85, 'mirror', bevel=0.002)
    toilet(X(1110), Y(450), (1, 0))
    for a, b in (((1079, 377), (1130, 377)), ((1130, 377), (1185, 335))):
        p, q = (X(a[0]), Y(a[1])), (X(b[0]), Y(b[1]))
        d = Vector((q[0] - p[0], q[1] - p[1], 0)); nrm = Vector((-d.y, d.x, 0)).normalized() * 0.005
        v = [(p[0] - nrm.x, p[1] - nrm.y, z) for z in (0.02,)] + [(q[0] - nrm.x, q[1] - nrm.y, 0.02), (q[0] + nrm.x, q[1] + nrm.y, 0.02), (p[0] + nrm.x, p[1] + nrm.y, 0.02)]
        v += [(x, y, 2.0) for x, y, _ in v]
        mesh_obj('客浴淋浴玻璃', v, BOXF, mat('shower'))

    # 次臥
    bed(1430, 285, 1610, 495, 285, duvet='greylinen', throw='linen')
    door_fronts('書櫃下段', X(1297), Y(500), X(1337), Y(253), 0, 0.8, 'oak', '+x', 3)
    boxm('書櫃玻璃門', X(1337), Y(500), X(1339), Y(253), 0.8, 1.6, 'shower')
    boxm('書櫃背板', X(1297), Y(500), X(1300), Y(253), 0.8, 1.6, 'oak')
    for z in (0.8, 1.2, 1.6):
        boxm('書櫃層板', X(1297), Y(500), X(1337), Y(253), z, z + 0.025, 'oak')
    door_fronts('書櫃上段', X(1297), Y(500), X(1337), Y(253), 1.6, 2.4, 'oak', '+x', 3)
    asset('industrial_wall_sconce', X(1400), Y(268), z=1.25, rot=180, fit=('z', 0.32))
    asset('industrial_wall_sconce', X(1640), Y(268), z=1.25, rot=180, fit=('z', 0.32))
    asset('side_table_01', X(1648), Y(296), fit=('x', 0.45))
    boxm('次臥掛畫', X(1450), Y(623), X(1620), Y(620), 1.05, 1.75, art_mat('畫布2', 4.1))

    # 更衣室
    door_fronts('收納高櫃', X(1535), Y(710), X(1595), Y(637), 0, 2.4, 'black', '-x', 1, handle=(0.9, 1.3))
    door_fronts('收納矮櫃', X(1535), Y(918), X(1595), Y(710), 0, 0.9, 'black', '-x', 3, handle=(0.75, 0.85))
    boxm('矮櫃檯面', X(1532), Y(918), X(1595), Y(710), 0.9, 0.93, 'oak', bevel=0.003)
    door_fronts('拉門衣櫃', X(1254), Y(982), X(1595), Y(920), 0, 2.4, 'oak', '+y', 4)
    asset('ceramic_vase_02', X(1565), Y(800), z=0.93, fit=('z', 0.28))

    # 客廳
    door_fronts('電視矮櫃', X(405), Y(745), X(668), Y(710), 0.12, 0.48, 'black', '-y', 4)
    boxm('電視矮櫃檯面', X(405), Y(746), X(668), Y(709), 0.48, 0.5, 'oak', bevel=0.003)
    boxm('電視', X(470), Y(716), X(606), Y(713), 1.0, 1.77, 'iron', bevel=0.004)
    boxm('螢幕', X(472), Y(716.5), X(604), Y(716), 1.01, 1.76, 'screen')
    door_fronts('邊櫃', X(348), Y(745), X(405), Y(706), 0, 0.9, 'black', '-y', 1)
    boxm('臥榻', X(348), Y(1087), X(405), Y(745), 0, 0.42, 'oak', bevel=0.004)
    cushion('臥榻坐墊', X(350), Y(1082), X(403), Y(750), 0.42, 0.5, 'sofa', r=0.03)
    for k, py in enumerate((800, 860)):
        o = cushion('臥榻靠枕', X(350), Y(py + 45), X(368), Y(py), 0.48, 0.85, 'greylinen', r=0.05)
    # 地毯
    o = cushion('地毯', X(430), Y(1035), X(690), Y(840), 0, 0.012, 'rug', r=0.004)
    # 茶几
    asset('coffee_table_round_01', X(535), Y(940), fit=('x', 0.92))
    asset('ceramic_vase_02', X(520), Y(930), z=0.47, fit=('z', 0.22))
    # 沙發（面向北）
    sx0, sx1, sy0, sy1 = X(405), X(662), Y(1160), Y(1040)
    boxm('沙發底座', sx0, sy0, sx1, sy1, 0.06, 0.24, 'sofa', bevel=0.02)
    for lx in (sx0 + .06, sx1 - .1):
        for ly in (sy0 + .06, sy1 - .1):
            boxm('沙發腳', lx, ly, lx + .04, ly + .04, 0, 0.06, 'iron')
    cushion('沙發扶手', sx0, sy0, sx0 + .18, sy1, 0.06, 0.62, 'sofa', r=0.05)
    cushion('沙發扶手', sx1 - .18, sy0, sx1, sy1, 0.06, 0.62, 'sofa', r=0.05)
    cushion('沙發靠背底', sx0 + .17, sy0, sx1 - .17, sy0 + .2, 0.24, 0.72, 'sofa', r=0.05)
    w = (sx1 - sx0 - .36) / 3
    for i in range(3):
        a = sx0 + .18 + i * w
        cushion('沙發坐墊', a + .005, sy0 + .18, a + w - .005, sy1 - .01, 0.24, 0.44, 'sofa', r=0.06)
        o = cushion('沙發背墊', a + .01, sy0 + .2, a + w - .01, sy0 + .38, 0.42, 0.86, 'sofa', r=0.07)
        o.rotation_euler = (math.radians(-8), 0, 0)
    for (a, m) in ((sx0 + .22, 'greylinen'), (sx1 - .62, 'leather'), (sx0 + .62, 'linen')):
        o = cushion('抱枕', a, sy0 + .38, a + .42, sy0 + .5, 0.44, 0.84, m, r=0.08)
        o.rotation_euler = (math.radians(-14), 0, math.radians(4))
    asset('modern_arm_chair_01', X(780), Y(900), rot=125, fit=('z', 0.95))
    asset('potted_plant_02', X(1105), Y(1125), z=0.0, fit=('z', 0.9))
    # 落地燈
    cylm('落地燈座', X(430), Y(1010), 0.13, 0, 0.02, 'iron'); cylm('落地燈桿', X(430), Y(1010), 0.012, 0.02, 1.55, 'iron')
    cylm('落地燈罩', X(445), Y(995), 0.14, 1.45, 1.65, 'iron')
    # 掛畫（參考圖的抽象水墨）
    boxm('客廳掛畫', X(1086), Y(1162), X(1226), Y(1160), 1.15, 2.0, art_mat('畫布3', 7.7))

    # 餐廳
    door_fronts('收納高櫃', X(668), Y(778), X(952), Y(704), 0, 2.4, 'black', '-y', 6, handle=(0.95, 1.35))
    door_fronts('餐櫃下櫃', X(952), Y(778), X(1047), Y(704), 0, 0.9, 'black', '-y', 2, handle=(0.72, 0.82))
    boxm('餐櫃檯面', X(952), Y(780), X(1047), Y(704), 0.9, 0.93, 'oak', bevel=0.003)
    door_fronts('餐櫃上櫃', X(952), Y(745), X(1047), Y(704), 1.6, 2.4, 'black', '-y', 2)
    asset('ceramic_vase_02', X(990), Y(745), z=0.93, fit=('z', 0.3))
    # 餐桌
    tx0, tx1, ty0, ty1 = X(912), X(1015), Y(1163), Y(983)
    boxm('餐桌面', tx0, ty0, tx1, ty1, 0.72, 0.76, 'oak', bevel=0.004)
    for lx in (tx0 + .03, tx1 - .07):
        for ly in (ty0 + .05, ty1 - .09):
            boxm('餐桌腳', lx, ly, lx + .04, ly + .04, 0, 0.72, 'iron', bevel=0.002)
    boxm('餐桌橫撐', tx0 + .05, (ty0 + ty1) / 2 - .02, tx1 - .05, (ty0 + ty1) / 2 + .02, 0.15, 0.19, 'iron')
    def chair(cx, cy, face):  # face=+1 朝東, -1 朝西
        boxm('餐椅座', cx - .21, cy - .21, cx + .21, cy + .21, 0.44, 0.47, 'oak', bevel=0.004)
        for dx in (-.19, .17):
            for dy in (-.19, .17):
                boxm('餐椅腳', cx + dx, cy + dy, cx + dx + .02, cy + dy + .02, 0, 0.44, 'iron')
        bx = cx - face * .2
        for dy in (-.19, .17):
            boxm('餐椅背柱', bx - .01, cy + dy, bx + .01, cy + dy + .02, 0.47, 0.86, 'iron')
        boxm('餐椅靠背', bx - .012, cy - .19, bx + .012, cy + .19, 0.7, 0.84, 'oak', bevel=0.003)
    for py in (1030, 1108):
        chair(X(890), Y(py), 1); chair(X(1037), Y(py), -1)
    for py in (1030, 1115):
        asset('hanging_industrial_lamp', X(963), Y(py), z=H - 1.36 * 0.75 + 0.0, fit=('z', 1.36 * 0.75))
    # 神桌
    boxm('神桌', X(1150), Y(1000), X(1241), Y(815), 0.08, 1.0, 'walnut', bevel=0.006)
    boxm('神桌腳座', X(1155), Y(995), X(1236), Y(820), 0, 0.08, 'walnut')

    # 玄關
    door_fronts('鞋櫃', X(805), Y(1312), X(848), Y(1184), 0.15, 2.2, 'charcoal', '-x', 2, handle=(1.0, 1.3))
    boxm('大門', X(651), Y(1312), X(660), Y(1180), 0, 2.1, 'walnut', bevel=0.003)
    boxm('門把', X(660), Y(1200), X(668), Y(1195), 0.95, 1.25, 'iron')

    # 廚房
    door_fronts('廚具下櫃', X(1334), Y(1201), X(1622), Y(1140), 0.1, 0.82, 'black', '+y', 5, handle=(0.72, 0.78))
    boxm('踢腳', X(1334), Y(1201), X(1622), Y(1150), 0, 0.1, 'iron')
    boxm('廚具檯面', X(1334), Y(1201), X(1622), Y(1132), 0.82, 0.86, 'counter', bevel=0.003)
    boxm('水槽', X(1350), Y(1192), X(1422), Y(1140), 0.84, 0.862, 'steel', bevel=0.004)
    cylm('水龍頭', X(1386), Y(1196), 0.014, 0.86, 1.2, 'iron')
    boxm('爐台', X(1520), Y(1188), X(1608), Y(1150), 0.86, 0.866, 'hob', bevel=0.002)
    door_fronts('廚具吊櫃', X(1334), Y(1201), X(1622), Y(1168), 1.55, 2.3, 'black', '+y', 5)
    door_fronts('電器高櫃', X(1622), Y(1201), X(1695), Y(1130), 0, 2.3, 'black', '+y', 1, handle=(1.0, 1.4))
    boxm('廚房層架', X(1334), Y(1201), X(1622), Y(1180), 1.3, 1.32, 'oak')

    # 陽台
    asset('potted_plant_02', X(1700), Y(700), fit=('z', 0.9))



def lights():
    track(450, 820, 820, 820, 4)          # 客廳
    track(450, 1060, 820, 1060, 3)
    track(880, 900, 1180, 900, 3)         # 餐廳
    track(1140, 560, 1140, 700, 2)        # 走道
    # 外露風管（參考圖）
    for py in (745,):
        o = cylm('外露風管', 0, 0, 0.13, 0, X(1230) - X(360), 'iron', seg=32)
        o.rotation_euler = (0, math.radians(90), 0); o.location = ((X(360) + X(1230)) / 2, Y(py) - 0.25, H - 0.2)
    def downlight(px, py, e=180):
        spot(X(px), Y(py), e, angle=110)
    for px, py in ((620, 420), (620, 600), (970, 440), (1180, 420), (1500, 450), (1400, 800), (760, 1250), (1480, 1070), (1690, 820)):
        downlight(px, py)
    # 吊燈光源
    for py in (1030, 1115):
        L = bpy.data.lights.new('吊燈光', 'POINT'); L.energy = 45; L.shadow_soft_size = 0.08; L.color = (1.0, 0.8, 0.55)
        o = bpy.data.objects.new('吊燈光', L); col.objects.link(o); o.location = (X(963), Y(py), H - 1.36 * 0.75 + 0.08)


