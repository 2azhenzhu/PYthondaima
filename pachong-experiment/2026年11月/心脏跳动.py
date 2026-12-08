#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 3D 粒子爱心 · 水面版（Python 3 复刻）—— 纯标准库，拷走就能跑
================================================================================
【画面里有什么】（对照录屏 20261117-1342-47.mp4）
    一颗悬浮的立体爱心，由密集的小粒子组成，边缘毛糙、带颗粒感；
    下方是一片青蓝色的粒子海，海面有起伏的波浪、亮起的浪尖；
    浪尖不断溅起白色水花，水花上升后落回海里；
    爱心底部还会滴下红色粒子，落进下方飞溅的水雾里；
    黑色背景上散落着白色星点。
【整体思路】（详细版见 README.md）
    1) 形状  心形用 3D 隐函数 f(x,y,z) = (x²+9/4·y²+z²−1)³ − x²·z³ − 9/80·y²·z³，
              f<0 在内部、=0 在表面。比 2D 参数方程更有体积。
    2) 粒子  体内随机撒点 + 牛顿迭代沿梯度推到曲面上，得到均匀薄壳。
    3) 水面  平面上撒粒子，每帧按几个正弦波叠加算出高度 z，
              浪尖亮、低谷暗，再叠一点随机闪烁 —— 就得到"粒子海"。
    4) 水花  每个水滴都是时间的确定性函数（初速度 + 重力 + 生命周期），
              不需要逐帧记录状态，画面可重复。
    5) 相机  俯视一点的透视投影：绕竖直轴转（爱心自转）+ 绕 x 轴俯仰。
    6) 着色  自发光底色 + 漫反射 + 高光 + 边缘光 + 深度雾；加法混合。
    7) 成像  加法累积（重叠处更亮）→ 辉光模糊 → 保色相 ACES 色调映射。
    8) 输出  终端用半块字符 ▀ + ANSI 24bit 真彩；导出图片用 zlib 手写 PNG。
【代码框架】（按顺序阅读即可）
    §1 常量配置
    §2 心形几何     heart_f / heart_grad / build_particles
    §3 场景元素     水面 build_water / 水花 build_drops / 星点 build_stars
    §4 动画包络     heartbeat
    §5 相机投影     project（内联进 render_scene）
    §6 着色         shade_heart
    §7 光栅化       render_scene（Z-buffer + 加法混合 + 光斑 + 降采样）
    §8 后处理       box_blur / tonemap / post_process
    §9 输出层       frame_to_text / save_png / run_terminal / run_image / run_window
    §10 主程序      main
【用法】
    python heart3d.py                      # 终端动画（Ctrl+C 退出）
    python heart3d.py --count 12000        # 爱心粒子更多
    python heart3d.py --image heart.png    # 导出一张图（默认 900px）
    python heart3d.py --ascii              # 不要彩色（终端不支持真彩时）
    python heart3d.py --window             # matplotlib 弹窗（只画爱心）
