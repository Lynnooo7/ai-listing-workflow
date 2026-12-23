# -*- coding: utf-8 -*-
"""素材生成流（图片侧）：一张白底图 → 亚马逊主图 + 3 张场景图 + 社媒方图。

默认（无需 Key）：裁白边 → 居中缩放 → 主图纯白安全区 → 场景图渐变背景 + 柔和投影 + 卖点文案。
配置 ARK_API_KEY 后：3 张场景图自动改用即梦（火山方舟 Seedream）图生图生成真实场景，
    再由本模块叠加清晰文案；主图仍由本地抠底合成，保证纯白合规、产品外观不被模型改写。
输出尺寸 1600×1600（亚马逊主图标准），社媒图 1080×1080。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config
import jimeng

S = 1600            # 主图边长
SS = 3              # 绘制超采样倍数
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REG = "C:/Windows/Fonts/msyh.ttc"

PALETTES = [
    ("#fbf6ef", "#eddfcc", "#2b2620", False),   # 暖米
    ("#f2f7fb", "#d9e6f1", "#1f2a37", False),   # 冷蓝
    ("#26384a", "#141d26", "#ffffff", True),    # 深色
]


def _font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _draw_pet_sample(d, W):
    cx, cy = W // 2, int(W * 0.53)
    # 外圈（床体外壳）
    d.ellipse([cx - 470, cy - 300, cx + 470, cy + 330], fill=(43, 74, 99, 255))
    d.ellipse([cx - 470, cy - 340, cx + 470, cy + 290], fill=(58, 96, 126, 255))
    # 内圈垫子
    d.ellipse([cx - 360, cy - 250, cx + 360, cy + 270], fill=(240, 230, 216, 255))
    d.ellipse([cx - 340, cy - 235, cx + 340, cy + 250], fill=(249, 242, 232, 255))
    # 高光
    d.ellipse([cx - 250, cy - 200, cx + 60, cy - 40], fill=(255, 252, 246, 255))
    # 品牌织标
    d.rounded_rectangle([cx - 90, cy + 190, cx + 90, cy + 250], radius=18, fill=(43, 74, 99, 255))
    d.text((cx - 74, cy + 203), "PawCraft", font=_font(FONT_BOLD, 38), fill=(255, 255, 255, 255))


def _draw_kitchen_sample(d, W):
    """扁平风格的切菜器：底座 + 格栅主体 + 盖子 + 把手 + 品牌标。"""
    cx, cy = W // 2, int(W * 0.55)
    line = (186, 200, 212, 255)
    dark = (58, 82, 102, 255)
    d.rounded_rectangle([cx - 420, cy + 230, cx + 420, cy + 340], radius=40, fill=(166, 180, 194, 255))
    d.rounded_rectangle([cx - 400, cy - 300, cx + 400, cy + 300], radius=48, fill=(206, 217, 228, 255))
    d.rounded_rectangle([cx - 400, cy - 300, cx + 400, cy + 300], radius=48, outline=(150, 168, 184, 255), width=9)
    for i in range(1, 4):
        x = cx - 400 + i * 200
        d.line([x, cy - 240, x, cy + 240], fill=line, width=10)
    for j in range(1, 3):
        y = cy - 300 + j * 200
        d.line([cx - 400, y, cx + 400, y], fill=line, width=10)
    d.rounded_rectangle([cx - 430, cy - 400, cx + 430, cy - 296], radius=40, fill=dark)
    d.rounded_rectangle([cx - 150, cy - 520, cx + 150, cy - 410], radius=45, fill=dark)
    d.rounded_rectangle([cx - 130, cy + 130, cx + 130, cy + 210], radius=22, fill=dark)
    d.text((cx, cy + 170), "CookEase", font=_font(FONT_BOLD, 44), fill=(255, 255, 255, 255), anchor="mm")


def ensure_source(path=None):
    """没有真实白底图时，生成一张扁平风格的示例产品图（便于直接演示）。"""
    path = path or os.path.join(config.ASSET_DIR, f"source_white_{config.ACTIVE}.png")
    if os.path.exists(path):
        return path
    config.ensure_dirs()
    W = 1200 * 2
    img = Image.new("RGBA", (W, W), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    if config.ACTIVE == "kitchen":
        _draw_kitchen_sample(d, W)
    else:
        _draw_pet_sample(d, W)
    img = img.convert("RGB").resize((1000, 1000), Image.Resampling.LANCZOS)
    img.save(path, quality=95)
    return path


def _white_to_alpha(img, thresh=40):
    """把与边缘连通的白色背景抠成透明（产品内部的白色不会被误删）。"""
    img = img.convert("RGBA")
    w, h = img.size
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        try:
            ImageDraw.floodfill(img, corner, (255, 255, 255, 0), thresh=thresh)
        except Exception:
            pass
    a = img.split()[-1].filter(ImageFilter.GaussianBlur(1.2))
    img.putalpha(a)
    return img


def _trim_white(img, tol=246):
    """裁掉透明边，让产品自然居中。"""
    alpha = img.split()[-1]
    box = alpha.point(lambda v: 255 if v > 8 else 0).getbbox()
    return img.crop(box) if box else img


def _prep(path):
    """读入白底图 → 去白背 → 裁边。"""
    return _trim_white(_white_to_alpha(Image.open(path)))


def _shadow_layer(size, radius_boost=1.0):
    return Image.new("L", size, 0)


def _paste_with_shadow(canvas, prod, center, blur=46, offset=(0, 26), opacity=110):
    """把带透明通道的产品贴到画布中心，并在下方加柔和投影。"""
    px, py = center
    w, h = prod.size
    x, y = int(px - w / 2), int(py - h / 2)

    alpha = prod.split()[-1] if prod.mode == "RGBA" else Image.new("L", prod.size, 255)
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sh = Image.new("L", canvas.size, 0)
    sh.paste(alpha.point(lambda v: min(opacity, v)), (x + offset[0], y + offset[1]))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    shadow.putalpha(sh)
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(prod, (x, y))
    return canvas


def _gradient(size, top, bottom):
    w, h = size
    base = Image.new("RGB", (1, h))
    d = ImageDraw.Draw(base)
    for y in range(h):
        t = y / max(1, h - 1)
        d.point((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return base.resize(size, Image.Resampling.BILINEAR)


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def make_main(src_path, out_path):
    img = _prep(src_path)
    target = int(S * 0.74)
    w, h = img.size
    scale = min(target / w, target / h)
    img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (S, S), (255, 255, 255, 255))
    _paste_with_shadow(canvas, img, (S // 2, int(S * 0.52)), blur=38, offset=(0, 18), opacity=70)
    canvas.convert("RGB").save(out_path, quality=94)
    return out_path


def make_scene(src_path, palette, headline, sub, out_path):
    top, bottom, ink, dark = palette
    canvas = _gradient((S, S), _hex(top), _hex(bottom)).convert("RGBA")

    prod = _prep(src_path)
    target = int(S * 0.58)
    w, h = prod.size
    scale = min(target / w, target / h)
    prod = prod.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
    _paste_with_shadow(canvas, prod, (S // 2, int(S * 0.44)),
                       blur=60 if dark else 44, offset=(0, 34), opacity=150 if dark else 95)

    d = ImageDraw.Draw(canvas)
    ink_rgb = _hex(ink)
    # 顶部小标签
    tag = "AMAZON A+ · SCENE"
    d.text((90, 78), tag, font=_font(FONT_BOLD, 28), fill=ink_rgb + (150,) if dark else _hex("#8a94a1") + (255,))

    # 文案块（底部）
    f_big = _font(FONT_BOLD, 96)
    f_sub = _font(FONT_REG, 40)
    y = int(S * 0.74)
    d.text((90, y), headline, font=f_big, fill=ink_rgb + (255,))
    d.text((90, y + 132), sub, font=f_sub, fill=(ink_rgb + (200,)) if dark else _hex("#5b6673") + (255,))
    # 强调线
    d.rounded_rectangle([90, y - 26, 90 + 96, y - 20], radius=3,
                        fill=_hex("#e8833a") + (255,))
    canvas.convert("RGB").save(out_path, quality=92)
    return out_path


def _overlay_caption(img, headline, sub):
    """在即梦生成的场景图上叠加统一风格的清晰卖点文案（避免生图模型把字画糊）。"""
    canvas = img.convert("RGB").resize((S, S), Image.Resampling.LANCZOS).convert("RGBA")
    scrim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    y0 = int(S * 0.60)
    for y in range(y0, S):
        t = (y - y0) / max(1, S - y0)
        sd.line([(0, y), (S, y)], fill=(15, 22, 30, int(185 * t * t)))
    canvas = Image.alpha_composite(canvas, scrim)
    d = ImageDraw.Draw(canvas)
    y = int(S * 0.74)
    d.rounded_rectangle([90, y - 26, 186, y - 20], radius=3, fill=(232, 131, 58, 255))
    d.text((90, y), headline, font=_font(FONT_BOLD, 88), fill=(255, 255, 255, 255))
    d.text((90, y + 126), sub, font=_font(FONT_REG, 38), fill=(235, 240, 245, 230))
    return canvas.convert("RGB")


def make_scene_ai(src_path, headline, sub, out_path):
    """调即梦生成场景图并叠字；无 Key / 失败时返回 None，由调用方回退本地合成。"""
    gen = jimeng.generate_scene(src_path, headline, sub)
    if gen is None:
        return None
    _overlay_caption(gen, headline, sub).save(out_path, quality=92)
    return out_path


def make_social(src_path, brand, name, sub, out_path):
    """社媒方图 1080×1080：产品卡版式，和场景图不重复。"""
    W = 1080
    canvas = _gradient((W, W), _hex("#faf6ef"), _hex("#e4edf6")).convert("RGBA")
    prod = _prep(src_path)
    target = int(W * 0.56)
    w, h = prod.size
    scale = min(target / w, target / h)
    prod = prod.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
    _paste_with_shadow(canvas, prod, (W // 2, int(W * 0.40)), blur=34, offset=(0, 18), opacity=88)

    d = ImageDraw.Draw(canvas)
    d.text((72, 62), "PRODUCT CARD", font=_font(FONT_BOLD, 22), fill=_hex("#9aa4b0") + (255,))
    d.rounded_rectangle([72, W - 262, 168, W - 256], radius=3, fill=_hex("#e8833a") + (255,))
    d.text((72, W - 244), brand.upper(), font=_font(FONT_BOLD, 38), fill=_hex("#2b2620") + (255,))
    d.text((72, W - 186), name, font=_font(FONT_BOLD, 60), fill=_hex("#1f2a37") + (255,))
    d.text((72, W - 96), sub, font=_font(FONT_REG, 30), fill=_hex("#5b6673") + (255,))
    canvas.convert("RGB").save(out_path, quality=93)
    return out_path


def build_all(src_path, scenes, out_dir=None, slug="sku", social=None, use_ai=None):
    """scenes: [(headline, sub), ...] 最多 3 组；social=(brand, name, sub) 可选。
    use_ai=None 时按是否配置 ARK_API_KEY 自动选择即梦生图，失败逐张回退本地合成。
    """
    out_dir = out_dir or config.OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    use_ai = jimeng.enabled() if use_ai is None else use_ai
    print(f"   场景图模式：{'即梦 AI 图生图' if use_ai else '本地排版合成（配置 ARK_API_KEY 可启用即梦）'}")

    paths["main"] = make_main(src_path, os.path.join(out_dir, f"{slug}_01_main.jpg"))
    for i, (hl, sub) in enumerate(scenes[:3]):
        outp = os.path.join(out_dir, f"{slug}_0{i+2}_scene{i+1}.jpg")
        ai_out = make_scene_ai(src_path, hl, sub, outp) if use_ai else None
        paths[f"scene_{i+1}"] = ai_out or make_scene(
            src_path, PALETTES[i % len(PALETTES)], hl, sub, outp,
        )
    # 社媒方图
    sp = os.path.join(out_dir, f"{slug}_05_social_1080.jpg")
    if social:
        make_social(src_path, social[0], social[1], social[2], sp)
    else:
        Image.open(paths["scene_1"]).resize((1080, 1080), Image.Resampling.LANCZOS).save(sp, quality=92)
    paths["social"] = sp

    # 拼一张联系图（方便一次性查看整套素材）
    thumbs = [Image.open(p).resize((520, 520), Image.Resampling.LANCZOS) for p in paths.values()]
    sheet = Image.new("RGB", (520 * 3 + 40, 520 * 2 + 30), (255, 255, 255))
    for i, t in enumerate(thumbs):
        sheet.paste(t, (10 + (i % 3) * 530, 10 + (i // 3) * 530))
    sheet_path = os.path.join(out_dir, f"{slug}_00_contact_sheet.jpg")
    sheet.save(sheet_path, quality=90)
    paths["contact_sheet"] = sheet_path
    return paths


if __name__ == "__main__":
    src = ensure_source()
    print("[images] 源图：", src)
    p = build_all(src, [("BUILT TO LAST", "Tested for daily use"),
                        ("EASY TO CLEAN", "Rinse in seconds"),
                        ("12-MONTH WARRANTY", "Answers within 24 hours")], slug="demo")
    for k, v in p.items():
        print(f"   {k:14} {v}")