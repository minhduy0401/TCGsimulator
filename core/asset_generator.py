"""Sinh tự động toàn bộ texture, artwork thẻ bài, icon UI và âm thanh WAV (có cache trên đĩa)."""
import math
import os
import random
import struct
import wave
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from systems.game_data import CARD_CATALOG, ELEMENT_META, PACK_TIERS, RARITY_META, card_slug

TEXTURE_DIR = "assets/textures"
MATERIAL_TEX_DIR = "assets/textures/materials"
ICON_DIR = "assets/textures/icons"
CARD_DIR = "assets/cards"
AUDIO_DIR = "assets/audio"
FONT_PATH = "assets/fonts/OpenSans-Regular.ttf"


def _get_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if os.path.exists(FONT_PATH):
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except Exception:
            pass
    return ImageFont.load_default()


def _lerp_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _save_if_missing(path: str, builder):
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = builder()
    img.save(path)


def _build_wood_floor() -> Image.Image:
    w, h = 512, 512
    img = Image.new("RGB", (w, h), (168, 120, 78))
    draw = ImageDraw.Draw(img)
    rng = random.Random(42)
    planks_y = 8
    plank_h = h // planks_y
    for row in range(planks_y):
        y0 = row * plank_h
        offset = (row % 2) * 128
        for col in range(-1, 3):
            x0 = col * 256 + offset
            base_tone = rng.randint(-14, 14)
            base = (166 + base_tone, 118 + int(base_tone * 0.8), 76 + int(base_tone * 0.6))
            draw.rectangle([x0, y0, x0 + 255, y0 + plank_h - 1], fill=base)
            # Grain lines
            for g in range(18):
                gy = y0 + rng.randint(2, plank_h - 3)
                g_col = (
                    max(0, base[0] - rng.randint(8, 22)),
                    max(0, base[1] - rng.randint(6, 18)),
                    max(0, base[2] - rng.randint(4, 14)),
                )
                draw.line([(x0 + 2, gy), (x0 + 253, gy + rng.randint(-2, 2))], fill=g_col, width=1)
            # Plank joints
            draw.rectangle([x0, y0, x0 + 255, y0 + 1], fill=(95, 65, 42))
            draw.rectangle([x0, y0, x0 + 1, y0 + plank_h - 1], fill=(95, 65, 42))
            draw.rectangle([x0 + 2, y0 + 2, x0 + 253, y0 + 3], fill=(195, 148, 102))
    return img


def _build_wall_cream() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (235, 226, 208))
    draw = ImageDraw.Draw(img)
    rng = random.Random(101)
    for _ in range(900):
        x = rng.randint(0, w - 1)
        y = rng.randint(0, h - 1)
        d = rng.randint(-5, 5)
        draw.point((x, y), fill=(235 + d, 226 + d, 208 + d))
    return img


def _build_wall_navy() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (28, 42, 66))
    draw = ImageDraw.Draw(img)
    for x in range(0, w, 32):
        draw.rectangle([x, 0, x + 2, h], fill=(18, 28, 46))
        draw.rectangle([x + 3, 0, x + 4, h], fill=(42, 60, 92))
    draw.rectangle([0, 0, w, 12], fill=(158, 114, 72))
    draw.rectangle([0, h - 16, w, h], fill=(22, 32, 48))
    return img


def _build_ceiling_tile() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (232, 234, 238))
    draw = ImageDraw.Draw(img)
    for x in range(0, w, 128):
        draw.line([(x, 0), (x, h)], fill=(195, 200, 208), width=3)
    for y in range(0, h, 128):
        draw.line([(0, y), (w, y)], fill=(195, 200, 208), width=3)
    return img


def _build_sidewalk() -> Image.Image:
    w, h = 512, 512
    img = Image.new("RGB", (w, h), (168, 172, 178))
    draw = ImageDraw.Draw(img)
    rng = random.Random(77)
    step = 128
    for r in range(4):
        for c in range(4):
            x0, y0 = c * step, r * step
            tone = rng.randint(-8, 8)
            col = (168 + tone, 172 + tone, 176 + tone)
            draw.rectangle([x0 + 2, y0 + 2, x0 + step - 3, y0 + step - 3], fill=col)
            draw.line([(x0, y0), (x0 + step, y0)], fill=(125, 130, 136), width=3)
            draw.line([(x0, y0), (x0, y0 + step)], fill=(125, 130, 136), width=3)
    for _ in range(1800):
        x, y = rng.randint(0, w - 1), rng.randint(0, h - 1)
        v = rng.randint(145, 195)
        draw.point((x, y), fill=(v, v, v + 2))
    return img