================================================================================
"""
import argparse
import math
import os
import random
import struct
import sys
import time
import zlib
TAU = 2.0 * math.pi
# ==============================================================================
# §1 常量配置
# ==============================================================================
# ---- 心形隐函数系数：x 是宽度，y 是"厚度"，z 是高度 ----
KY = 9.0 / 4.0          # y² 的系数
KZ = 9.0 / 80.0         # y²z³ 的系数
# ---- 采样包围盒：把心形整个包住即可 ----
BOX_X = (-1.25, 1.25)
BOX_Y = (-0.80, 0.80)
BOX_Z = (-1.05, 1.18)
# ---- 场景布局（世界坐标：x 向右，y 朝观察者，z 向上）----
HEART_CZ = 0.52         # 爱心中心的抬高量：让它浮在水面上方
WATER_Z = -1.95         # 海平面高度
WATER_X = (-3.60, 3.60)
WATER_Y = (-3.60, 2.20)
SCENE_CZ = -0.12        # 画面中心对应的世界高度
HALF_X = 2.85           # 画面半宽（世界单位）
HALF_Z = 1.58           # 画面半高（世界单位）
GRAVITY = 3.40          # 水花受到的重力
CAM_DIST = 6.0          # 相机到原点的距离
PITCH = 0.30            # 俯视角度（弧度）：让海面呈现成一个扁椭圆
# ---- 光照（相机空间：+y 指向观察者，+z 朝上，+x 朝右）----
_L = (0.38, 0.72, 0.58)                        # 主光在右上方
_ll = math.sqrt(sum(v * v for v in _L))
LIGHT = tuple(v / _ll for v in _L)
_V = (0.0, 1.0, 0.0)                           # 视线方向
_H = tuple(LIGHT[i] + _V[i] for i in range(3))
_hl = math.sqrt(sum(v * v for v in _H))
HALF = tuple(v / _hl for v in _H)              # Blinn-Phong 半角向量
# ---- 爱心配色（线性空间 0~1，最后才做色调映射）----
COLOR_BOTTOM = (0.74, 0.07, 0.16)
COLOR_TOP = (0.96, 0.27, 0.37)
SPEC_COLOR = (1.00, 0.72, 0.80)
SPEC_GAIN = 0.20
RIM_COLOR = (0.95, 0.18, 0.32)
RIM_GAIN = 0.12
# ---- 海面配色 ----
SEA_DEEP = (0.03, 0.50, 0.74)      # 波谷：深青
SEA_CREST = (0.45, 0.95, 1.00)     # 浪尖：亮青
SEA_WHITE = (1.00, 1.00, 1.00)     # 白沫
# ---- 水花 / 星点 ----
DROP_COLOR = (0.75, 0.97, 1.00)
DRIP_COLOR = (1.00, 0.32, 0.42)
STAR_COLOR = (0.85, 0.92, 1.00)
# ---- 动画节奏 ----
ROT_PERIOD = 16.0       # 爱心自转一圈的秒数
BEAT_BPM = 68.0         # 心跳 BPM
BEAT_AMP = 0.020        # 心跳收缩幅度
TWINKLE_AMP = 0.20      # 粒子闪烁幅度
# ==============================================================================
# §2 心形几何
# ==============================================================================
def heart_f(x, y, z):
    """心形隐函数。返回 <0 在内部，=0 在表面，>0 在外部。"""
    a = x * x + KY * y * y + z * z - 1.0
    return a * a * a - x * x * z * z * z - KZ * y * y * z * z * z
def heart_grad(x, y, z):
    """心形隐函数的梯度 ∇f —— 它的方向就是表面的法线方向。"""
    a = x * x + KY * y * y + z * z - 1.0
    aa = 3.0 * a * a
    z2 = z * z
    z3 = z2 * z
    gx = 6.0 * x * aa - 2.0 * x * z3
    gy = 13.5 * y * aa - 0.225 * y * z3
    gz = 6.0 * z * aa - 3.0 * x * x * z2 - 0.3375 * y * y * z2
    return gx, gy, gz
def build_particles(count, seed=20240214):
    """生成 `count` 个贴在心形表面上的粒子。
    做法：
      1. 在包围盒里随机撒一个点，落在心形外部（f>0）就丢掉；
      2. 对体内的点做牛顿迭代，把它推到曲面上：
             p ← p − f(p)/|∇f(p)|² · ∇f(p)
      3. 归一化梯度得到法线；顺手算好这个高度的底色；再记一个随机相位。
    返回 [(x, y, z, nx, ny, nz, cr, cg, cb, phase), ...]
    """
    rng = random.Random(seed)
    pts = []
    x0, x1 = BOX_X
    y0, y1 = BOX_Y
    z0, z1 = BOX_Z
    tries = 0
    limit = count * 200 + 2000          # 兜底，防止死循环
    br, bg, bb = COLOR_BOTTOM
    tr, tg, tb = COLOR_TOP
    while len(pts) < count and tries < limit:
        tries += 1
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        z = rng.uniform(z0, z1)
        if heart_f(x, y, z) > 0.0:      # 在体外，重新撒点
            continue
        # ---- 牛顿迭代：从内部点收敛到表面 ----
        # 判据用"位移足够小"而不是 |f| < 1e-7：后者在曲率大的地方会来回振荡，
        # 只有赤道附近能收敛，粒子会全挤到同一圈上（这个坑踩过）。
        ok = False
        for _ in range(24):
            f = heart_f(x, y, z)
            gx, gy, gz = heart_grad(x, y, z)
            gg = gx * gx + gy * gy + gz * gz
            if gg < 1e-12:              # 梯度退化，放弃这个点
                break
            s = f / gg
            x -= s * gx
            y -= s * gy
            z -= s * gz
            if abs(s) * math.sqrt(gg) < 1e-4:   # 这一步几乎没动 → 已到表面
                ok = True
                break
        if not ok:
            continue
        # ---- 法线 = 归一化梯度 ----
        gx, gy, gz = heart_grad(x, y, z)
        gl = math.sqrt(gx * gx + gy * gy + gz * gz)
        if gl < 1e-9:
            continue
        nx, ny, nz = gx / gl, gy / gl, gz / gl
        # ---- 沿法线做微小随机偏移：让表面有厚度、有颗粒感 ----
        j = rng.uniform(-0.018, 0.018)
        # ---- 高度系数 h ∈ [0,1]：底部 0，顶部 1（决定渐变色）----
        h = (z + 1.0) / 2.2
        h = 0.0 if h < 0.0 else (1.0 if h > 1.0 else h)
        pts.append((x + nx * j, y + ny * j, z + nz * j, nx, ny, nz,
                    br + (tr - br) * h, bg + (tg - bg) * h, bb + (tb - bb) * h,
                    rng.uniform(0.0, TAU)))
    return pts
# ==============================================================================
# §3 场景元素：水面 / 水花 / 星点
# ==============================================================================
def build_water(count, seed=777):
    """海面粒子。返回 [(x, y, phase, sparkle), ...]
    每颗粒子只存平面坐标和两个相位，高度由 wave_h() 在渲染时算。
    """
    rng = random.Random(seed)
    x0, x1 = WATER_X
    y0, y1 = WATER_Y
    pts = []
    for _ in range(count):
        pts.append((rng.uniform(x0, x1),
                    rng.uniform(y0, y1),
                    rng.uniform(0.0, TAU),
                    rng.uniform(0.0, TAU)))
    return pts
def wave_h(x, y, t):
    """海面高度：三个不同方向、不同速度的正弦波叠加。"""
    return (0.085 * math.sin(x * 0.75 + t * 1.30)
            + 0.050 * math.sin(y * 1.40 - t * 0.90)
            + 0.025 * math.sin((x * 0.45 + y) * 2.10 + t * 1.70))
def build_drops(count, seed=999):
    """水花：从海面溅起的水滴（kind=0），以及爱心底部滴落的红色粒子（kind=1）。
    每颗水滴都只存初值。任意时刻的位置由「初速度 + 重力」解析算出，
    所以不需要逐帧保存状态，画面完全可重复：
        p(t) = p0 + v0·age − ½·g·age²·ẑ ,  age = (t + tb) mod life
    返回 [(x0, y0, z0, vx, vy, vz, life, tb, kind, seed), ...]
    """
    rng = random.Random(seed)
    drops = []
    for i in range(count):
        if i % 5 == 4:                       # 1/5 是爱心滴落的红色粒子
            x0 = rng.uniform(-0.22, 0.22)
            y0 = rng.uniform(-0.12, 0.12)
            z0 = HEART_CZ - 0.72 + rng.uniform(-0.05, 0.05)   # 心尖附近
            vx = rng.uniform(-0.10, 0.10)
            vy = rng.uniform(-0.06, 0.10)
            vz = rng.uniform(-0.55, -0.25)
            life = rng.uniform(0.7, 1.1)
            kind = 1
        else:                                 # 海面溅起的水花
            if rng.random() < 0.35:
                x0 = rng.uniform(-1.60, 1.60)
                y0 = rng.uniform(-0.80, 0.90)
            else:
                x0 = rng.uniform(-2.8, 2.8)
                y0 = rng.uniform(-1.40, 1.10)
            z0 = WATER_Z + rng.uniform(0.0, 0.10)
            vx = rng.uniform(-0.28, 0.28)
            vy = rng.uniform(-0.20, 0.20)
            vz = rng.uniform(1.60, 3.20)
            life = rng.uniform(1.10, 1.90)
            kind = 0
        drops.append((x0, y0, z0, vx, vy, vz, life,
                      rng.uniform(0.0, life), kind, rng.uniform(0.0, TAU)))
    return drops
def build_stars(count, seed=4242):
    """背景星点：撒在场景后方的一大片空间里，慢慢闪。"""
    rng = random.Random(seed)
    stars = []
    for _ in range(count):
        stars.append((rng.uniform(-4.2, 4.2),      # x
                      rng.uniform(-5.0, -2.2),     # y（负值=远离相机，在场景后方）
                      rng.uniform(-0.8, 2.6),      # z
                      rng.uniform(0.25, 1.0),      # 亮度
                      rng.uniform(0.0, TAU)))      # 闪烁相位
    return stars
# ==============================================================================
# §4 动画包络
# ==============================================================================
def heartbeat(t, bpm=BEAT_BPM):
    """心跳包络：每个周期 "咚—咚" 两下，返回 0 ~ 1.6 左右的系数。"""
    p = (t * bpm / 60.0) % 1.0
    first = math.exp(-((p - 0.06) / 0.045) ** 2)
    second = 0.62 * math.exp(-((p - 0.21) / 0.055) ** 2)
    return first + second
# ==============================================================================
# §5 相机投影（实际内联在 render_scene 里，这里留一个等价实现方便阅读）
# ==============================================================================
def project(x, y, z, ca, sa, cp, sp, pix, cx, cy):
    """世界坐标 → 屏幕坐标。
    步骤：绕 z 轴偏航 → 绕 x 轴俯仰 → 透视除法。
    返回 (sx, sy, depth, k)；depth ≤ 0.5 表示在相机背后，应当丢弃。
    """
    z0 = z - SCENE_CZ
    x1 = x * ca - y * sa
    y1 = x * sa + y * ca
    y2 = y1 * cp + z0 * sp
    z2 = z0 * cp - y1 * sp
    depth = CAM_DIST - y2
    if depth < 0.5:
        return None
    k = pix * CAM_DIST / depth
    return cx + x1 * k, cy - z2 * k, depth, k
# ==============================================================================
# §6 着色
# ==============================================================================
def shade_heart(nx, ny, nz, cr, cg, cb, phase, t):
    """爱心粒子着色（线性空间，可 >1，方便叠加后过曝发白）。
    nx, ny, nz : 已旋转到相机空间的法线
    cr, cg, cb : 粒子底色（随高度渐变，生成时算好）
    """
    # ---- 漫反射（Lambert）----
    ndl = nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]
    if ndl < 0.0:
        ndl = 0.0
    # ---- 高光（Blinn-Phong）：指数越大越"点" ----
    ndh = nx * HALF[0] + ny * HALF[1] + nz * HALF[2]
    if ndh < 0.0:
        ndh = 0.0
    spec = ndh * ndh * ndh
    spec = spec * spec * spec * spec * spec * spec
    spec = spec * spec * spec
    # ---- 边缘光（菲涅尔近似）：轮廓更亮，勾出心形边界 ----
    nv = ny if ny > 0.0 else 0.0
    rim = 1.0 - nv
    rim = rim * rim * rim
    # ---- 闪烁：每颗粒子有自己的相位 ----
    tw = (0.82
          + TWINKLE_AMP * 0.6 * math.sin(phase * 2.3)
          + TWINKLE_AMP * math.sin(t * 2.6 + phase * 1.7))
    lit = (0.52 + 0.62 * ndl) * tw
    spec *= SPEC_GAIN
    rim *= RIM_GAIN
    return (cr * lit + SPEC_COLOR[0] * spec + RIM_COLOR[0] * rim,
            cg * lit + SPEC_COLOR[1] * spec + RIM_COLOR[1] * rim,
            cb * lit + SPEC_COLOR[2] * spec + RIM_COLOR[2] * rim)
# ==============================================================================
# §7 光栅化：世界 → 屏幕，Z-buffer + 加法混合
# ==============================================================================
def _make_splat(radius):
    """预生成粒子光斑核（高斯权重，中心=1.0），返回 [(dx, dy, w), ...]。"""
    if radius <= 0:
        return ((0, 0, 1.0),)
    sigma = 0.62 + 0.55 * radius
    two_s = 2.0 * sigma * sigma
    kern = []
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            w = math.exp(-(dx * dx + dy * dy) / two_s)
            if w > 0.02:
                kern.append((dx, dy, w))
    return tuple(kern)
SPLAT_SMALL = _make_splat(1)     # 终端用：3×3
SPLAT_BIG = _make_splat(2)       # 出图用：5×5
def render_scene(heart, water, drops, stars, W, H, angle, pitch, t,
                 ss=1, splat=0):
    """把整个场景渲染成 W×H 的线性 HDR 图像。
    heart : build_particles() 的结果（会随 angle 自转）
    water : build_water() 的结果
    drops : build_drops() 的结果
    stars : build_stars() 的结果
    ss    : 超采样倍数（2 = 内部 2W×2H 再降采样，抗锯齿）
    splat : 光斑半径（0=单像素，1=3×3，2=5×5）
    """
    rw, rh = W * ss, H * ss
    n = rw * rh
    img = [0.0] * (n * 3)                   # 加法累积缓冲（HDR）
    zbuf = [1e9] * n                        # 深度缓冲，越小越靠前
    kern = SPLAT_BIG if splat >= 2 else (SPLAT_SMALL if splat == 1 else ((0, 0, 1.0),))
    # 水花用更"尖"的高斯核：芯小、边缘暗得快，才不会糊成方块
    kern_drop = tuple((dx, dy, math.exp(-(dx * dx + dy * dy) / 0.8))
                      for dy in range(-1, 2) for dx in range(-1, 2))
    ca, sa = math.cos(angle), math.sin(angle)
    cp, sp = math.cos(pitch), math.sin(pitch)
    pix = min(rh * 0.5 / HALF_Z, rw * 0.5 / HALF_X)
    cx, cy = rw * 0.5, rh * 0.5
    # 心跳 + 轻微上下浮动
    beat = 1.0 + BEAT_AMP * heartbeat(t)
    bob = 0.035 * math.sin(t * 0.9)
    lx, ly, lz = LIGHT
    hx, hy, hz = HALF
    sr, sg, sb = SPEC_COLOR
    rr, rg, rb = RIM_COLOR
    cxb = cx - 0.0
    # ---------------------------------------------------------------- 星点 ----
    for (x, y, z, bright, ph) in stars:
        pr = project(x, y, z, 1.0, 0.0, cp, sp, pix, cxb, cy)
        if pr is None:
            continue
        sx, sy, depth, _ = pr
        ix = int(sx)
        iy = int(sy)
        if ix < 1 or ix >= rw - 1 or iy < 1 or iy >= rh - 1:
            continue
        tw = 0.55 + 0.45 * math.sin(t * 0.8 + ph)
        b = bright * tw * 0.9
        j = iy * rw + ix
        if depth > zbuf[j] + 0.08:
            continue
        j3 = j * 3
        img[j3] += STAR_COLOR[0] * b
        img[j3 + 1] += STAR_COLOR[1] * b
        img[j3 + 2] += STAR_COLOR[2] * b
    # ---------------------------------------------------------------- 海面 ----
    sx0, sy0, sz0 = SEA_DEEP
    sx1, sy1, sz1 = SEA_CREST
    for (x, y, ph, spark) in water:
        h = wave_h(x, y, t)
        z = WATER_Z + h
        pr = project(x, y, z, 1.0, 0.0, cp, sp, pix, cxb, cy)
        if pr is None:
            continue
        sx, sy, depth, _ = pr
        ix = int(sx)
        iy = int(sy)
        if ix < 1 or ix >= rw - 1 or iy < 1 or iy >= rh - 1:
            continue
        # 浪尖亮、波谷暗；再叠一点白沫和闪烁
        u = (h + 0.16) / 0.32
        u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
        bright = (0.42 + 7.5 * (h * h if h > 0.0 else 0.0)) * \
                 (0.80 + 0.30 * math.sin(t * 2.4 + spark * 3.0))
        r = sx0 + (sx1 - sx0) * u
        g = sy0 + (sy1 - sy0) * u
        b = sz0 + (sz1 - sz0) * u
        if h > 0.070:                       # 浪尖打白沫
            w = (h - 0.070) / 0.06
            if w > 1.0:
                w = 1.0
            r += (1.0 - r) * w
            g += (1.0 - g) * w
            b += (1.0 - b) * w
            bright *= 1.0 + 0.8 * w
        # 远处渐隐：海面尽头融进黑背景，不要一条生硬的地平线
        fade = (y + 3.60) / 0.9
        if fade < 0.0:
            continue
        if fade < 1.0:
            bright *= fade
        j = iy * rw + ix
        if depth > zbuf[j] + 0.08:
            continue
        if depth < zbuf[j]:
            zbuf[j] = depth
        j3 = j * 3
        img[j3] += r * bright
        img[j3 + 1] += g * bright
        img[j3 + 2] += b * bright
    # ---------------------------------------------------------------- 爱心 ----
    for (x, y, z, nx, ny, nz, cr, cg, cb, ph) in heart:
        # ---- 自转 + 心跳缩放 + 浮动 ----
        x *= beat
        y *= beat
        zz = z * beat + HEART_CZ + bob
        x1 = x * ca - y * sa
        y1 = x * sa + y * ca
        z0 = zz - SCENE_CZ
        y2 = y1 * cp + z0 * sp
        z2 = z0 * cp - y1 * sp
        depth = CAM_DIST - y2
        if depth < 0.5:
            continue
        k = pix * CAM_DIST / depth
        sx = cxb + x1 * k
        sy = cy - z2 * k
        ix = int(sx)
        iy = int(sy)
        if ix < 1 or ix >= rw - 1 or iy < 1 or iy >= rh - 1:
            continue
        # ---- 法线也转到相机空间 ----
        nx1 = nx * ca - ny * sa
        ny1 = nx * sa + ny * ca
        ny2 = ny1 * cp + nz * sp
        nz2 = nz * cp - ny1 * sp
        # ---- 光照着色（与 shade_heart 相同，内联提速）----
        ndl = nx1 * lx + ny2 * ly + nz2 * lz
        if ndl < 0.0:
            ndl = 0.0
        ndh = nx1 * hx + ny2 * hy + nz2 * hz
        if ndh < 0.0:
            ndh = 0.0
        spec = ndh * ndh * ndh
        spec = spec * spec * spec * spec * spec * spec
        spec = spec * spec * spec
        nv = ny2 if ny2 > 0.0 else 0.0
        rim = 1.0 - nv
        rim = rim * rim * rim
        tw = (0.82
              + TWINKLE_AMP * 0.6 * math.sin(ph * 2.3)
              + TWINKLE_AMP * math.sin(t * 2.6 + ph * 1.7))
        lit = (0.52 + 0.62 * ndl) * tw
        spec *= SPEC_GAIN
        rim *= RIM_GAIN
        fog = 1.0 - 0.26 * (0.5 + (depth - CAM_DIST) / 2.6)
        r = (cr * lit + sr * spec + rr * rim) * fog
        g = (cg * lit + sg * spec + rg * rim) * fog
        b = (cb * lit + sb * spec + rb * rim) * fog
        for dx, dy, w in kern:
            j = (iy + dy) * rw + (ix + dx)
            if depth > zbuf[j] + 0.08:
                continue
            if depth < zbuf[j]:
                zbuf[j] = depth
            j3 = j * 3
            img[j3] += r * w
            img[j3 + 1] += g * w
            img[j3 + 2] += b * w
    # ---------------------------------------------------------------- 水花 ----
    for (x0, y0, z0, vx, vy, vz, life, tb, kind, ph) in drops:
        age = (t + tb) % life
        x = x0 + vx * age
        y = y0 + vy * age
        z = z0 + vz * age - 0.5 * GRAVITY * age * age
        if z < WATER_Z - 0.05:              # 已经落回海里
            continue
        pr = project(x, y, z, 1.0, 0.0, cp, sp, pix, cxb, cy)
        if pr is None:
            continue
        sx, sy, depth, _ = pr
        ix = int(sx)
        iy = int(sy)
        if ix < 1 or ix >= rw - 1 or iy < 1 or iy >= rh - 1:
            continue
        fade = 1.0 - age / life             # 越老越暗
        if kind == 1:                       # 爱心滴落的红色粒子
            r, g, b = DRIP_COLOR
            bright = 1.1 * fade
        else:                               # 白色水花
            r, g, b = DROP_COLOR
            bright = 2.2 * fade * (1.0 + 0.5 * math.sin(ph + t * 3.0))
        for dx, dy, w in kern_drop:
            j = (iy + dy) * rw + (ix + dx)
            if depth > zbuf[j] + 0.08:
                continue
            if depth < zbuf[j]:
                zbuf[j] = depth
            j3 = j * 3
            img[j3] += r * bright * w
            img[j3 + 1] += g * bright * w
            img[j3 + 2] += b * bright * w
    # ------------------------------------------------------------ 降采样 ----
    if ss > 1:
        out = [0.0] * (W * H * 3)
        inv = 1.0 / (ss * ss)
        for y in range(H):
            for x in range(W):
                ar = ag = ab = 0.0
                for dy in range(ss):
                    base = ((y * ss + dy) * rw + x * ss) * 3
                    for dx in range(ss):
                        p = base + dx * 3
                        ar += img[p]
                        ag += img[p + 1]
                        ab += img[p + 2]
                q = (y * W + x) * 3
                out[q] = ar * inv
                out[q + 1] = ag * inv
                out[q + 2] = ab * inv
        img = out
    return img
# ==============================================================================
# §8 后处理：辉光 + 色调映射
# ==============================================================================
def box_blur(src, W, H, radius, dst):
    """分离式盒式模糊：先横后竖，复杂度 O(W·H)。结果写入 dst。"""
    tmp = [0.0] * (W * H * 3)
    inv = 1.0 / (2 * radius + 1)
    for y in range(H):
        row = y * W
        for c in range(3):
            acc = 0.0
            for k in range(-radius, radius + 1):
                xx = 0 if k < 0 else (W - 1 if k >= W else k)
                acc += src[(row + xx) * 3 + c]
            for x in range(W):
                tmp[(row + x) * 3 + c] = acc * inv
                xo = x - radius
                xi = x + radius + 1
                if xo < 0:
                    xo = 0
                if xi >= W:
                    xi = W - 1
                acc += src[(row + xi) * 3 + c] - src[(row + xo) * 3 + c]
    for x in range(W):
        for c in range(3):
            acc = 0.0
            for k in range(-radius, radius + 1):
                yy = 0 if k < 0 else (H - 1 if k >= H else k)
                acc += tmp[(yy * W + x) * 3 + c]
            for y in range(H):
                dst[(y * W + x) * 3 + c] = acc * inv
                yo = y - radius
                yi = y + radius + 1
                if yo < 0:
                    yo = 0
                if yi >= H:
                    yi = H - 1
                acc += tmp[(yi * W + x) * 3 + c] - tmp[(yo * W + x) * 3 + c]
def tonemap(img, glow, W, H, exposure=1.0, bloom=1.0, gw=None, gh=None):
    """色调映射：把线性的 HDR 压成 8bit，并叠加辉光。
    关键点：不逐通道压缩，而是先取 RGB 最大值做 ACES 曲线，再把三个通道
    按同一比例缩放 —— 这样色相 / 饱和度不会因为"红色先饱和"而跑偏，
    霓虹粉红、青蓝都不会被压成灰白。
        y = (x·(2.51x+0.03)) / (x·(2.43x+0.59) + 0.14)
    """
    out = bytearray(W * H * 3)
    half = gw is not None and gh is not None
    for y in range(H):
        gy = (y // 2) * gw if half else 0
        for x in range(W):
            i = (y * W + x) * 3
            if half:
                g = (gy + (x // 2)) * 3
                gr = glow[g]
                gg = glow[g + 1]
                gb = glow[g + 2]
            else:
                gr = glow[i]
                gg = glow[i + 1]
                gb = glow[i + 2]
            r = (img[i] + bloom * gr) * exposure
            g2 = (img[i + 1] + bloom * gg) * exposure
            b = (img[i + 2] + bloom * gb) * exposure
            m = r if r > g2 else g2
            if b > m:
                m = b
            if m <= 0.0:
                continue
            v = (m * (2.51 * m + 0.03)) / (m * (2.43 * m + 0.59) + 0.14)
            f = v * 255.0 / m            # 三通道同比例缩放，保持色相
            iv = int(r * f + 0.5)
            out[i] = 255 if iv > 255 else iv
            iv = int(g2 * f + 0.5)
            out[i + 1] = 255 if iv > 255 else iv
            iv = int(b * f + 0.5)
            out[i + 2] = 255 if iv > 255 else iv
    return out
def post_process(img, W, H, exposure=1.0, bloom=0.45, glow_radius=None):
    """渲染结果 → 8bit RGB：半分辨率算辉光，再做色调映射。"""
    if glow_radius is None:
        glow_radius = max(1, min(9, W // 100))
    gw, gh = (W + 1) // 2, (H + 1) // 2
    if W >= 8 and H >= 8:
        small = [0.0] * (gw * gh * 3)
        q = 0.25
        for y in range(gh):
            y0 = 2 * y
            y1 = y0 + 1 if y0 + 1 < H else y0
            row0 = y0 * W
            row1 = y1 * W
            for x in range(gw):
                x0 = 2 * x
                x1 = x0 + 1 if x0 + 1 < W else x0
                p00 = (row0 + x0) * 3
                p01 = (row0 + x1) * 3
                p10 = (row1 + x0) * 3
                p11 = (row1 + x1) * 3
                s = (y * gw + x) * 3
                small[s] = (img[p00] + img[p01] + img[p10] + img[p11]) * q
                small[s + 1] = (img[p00 + 1] + img[p01 + 1] +
                                img[p10 + 1] + img[p11 + 1]) * q
                small[s + 2] = (img[p00 + 2] + img[p01 + 2] +
                                img[p10 + 2] + img[p11 + 2]) * q
        glow = [0.0] * (gw * gh * 3)
        box_blur(small, gw, gh, max(1, glow_radius // 2), glow)
        return tonemap(img, glow, W, H, exposure, bloom, gw, gh)
    glow = [0.0] * (W * H * 3)
    box_blur(img, W, H, glow_radius, glow)
    return tonemap(img, glow, W, H, exposure, bloom)
def make_frame(heart, water, drops, stars, W, H, angle, pitch, t,
               ss=1, exposure=1.0, splat=1):
    """渲染 + 后处理，一步得到 8bit RGB。"""
    img = render_scene(heart, water, drops, stars, W, H, angle, pitch, t,
                       ss=ss, splat=splat)
    return post_process(img, W, H, exposure=exposure)
# ==============================================================================
# §9 输出层
# ==============================================================================
_RAMP = " .:-=+*#%@"
def setup_console():
    """Windows 下打开 ANSI 转义 + UTF-8，避免终端乱码 / 不显示颜色。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        import ctypes
        if sys.platform == "win32":
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)   # ENABLE_VIRTUAL_TERMINAL
    except Exception:
        pass
def term_size():
    """终端字符尺寸（列, 行）。"""
    try:
        sz = __import__("shutil").get_terminal_size()
        return max(40, sz.columns), max(20, sz.lines - 1)
    except Exception:
        return 100, 40
def term_caps():
    """探测终端能力，返回 (颜色模式, 是否支持光标定位)。
    为什么要探测：PyCharm / IDEA 默认的运行窗口支持 ANSI **颜色**，但不支持
    **光标定位**（ESC[y;1H 被当成普通文本），逐帧重绘就会一行行往下堆，
    变成满屏彩色条纹。只有在 Run 配置里勾选
    「Emulate terminal in output console」后，isatty() 才为真，才算真终端。
    """
    env = os.environ
    cursor_ok = bool(sys.stdout.isatty())
    if env.get("NO_COLOR"):                      # 用户明确要求不要颜色
        return "none", cursor_ok
    if (env.get("COLORTERM") in ("truecolor", "24bit")
            or env.get("WT_SESSION")
            or env.get("TERM_PROGRAM") in ("vscode", "iTerm.app",
                                           "Apple_Terminal", "WezTerm")):
        return "truecolor", cursor_ok
    if "256" in env.get("TERM", ""):
        return "256", cursor_ok
    return "truecolor", cursor_ok
def _rgb256(r, g, b):
    """24bit 颜色 → xterm 256 色（6×6×6 色立方）。"""
    def q(v):
        return 0 if v < 48 else (5 if v > 238 else (v - 35) // 40)
    return 16 + 36 * q(r) + 6 * q(g) + q(b)
def frame_to_text(rgb, W, H, color=True, cursor=True, mode="truecolor"):
    """把 RGB 缓冲转成终端字符串：每个字符格用 ▀ 画上下两个像素。
    cursor=False 时不输出 ESC[y;1H（PyCharm 普通窗口不认这个）；
    mode 决定用 24bit 真彩还是 256 色。
    """
    out = []
    rows = H // 2
    for y in range(rows):
        top_row = (2 * y) * W
        bot_row = (2 * y + 1) * W
        if cursor:
            out.append("\x1b[%d;1H" % (y + 1))
        cells = []
        for x in range(W):
            i = (top_row + x) * 3
            j = (bot_row + x) * 3
            if color and mode == "truecolor":
                cells.append("\x1b[38;2;%d;%d;%d;48;2;%d;%d;%dm▀" % (
                    rgb[i], rgb[i + 1], rgb[i + 2],
                    rgb[j], rgb[j + 1], rgb[j + 2]))
            elif color and mode == "256":
                cells.append("\x1b[38;5;%d;48;5;%dm▀" % (
                    _rgb256(rgb[i], rgb[i + 1], rgb[i + 2]),
                    _rgb256(rgb[j], rgb[j + 1], rgb[j + 2])))
            else:
                lum = (rgb[i] + rgb[i + 1] + rgb[i + 2] +
                       rgb[j] + rgb[j + 1] + rgb[j + 2]) / 6.0
                cells.append(_RAMP[min(9, int(lum * 9.0 / 255.0 + 0.5))])
        out.append("".join(cells))
    out.append("\x1b[0m")
    return "".join(out)
def run_terminal(heart, water, drops, stars, fps, speed, ascii_mode, frames,
                 force_term=False):
    """终端动画主循环。"""
    mode, cursor_ok = term_caps()
    if force_term:
        mode, cursor_ok = "truecolor", True
    if ascii_mode:
        mode = "none"
    color = mode != "none"
    # 不是真终端（比如 PyCharm 默认运行窗口）：别硬刷转义序列
    if not cursor_ok:
        print("当前输出环境不是终端，没法逐帧重绘（PyCharm 默认运行窗口就是这样）。")
        print("已导出一张静图 heart.png。想看动画，任选一种：")
        print("  1) PyCharm：Run → Edit Configurations… → 勾选 "
              "\"Emulate terminal in output console\"，再运行；")
        print("  2) 用 Windows Terminal / cmd 直接跑：python heart3d.py")
        print("  3) python heart3d.py --tk        （标准库窗口播放，PyCharm 里最省事）")
        run_image(heart, water, drops, stars, "heart.png", 900, -26.0)
        try:                               # 顺手把图打开
            if sys.platform == "win32":
                os.startfile("heart.png")
        except Exception:
            pass
        return
    W, H = term_size()
    ss = 2 if len(heart) <= 12000 else 1
    exposure = 1.30
    sys.stdout.write("\x1b[2J\x1b[?25l")    # 清屏 + 隐藏光标
    sys.stdout.flush()
    dt = 1.0 / max(1.0, fps)
    t0 = time.time()
    i = 0
    try:
        while frames <= 0 or i < frames:
            t = i * dt
            angle = TAU * t / ROT_PERIOD * speed
            rgb = make_frame(heart, water, drops, stars, W, H,
                             angle, PITCH, t, ss=ss, exposure=exposure)
            sys.stdout.write(frame_to_text(rgb, W, H, color=color,
                                           cursor=True, mode=mode))
            sys.stdout.flush()
            i += 1
            wait = t0 + i * dt - time.time()
            if wait > 0:
                time.sleep(wait)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[?25h\x1b[0m\n")
        sys.stdout.flush()
def save_png(path, rgb, W, H):
    """手写 24bit PNG（不依赖 Pillow）：IHDR + IDAT(zlib) + IEND。"""
    raw = bytearray()
    for y in range(H):
        raw.append(0)                                  # 每行 filter type = 0
        raw += rgb[y * W * 3:(y + 1) * W * 3]
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
def run_image(heart, water, drops, stars, path, size, angle_deg):
    """渲染一张静态图并保存。"""
    angle = math.radians(angle_deg)
    rgb = make_frame(heart, water, drops, stars, size, size,
                     angle, PITCH, 1.2, ss=1, exposure=1.30)
    save_png(path, rgb, size, size)
    print("已保存：%s  (%dx%d)" % (path, size, size))
def run_window(points, fps, speed):
    """用 matplotlib 3D 散点图做窗口动画（可选功能，只画爱心）。"""
    try:
        import matplotlib.pyplot as plt
        from matplotlib.animation import FuncAnimation
    except Exception:
        print("窗口模式需要 matplotlib：pip install matplotlib", file=sys.stderr)
        raise SystemExit(1)
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    zs = [p[2] for p in points]
    cols = []
    for (x, y, z, nx, ny, nz, cr, cg, cb, ph) in points:
        r, g, b = shade_heart(nx, ny, nz, cr, cg, cb, ph, 0.0)
        cols.append((min(1.0, r), min(1.0, g), min(1.0, b)))
    fig = plt.figure(figsize=(6.4, 6.4), facecolor="black")
    ax = fig.add_subplot(111, projection="3d", facecolor="black")
    ax.scatter(xs, ys, zs, s=2.0, c=cols, alpha=0.9,
               depthshade=False, edgecolors="none")
    if hasattr(ax, "set_box_aspect"):          # matplotlib >= 3.3
        ax.set_box_aspect((1, 1, 1))
    ax.set_xlim(-1.3, 1.3)
    ax.set_ylim(-1.3, 1.3)
    ax.set_zlim(-1.3, 1.3)
    ax.set_axis_off()
    state = {"a": 0.0}
    def update(_):
        state["a"] = (state["a"] + 360.0 * speed /
                      (ROT_PERIOD * max(1.0, fps))) % 360.0
        ax.view_init(elev=8, azim=state["a"])
        return ()
    anim = FuncAnimation(fig, update, interval=1000.0 / max(1.0, fps),
                         blit=False, cache_frame_data=False)
    fig._anim = anim
    plt.show()
def run_tk(heart, water, drops, stars, fps, speed):
    """用 tkinter 开一个窗口播放（标准库，PyCharm 里直接能看）。"""
    try:
        import tkinter as tk
    except Exception:
        print("这个 Python 没带 tkinter，改用 --window 或 --image。", file=sys.stderr)
        raise SystemExit(1)
    W = H = 240                      # 内部渲染分辨率，显示时放大 2 倍
    root = tk.Tk()
    root.title("3D 粒子爱心")
    root.configure(bg="black")
    canvas = tk.Canvas(root, width=W * 2, height=H * 2, bg="black",
                       highlightthickness=0)
    canvas.pack()
    item = canvas.create_image(0, 0, anchor="nw")
    keep = {"img": None}
    t0 = time.time()
    interval = int(1000.0 / max(1.0, fps))
    def tick():
        t = (time.time() - t0) * speed
        rgb = make_frame(heart, water, drops, stars, W, H,
                         TAU * t / ROT_PERIOD, PITCH, t,
                         ss=1, exposure=1.30)
        # Tk 能直接吃 PPM(P6) 原始数据，不需要 Pillow
        ppm = b"P6\n%d %d\n255\n" % (W, H) + bytes(rgb)
        img = tk.PhotoImage(data=ppm).zoom(2, 2)
        canvas.itemconfigure(item, image=img)
        keep["img"] = img                     # 防止被 GC 回收
        root.after(interval, tick)
    tick()
    root.mainloop()
# ==============================================================================
# §10 主程序
# ==============================================================================
def build_scene(heart_count, screen_pixels):
    """一次把整个场景的粒子都准备好。"""
    heart = build_particles(heart_count)
    water_count = max(1500, min(150000, screen_pixels // 2))
    return (heart,
            build_water(water_count),
            build_drops(900),
            build_stars(45))
def main(argv=None):
    setup_console()
    ap = argparse.ArgumentParser(
        description="3D 粒子爱心 + 水面（纯标准库复刻版）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：\n"
               "  python heart3d.py\n"
               "  python heart3d.py --image heart.png --size 900\n"
               "  python heart3d.py --count 14000 --fps 20\n")
    ap.add_argument("--count", type=int, default=9000, help="爱心粒子数量")
    ap.add_argument("--fps", type=float, default=15.0, help="终端帧率")
    ap.add_argument("--speed", type=float, default=1.0, help="自转速度倍率")
    ap.add_argument("--ascii", action="store_true", help="强制字符灰度显示")
    ap.add_argument("--frames", type=int, default=0, help="只播 N 帧（0=一直播）")
    ap.add_argument("--image", metavar="PATH", help="渲染一张 PNG 后退出")
    ap.add_argument("--size", type=int, default=900, help="导出图片边长")
    ap.add_argument("--angle", type=float, default=-26.0, help="导出图片的旋转角")
    ap.add_argument("--tk", action="store_true", help="用 tkinter 窗口播放（标准库，推荐）")
    ap.add_argument("--window", action="store_true", help="用 matplotlib 窗口播放")
    ap.add_argument("--force-term", action="store_true",
                    help="强制按真终端输出（终端能力探测不准时用）")
    args = ap.parse_args(argv)
    # 出图时按分辨率自动补足粒子数
    if args.image:
        need = max(6000, args.size * args.size // 70)
        heart, water, drops, stars = build_scene(need, args.size * args.size)
        run_image(heart, water, drops, stars, args.image, args.size, args.angle)
        return
    if args.tk:
        heart = build_particles(max(2200, args.count // 4))
        run_tk(heart, build_water(1200), build_drops(400), build_stars(45),
               args.fps, args.speed)
        return
    if args.window:
        heart = build_particles(args.count)
        run_window(heart, args.fps, args.speed)
        return
    cols, rows = term_size()
    heart, water, drops, stars = build_scene(args.count, cols * rows * 4)
    run_terminal(heart, water, drops, stars, args.fps, args.speed,
                 args.ascii, args.frames, force_term=args.force_term or args.frames > 0)
if __name__ == "__main__":
    main()