def _build_asphalt() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (58, 62, 70))
    draw = ImageDraw.Draw(img)
    rng = random.Random(88)
    for _ in range(2500):
        x, y = rng.randint(0, w - 1), rng.randint(0, h - 1)
        v = rng.randint(44, 78)
        draw.point((x, y), fill=(v, v + 2, v + 5))
    return img


def _build_rug_welcome() -> Image.Image:
    w, h = 512, 256
    img = Image.new("RGB", (w, h), (30, 46, 72))
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, w - 11, h - 11], outline=(222, 175, 82), width=6)
    draw.rectangle([22, 22, w - 23, h - 23], outline=(78, 118, 168), width=3)
    f = _get_font(38)
    draw.text((w // 2, h // 2 - 12), "TCG ARENA", fill=(246, 206, 98), font=f, anchor="mm")
    f2 = _get_font(20)
    draw.text((w // 2, h // 2 + 28), "WELCOME PLAYERS", fill=(215, 228, 245), font=f2, anchor="mm")
    return img


def _build_rug_arena() -> Image.Image:
    w, h = 512, 512
    img = Image.new("RGB", (w, h), (26, 48, 62))
    draw = ImageDraw.Draw(img)
    draw.rectangle([12, 12, w - 13, h - 13], outline=(212, 170, 84), width=8)
    draw.rectangle([28, 28, w - 29, h - 29], outline=(58, 120, 145), width=3)
    draw.ellipse([136, 136, 376, 376], outline=(212, 170, 84), width=4)
    draw.polygon([(256, 152), (360, 256), (256, 360), (152, 256)], outline=(84, 168, 195), width=3)
    return img


def _build_playmat() -> Image.Image:
    w, h = 512, 320
    img = Image.new("RGB", (w, h), (18, 32, 48))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        c = _lerp_rgb((16, 30, 48), (28, 56, 78), y / h)
        draw.line([(0, y), (w, y)], fill=c)
    draw.rectangle([8, 8, w - 9, h - 9], outline=(228, 182, 72), width=5)
    # Center emblem
    draw.ellipse([196, 100, 316, 220], outline=(82, 195, 240), width=3)
    draw.ellipse([214, 118, 298, 202], outline=(228, 182, 72), width=2)
    # Card zones both sides
    for side_y in (26, h - 92):
        for i in range(5):
            zx = 54 + i * 84
            draw.rectangle([zx, side_y, zx + 64, side_y + 66], outline=(110, 165, 210), width=2)
    return img


def _build_cardboard() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (188, 152, 108))
    draw = ImageDraw.Draw(img)
    rng = random.Random(33)
    for y in range(0, h, 4):
        d = rng.randint(-6, 6)
        draw.line([(0, y), (w, y)], fill=(188 + d, 152 + d, 108 + d))
    draw.rectangle([0, 112, w, 144], fill=(215, 195, 145))
    draw.rectangle([20, 24, 108, 72], fill=(242, 240, 234), outline=(80, 75, 70), width=2)
    f = _get_font(16)
    draw.text((64, 48), "TCG BOX", fill=(40, 45, 55), font=f, anchor="mm")
    return img


def _build_shop_banner() -> Image.Image:
    w, h = 1024, 256
    img = Image.new("RGB", (w, h), (16, 26, 48))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        c = _lerp_rgb((15, 24, 46), (32, 48, 86), y / h)
        draw.line([(0, y), (w, y)], fill=c)
    draw.rectangle([10, 10, w - 11, h - 11], outline=(245, 194, 68), width=8)
    draw.rectangle([24, 24, w - 25, h - 25], outline=(82, 175, 245), width=3)
    # Card icon left & right
    for cx in (92, w - 92):
        draw.rounded_rectangle([cx - 34, 66, cx + 34, 190], radius=8, fill=(245, 194, 68), outline=(255, 244, 190), width=3)
        draw.polygon([(cx, 88), (cx + 18, 128), (cx, 168), (cx - 18, 128)], fill=(35, 95, 185))
    f_big = _get_font(68)
    f_sub = _get_font(28)
    draw.text((w // 2, 104), "TCG CARD SHOP", fill=(255, 218, 92), font=f_big, anchor="mm")
    draw.text((w // 2, 182), "COLLECTOR ARENA & BOOSTER STUDIO", fill=(185, 224, 255), font=f_sub, anchor="mm")
    return img


def _build_open_closed(is_open: bool) -> Image.Image:
    w, h = 256, 128
    bg = (16, 48, 36) if is_open else (58, 22, 28)
    border = (74, 232, 138) if is_open else (245, 92, 92)
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([6, 6, w - 7, h - 7], radius=18, outline=border, width=6)
    f = _get_font(54)
    draw.text((w // 2, h // 2), "OPEN" if is_open else "CLOSED", fill=border, font=f, anchor="mm")
    return img


def _build_poster(idx: int) -> Image.Image:
    w, h = 384, 512
    palettes = [
        ((32, 24, 64), (242, 112, 54), (255, 208, 86), "DRAGON CLASH", "SERIES 01"),
        ((18, 46, 72), (56, 182, 245), (175, 240, 255), "ELEMENTAL STORM", "BOOSTER SET"),
        ((38, 20, 58), (186, 86, 245), (255, 214, 102), "MYTHIC LEGENDS", "FOIL EDITION"),
    ]
    bg, pri, acc, title, sub = palettes[idx % 3]
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        draw.line([(0, y), (w, y)], fill=_lerp_rgb(bg, pri, (y / h) * 0.45))
    # Sunburst rays
    cx, cy = w // 2, 215
    for a in range(0, 360, 20):
        rad = math.radians(a)
        x2 = cx + int(math.cos(rad) * 230)
        y2 = cy + int(math.sin(rad) * 230)
        draw.line([(cx, cy), (x2, y2)], fill=_lerp_rgb(bg, acc, 0.35), width=4)
    draw.ellipse([cx - 108, cy - 108, cx + 108, cy + 108], fill=_lerp_rgb(bg, pri, 0.7), outline=acc, width=5)
    # Stylized emblem
    if idx % 3 == 0:
        draw.polygon([(cx, cy - 84), (cx + 76, cy + 10), (cx + 30, cy + 72), (cx - 30, cy + 72), (cx - 76, cy + 10)], fill=acc)
        draw.polygon([(cx, cy - 48), (cx + 42, cy + 28), (cx - 42, cy + 28)], fill=bg)
    elif idx % 3 == 1:
        draw.ellipse([cx - 64, cy - 64, cx + 64, cy + 64], fill=acc)
        draw.polygon([(cx, cy - 76), (cx + 22, cy), (cx, cy + 76), (cx - 22, cy)], fill=(255, 255, 255))
    else:
        draw.polygon([(cx, cy - 82), (cx + 68, cy - 14), (cx + 42, cy + 72), (cx - 42, cy + 72), (cx - 68, cy - 14)], fill=acc)
        draw.ellipse([cx - 32, cy - 32, cx + 32, cy + 32], fill=pri)

    draw.rectangle([14, 14, w - 15, h - 15], outline=acc, width=6)
    draw.rectangle([24, 348, w - 25, h - 24], fill=(14, 20, 34), outline=acc, width=3)
    f1 = _get_font(30)
    f2 = _get_font(22)
    draw.text((w // 2, 404), title, fill=acc, font=f1, anchor="mm")
    draw.text((w // 2, 452), sub, fill=(225, 232, 245), font=f2, anchor="mm")
    return img


def _build_pack_art(tier: str) -> Image.Image:
    cfg = PACK_TIERS[tier]
    r, g, b = cfg["rgb"]
    w, h = 256, 360
    img = Image.new("RGB", (w, h), (r, g, b))
    draw = ImageDraw.Draw(img)
    top_c = (max(10, r - 45), max(10, g - 45), max(10, b - 45))
    bot_c = (min(255, r + 35), min(255, g + 35), min(255, b + 35))
    for y in range(h):
        draw.line([(0, y), (w, y)], fill=_lerp_rgb(top_c, bot_c, y / h))
    # Foil crimp top and bottom
    for y in range(0, 26, 4):
        draw.line([(0, y), (w, y)], fill=(220, 228, 238), width=2)
    for y in range(h - 26, h, 4):
        draw.line([(0, y), (w, y)], fill=(220, 228, 238), width=2)
    draw.rounded_rectangle([12, 32, w - 13, h - 32], radius=14, outline=(250, 212, 92), width=5)
    cx, cy = w // 2, 168
    draw.ellipse([cx - 68, cy - 68, cx + 68, cy + 68], fill=(18, 26, 44), outline=(250, 212, 92), width=4)
    draw.polygon([(cx, cy - 52), (cx + 46, cy), (cx, cy + 52), (cx - 46, cy)], fill=(250, 212, 92))
    draw.polygon([(cx, cy - 30), (cx + 26, cy), (cx, cy + 30), (cx - 26, cy)], fill=(r, g, b))
    f_title = _get_font(28)
    f_sub = _get_font(18)
    draw.text((w // 2, 66), "TCG ARENA", fill=(255, 240, 185), font=f_sub, anchor="mm")
    draw.text((w // 2, 268), f"{tier.upper()} PACK", fill=(255, 255, 255), font=f_title, anchor="mm")
    draw.text((w // 2, 302), "5 CARDS INSIDE", fill=(250, 212, 92), font=f_sub, anchor="mm")
    return img


def _build_card_back() -> Image.Image:
    w, h = 256, 360
    img = Image.new("RGB", (w, h), (18, 28, 52))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([8, 8, w - 9, h - 9], radius=16, fill=(20, 32, 60), outline=(228, 182, 72), width=6)
    draw.rounded_rectangle([20, 20, w - 21, h - 21], radius=10, outline=(72, 145, 225), width=3)
    cx, cy = w // 2, h // 2
    draw.ellipse([cx - 72, cy - 72, cx + 72, cy + 72], fill=(28, 48, 92), outline=(228, 182, 72), width=5)
    draw.polygon([(cx, cy - 58), (cx + 52, cy), (cx, cy + 58), (cx - 52, cy)], fill=(228, 182, 72))
    draw.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=(64, 175, 245), outline=(255, 255, 255), width=3)
    f = _get_font(22)
    draw.text((cx, 54), "TCG ARENA", fill=(248, 210, 96), font=f, anchor="mm")
    draw.text((cx, h - 54), "COLLECTIBLE", fill=(248, 210, 96), font=f, anchor="mm")
    return img


def _build_foil_sheen() -> Image.Image:
    w, h = 256, 360
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for i in range(-h, w + h):
        band = abs(((i % 90) - 45) / 45.0)
        alpha = int(max(0, (1.0 - band * 1.4)) * 95)
        if alpha > 0:
            hue_t = ((i + h) % 270) / 270.0
            c = (
                int(180 + 75 * math.sin(hue_t * 6.28)),
                int(180 + 75 * math.sin(hue_t * 6.28 + 2.1)),
                int(180 + 75 * math.sin(hue_t * 6.28 + 4.2)),
                alpha,
            )
            draw.line([(i, 0), (i - 120, h)], fill=c, width=2)
    return img


def _build_vending_front() -> Image.Image:
    w, h = 256, 384
    img = Image.new("RGB", (w, h), (26, 36, 56))
    draw = ImageDraw.Draw(img)
    draw.rectangle([16, 18, w - 17, 256], fill=(195, 232, 248), outline=(228, 182, 72), width=4)
    colors = [(220, 62, 58), (58, 152, 228), (62, 186, 102), (242, 186, 52), (162, 78, 215)]
    for row in range(3):
        y = 38 + row * 72
        draw.line([(20, y + 52), (w - 20, y + 52)], fill=(70, 82, 98), width=4)
        for col in range(4):
            x = 34 + col * 52
            c = colors[(row * 4 + col) % len(colors)]
            draw.rounded_rectangle([x, y, x + 32, y + 48], radius=5, fill=c, outline=(245, 248, 255), width=2)
    draw.rectangle([28, 286, w - 29, 344], fill=(12, 16, 24), outline=(80, 95, 120), width=3)
    return img


def _build_clock_face() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([6, 6, w - 7, h - 7], fill=(246, 242, 232), outline=(42, 52, 72), width=10)
    for i in range(12):
        ang = math.radians(i * 30 - 90)
        x1 = 128 + int(math.cos(ang) * 92)
        y1 = 128 + int(math.sin(ang) * 92)
        x2 = 128 + int(math.cos(ang) * 108)
        y2 = 128 + int(math.sin(ang) * 108)
        draw.line([(x1, y1), (x2, y2)], fill=(30, 38, 52), width=5 if i % 3 == 0 else 3)
    draw.ellipse([120, 120, 136, 136], fill=(210, 62, 52))
    return img


def _draw_creature_silhouette(draw: ImageDraw.ImageDraw, slug: str, cx: int, cy: int, pri, acc, rng: random.Random):
    """Vẽ sinh vật/biểu tượng phong cách fantasy độc nhất cho từng thẻ bài."""
    # Halo aura
    draw.ellipse([cx - 68, cy - 68, cx + 68, cy + 68], fill=(pri[0] // 2 + 25, pri[1] // 2 + 25, pri[2] // 2 + 25))
    draw.ellipse([cx - 54, cy - 54, cx + 54, cy + 54], outline=acc, width=3)

    if "slime" in slug:
        draw.chord([cx - 48, cy - 30, cx + 48, cy + 48], 180, 360, fill=pri, outline=acc, width=3)
        draw.ellipse([cx - 48, cy - 6, cx + 48, cy + 42], fill=pri, outline=acc, width=2)
        draw.ellipse([cx - 22, cy + 4, cx - 10, cy + 18], fill=(255, 255, 255))
        draw.ellipse([cx + 10, cy + 4, cx + 22, cy + 18], fill=(255, 255, 255))
    elif "rua" in slug:
        draw.ellipse([cx - 50, cy - 28, cx + 50, cy + 36], fill=pri, outline=acc, width=4)
        draw.ellipse([cx + 38, cy - 16, cx + 68, cy + 10], fill=acc)
        draw.polygon([(cx - 20, cy - 22), (cx + 20, cy - 22), (cx + 28, cy + 8), (cx - 28, cy + 8)], outline=acc, width=2)
    elif "soi" in slug:
        draw.polygon([(cx - 42, cy + 34), (cx - 26, cy - 46), (cx - 6, cy - 18), (cx + 14, cy - 50), (cx + 42, cy + 34)], fill=pri, outline=acc, width=3)
        draw.ellipse([cx - 18, cy - 8, cx - 6, cy + 2], fill=(255, 240, 120))
        draw.ellipse([cx + 6, cy - 8, cx + 18, cy + 2], fill=(255, 240, 120))
    elif "doi" in slug:
        draw.polygon([(cx, cy + 26), (cx - 72, cy - 26), (cx - 26, cy + 14), (cx, cy - 26), (cx + 26, cy + 14), (cx + 72, cy - 26)], fill=pri, outline=acc, width=3)
        draw.ellipse([cx - 12, cy - 6, cx - 4, cy + 2], fill=(255, 80, 90))
        draw.ellipse([cx + 4, cy - 6, cx + 12, cy + 2], fill=(255, 80, 90))
    elif "hiep_si" in slug or "kiem_si" in slug:
        # Shield & sword
        draw.polygon([(cx, cy - 58), (cx + 8, cy + 54), (cx - 8, cy + 54)], fill=acc)
        draw.rectangle([cx - 28, cy + 12, cx + 28, cy + 20], fill=acc)
        draw.polygon([(cx - 34, cy - 24), (cx + 34, cy - 24), (cx + 28, cy + 22), (cx, cy + 44), (cx - 28, cy + 22)], fill=pri, outline=acc, width=3)
    elif "ky_lan" in slug:
        draw.polygon([(cx - 8, cy - 18), (cx + 6, cy - 68), (cx + 12, cy - 16)], fill=(255, 246, 175))
        draw.ellipse([cx - 34, cy - 24, cx + 38, cy + 42], fill=pri, outline=acc, width=3)
    elif "rong" in slug or "long" in slug or "leviathan" in slug or "phuong_hoang" in slug:
        # Wings + dragon crest
        draw.polygon([(cx, cy + 8), (cx - 72, cy - 42), (cx - 52, cy + 22)], fill=pri, outline=acc, width=2)
        draw.polygon([(cx, cy + 8), (cx + 72, cy - 42), (cx + 52, cy + 22)], fill=pri, outline=acc, width=2)
        draw.polygon([(cx, cy - 56), (cx + 24, cy - 6), (cx + 14, cy + 48), (cx - 14, cy + 48), (cx - 24, cy - 6)], fill=acc, outline=(255, 255, 255), width=2)
        draw.ellipse([cx - 10, cy - 24, cx - 3, cy - 15], fill=(255, 65, 65))
        draw.ellipse([cx + 3, cy - 24, cx + 10, cy - 15], fill=(255, 65, 65))
    else:
        # Mystical spirit/elemental geometry unique per card seed
        pts = []
        sides = rng.choice([5, 6, 8])
        for i in range(sides):
            ang = math.radians(i * (360 / sides) - 90)
            rad = 52 if i % 2 == 0 else 30
            pts.append((cx + int(math.cos(ang) * rad), cy + int(math.sin(ang) * rad)))
        draw.polygon(pts, fill=pri, outline=acc, width=3)
        draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=acc)


def _build_card_art(card) -> Image.Image:
    w, h = 256, 360
    el = ELEMENT_META.get(card.element, {"rgb": (100, 120, 160), "accent": (220, 230, 250), "code": "CARD"})
    pri = el["rgb"]
    acc = el["accent"]
    rar_rgb = RARITY_META[card.rarity]["rgb"]
    rng = random.Random(card.slug)

    img = Image.new("RGB", (w, h), (16, 22, 36))
    draw = ImageDraw.Draw(img)
    # Rarity frame gradient
    for y in range(h):
        bg_c = _lerp_rgb((18, 25, 42), (pri[0] // 3 + 12, pri[1] // 3 + 12, pri[2] // 3 + 18), y / h)
        draw.line([(0, y), (w, y)], fill=bg_c)
    draw.rounded_rectangle([6, 6, w - 7, h - 7], radius=14, outline=rar_rgb, width=7)
    draw.rounded_rectangle([16, 16, w - 17, h - 17], radius=10, outline=acc, width=2)

    # Artwork window
    draw.rectangle([24, 54, w - 25, 232], fill=(14, 20, 34), outline=rar_rgb, width=3)
    for y in range(56, 230):
        sky = _lerp_rgb((pri[0] // 2, pri[1] // 2, pri[2] // 2), (16, 22, 38), (y - 56) / 174.0)
        draw.line([(26, y), (w - 27, y)], fill=sky)
    # Sparkles in background
    for _ in range(28):
        sx = rng.randint(32, w - 34)
        sy = rng.randint(62, 222)
        sr = rng.randint(1, 3)
        draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=acc)

    _draw_creature_silhouette(draw, card.slug, w // 2, 142, pri, acc, rng)

    # Header bar
    draw.rectangle([24, 22, w - 25, 48], fill=(14, 20, 34))
    f_head = _get_font(15)
    f_name = _get_font(17)
    f_meta = _get_font(14)
    draw.text((32, 35), card.rarity.upper(), fill=rar_rgb, font=f_head, anchor="lm")
    draw.text((w - 32, 35), el["code"], fill=acc, font=f_head, anchor="rm")

    # Info plate
    draw.rounded_rectangle([24, 242, w - 25, h - 24], radius=8, fill=(14, 22, 38), outline=rar_rgb, width=2)
    draw.text((w // 2, 268), card.name, fill=(255, 255, 255), font=f_name, anchor="mm")
    draw.text((w // 2, 296), f"Hệ: {card.element}  |  {card.pack_tier}", fill=acc, font=f_meta, anchor="mm")
    # Vector rarity stars (OpenSans doesn't contain U+2605)
    stars = {"Common": 1, "Uncommon": 2, "Rare": 3, "Epic": 4, "Legendary": 5}.get(card.rarity, 1)
    spacing = 22
    start_x = w // 2 - (stars - 1) * spacing // 2
    for s_idx in range(stars):
        scx = start_x + s_idx * spacing
        scy = 322
        pts = []
        for p in range(10):
            ang = math.radians(p * 36 - 90)
            rad = 8 if p % 2 == 0 else 3.5
            pts.append((scx + math.cos(ang) * rad, scy + math.sin(ang) * rad))
        draw.polygon(pts, fill=rar_rgb, outline=(255, 245, 200))
    return img


def _build_icon(kind: str) -> Image.Image:
    w, h = 64, 64
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if kind == "pc":
        draw.rounded_rectangle([10, 12, 54, 42], radius=5, fill=(56, 189, 248), outline=(226, 232, 240), width=3)
        draw.rectangle([26, 42, 38, 50], fill=(226, 232, 240))
        draw.rectangle([18, 50, 46, 54], fill=(226, 232, 240))
    elif kind == "album":
        draw.rounded_rectangle([14, 10, 50, 54], radius=5, fill=(245, 158, 11), outline=(254, 243, 199), width=3)
        draw.rectangle([14, 10, 22, 54], fill=(180, 83, 9))
        draw.rectangle([28, 20, 44, 34], fill=(254, 243, 199))
    elif kind == "pack":
        draw.rounded_rectangle([16, 10, 48, 54], radius=4, fill=(168, 85, 247), outline=(243, 232, 255), width=3)
        draw.polygon([(32, 18), (42, 32), (32, 46), (22, 32)], fill=(250, 204, 21))
    elif kind == "stock":
        draw.rectangle([12, 22, 52, 52], fill=(217, 158, 92), outline=(254, 243, 199), width=3)
        draw.polygon([(12, 22), (20, 12), (44, 12), (52, 22)], fill=(234, 179, 110), outline=(254, 243, 199), width=2)
        draw.line([(32, 12), (32, 52)], fill=(254, 243, 199), width=2)
    elif kind == "save":
        draw.rounded_rectangle([12, 12, 52, 52], radius=5, fill=(34, 197, 94), outline=(220, 252, 231), width=3)
        draw.rectangle([20, 14, 44, 28], fill=(220, 252, 231))
        draw.rectangle([20, 34, 44, 50], fill=(22, 101, 52))
    elif kind == "menu":
        for y in (18, 30, 42):
            draw.rounded_rectangle([12, y, 52, y + 6], radius=3, fill=(226, 232, 240))
    elif kind == "coin":
        draw.ellipse([10, 10, 54, 54], fill=(250, 204, 21), outline=(254, 249, 195), width=3)
        f = _get_font(28)
        draw.text((32, 32), "$", fill=(120, 53, 15), font=f, anchor="mm")
    elif kind == "customer":
        draw.ellipse([22, 12, 42, 32], fill=(96, 165, 250))
        draw.chord([12, 34, 52, 62], 180, 360, fill=(96, 165, 250))
    elif kind == "clock":
        draw.ellipse([10, 10, 54, 54], outline=(250, 204, 21), width=4)
        draw.line([(32, 32), (32, 18)], fill=(250, 204, 21), width=4)
        draw.line([(32, 32), (44, 32)], fill=(250, 204, 21), width=4)
    else:
        draw.ellipse([14, 14, 50, 50], fill=(96, 165, 250), outline=(255, 255, 255), width=3)
    return img


def _write_wav(path: str, samples: list[float], sample_rate: int = 22050):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            val = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(val * 32767)))
        wf.writeframes(bytes(frames))


def _gen_bgm_cozy(sr: int = 22050) -> list[float]:
    # 12 seconds seamless cozy lo-fi chord loop (Fmaj7 - Em7 - Dm7 - Cmaj7)
    chords = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [164.81, 196.00, 246.94, 293.66],  # Em7
        [146.83, 174.61, 220.00, 261.63],  # Dm7
        [130.81, 164.81, 196.00, 246.94],  # Cmaj7
    ]
    bar_sec = 3.0
    total = int(sr * bar_sec * len(chords))
    out = [0.0] * total
    for idx, freqs in enumerate(chords):
        start = int(idx * bar_sec * sr)
        length = int(bar_sec * sr)
        for i in range(length):
            t = i / sr
            env = min(1.0, t / 0.18) * min(1.0, (bar_sec - t) / 0.25)
            val = 0.0
            for fi, f in enumerate(freqs):
                # Warm Rhodes-like fundamental + soft 2nd harmonic
                val += (math.sin(2 * math.pi * f * t) + 0.18 * math.sin(4 * math.pi * f * t)) * (0.22 - fi * 0.02)
            # Gentle melodic bell pluck on beat 2
            if 0.75 <= t < 2.2:
                mt = t - 0.75
                mf = freqs[(idx + 2) % len(freqs)] * 2.0
                val += 0.12 * math.exp(-mt * 3.5) * math.sin(2 * math.pi * mf * mt)
            out[start + i] = val * env * 0.35
    return out


def _gen_tone_sequence(notes: list[tuple[float, float, float]], sr: int = 22050) -> list[float]:
    out: list[float] = []
    for freq, dur, amp in notes:
        n = int(sr * dur)
        for i in range(n):
            t = i / sr
            env = min(1.0, t / 0.008) * math.exp(-t * (4.5 / max(0.05, dur)))
            out.append(amp * env * (math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(4 * math.pi * freq * t)))
    return out


def _gen_noise_burst(dur: float, amp: float, sr: int = 22050) -> list[float]:
    rng = random.Random(123)
    n = int(sr * dur)
    out = []
    prev = 0.0
    for i in range(n):
        t = i / sr
        env = min(1.0, t / 0.01) * math.exp(-t * (6.0 / max(0.05, dur)))
        raw = rng.uniform(-1.0, 1.0)
        # Band-smoothed paper/foil texture
        prev = prev * 0.55 + raw * 0.45
        shimmer = 0.25 * math.sin(2 * math.pi * (900 + t * 1400) * t)
        out.append((prev * 0.75 + shimmer) * amp * env)
    return out


def _build_wood_grain_mat() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (156, 108, 66))
    draw = ImageDraw.Draw(img)
    rng = random.Random(77)
    for y in range(0, h, 2):
        tone = rng.randint(-12, 12)
        col = (156 + tone, 108 + int(tone * 0.7), 66 + int(tone * 0.5))
        draw.line([(0, y), (w, y + rng.randint(-1, 1))], fill=col, width=2)
    return img


def _build_steel_brushed_mat() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (48, 56, 72))
    draw = ImageDraw.Draw(img)
    rng = random.Random(88)
    for y in range(h):
        d = rng.randint(-6, 8)
        draw.line([(0, y), (w, y)], fill=(48 + d, 56 + d, 72 + d), width=1)
    return img


def _build_delivery_pad() -> Image.Image:
    w, h = 256, 256
    img = Image.new("RGB", (w, h), (44, 52, 64))
    draw = ImageDraw.Draw(img)
    # Hazard yellow/amber border stripes
    draw.rectangle([4, 4, w - 5, h - 5], outline=(234, 179, 8), width=10)
    for x in range(18, w - 18, 28):
        draw.rectangle([x, 4, min(x + 12, w - 12), 14], fill=(30, 36, 46))
        draw.rectangle([x, h - 15, min(x + 12, w - 12), h - 5], fill=(30, 36, 46))
    font = _get_font(24)
    draw.text((w // 2, h // 2 - 14), "DELIVERY", fill=(250, 204, 21), font=font, anchor="mm")
    draw.text((w // 2, h // 2 + 16), "KHU NHẬN HÀNG", fill=(226, 232, 240), font=_get_font(18), anchor="mm")
    return img


def ensure_all_assets():
    """Tạo toàn bộ thư mục chuẩn, texture, material maps, artwork thẻ, icon và âm thanh."""
    for d in (
        TEXTURE_DIR,
        MATERIAL_TEX_DIR,
        ICON_DIR,
        CARD_DIR,
        AUDIO_DIR,
        "assets/models/characters",
        "assets/models/furniture",
        "assets/models/products",
        "assets/models/environment",
        "assets/animations",
    ):
        os.makedirs(d, exist_ok=True)

    textures = {
        f"{TEXTURE_DIR}/wood_floor.png": _build_wood_floor,
        f"{TEXTURE_DIR}/wall_cream.png": _build_wall_cream,
        f"{TEXTURE_DIR}/wall_navy.png": _build_wall_navy,
        f"{TEXTURE_DIR}/ceiling_tile.png": _build_ceiling_tile,
        f"{TEXTURE_DIR}/sidewalk.png": _build_sidewalk,
        f"{TEXTURE_DIR}/asphalt.png": _build_asphalt,
        f"{TEXTURE_DIR}/rug_welcome.png": _build_rug_welcome,
        f"{TEXTURE_DIR}/rug_arena.png": _build_rug_arena,
        f"{TEXTURE_DIR}/playmat.png": _build_playmat,
        f"{TEXTURE_DIR}/cardboard.png": _build_cardboard,
        f"{TEXTURE_DIR}/shop_banner.png": _build_shop_banner,
        f"{TEXTURE_DIR}/sign_open.png": lambda: _build_open_closed(True),
        f"{TEXTURE_DIR}/sign_closed.png": lambda: _build_open_closed(False),
        f"{TEXTURE_DIR}/poster_1.png": lambda: _build_poster(0),
        f"{TEXTURE_DIR}/poster_2.png": lambda: _build_poster(1),
        f"{TEXTURE_DIR}/poster_3.png": lambda: _build_poster(2),
        f"{TEXTURE_DIR}/pack_basic.png": lambda: _build_pack_art("Basic"),
        f"{TEXTURE_DIR}/pack_elemental.png": lambda: _build_pack_art("Elemental"),
        f"{TEXTURE_DIR}/pack_dragon.png": lambda: _build_pack_art("Dragon"),
        f"{TEXTURE_DIR}/card_back.png": _build_card_back,
        f"{TEXTURE_DIR}/foil_sheen.png": _build_foil_sheen,
        f"{TEXTURE_DIR}/vending_front.png": _build_vending_front,
        f"{TEXTURE_DIR}/clock_face.png": _build_clock_face,
        f"{MATERIAL_TEX_DIR}/wood_grain.png": _build_wood_grain_mat,
        f"{MATERIAL_TEX_DIR}/steel_brushed.png": _build_steel_brushed_mat,
        f"{MATERIAL_TEX_DIR}/delivery_pad.png": _build_delivery_pad,
    }
    for path, fn in textures.items():
        _save_if_missing(path, fn)

    for card in CARD_CATALOG:
        path = card.artwork_path
        _save_if_missing(path, lambda c=card: _build_card_art(c))

    for kind in ("pc", "album", "pack", "stock", "save", "menu", "coin", "customer", "clock"):
        _save_if_missing(f"{ICON_DIR}/{kind}.png", lambda k=kind: _build_icon(k))

    audio_builders = {
        f"{AUDIO_DIR}/bgm_cozy_shop.wav": _gen_bgm_cozy,
        f"{AUDIO_DIR}/footstep.wav": lambda: _gen_noise_burst(0.09, 0.28),
        f"{AUDIO_DIR}/door_bell.wav": lambda: _gen_tone_sequence([(1318.5, 0.16, 0.45), (1046.5, 0.28, 0.45)]),
        f"{AUDIO_DIR}/checkout.wav": lambda: _gen_tone_sequence([(1567.98, 0.08, 0.45), (2093.0, 0.18, 0.45)]),
        f"{AUDIO_DIR}/pack_rip.wav": lambda: _gen_noise_burst(0.38, 0.55),
        f"{AUDIO_DIR}/card_flip.wav": lambda: _gen_noise_burst(0.08, 0.35),
        f"{AUDIO_DIR}/rare_pull.wav": lambda: _gen_tone_sequence([
            (523.25, 0.08, 0.35),
            (659.25, 0.08, 0.35),
            (783.99, 0.08, 0.38),
            (987.77, 0.09, 0.40),
            (1174.66, 0.30, 0.45),
        ]),
        f"{AUDIO_DIR}/ui_click.wav": lambda: _gen_tone_sequence([(760.0, 0.045, 0.28)]),
    }
    for path, fn in audio_builders.items():
        if not os.path.exists(path):
            _write_wav(path, fn())
