"""Hệ thống giao diện dark-navy chuẩn RGBA, bo góc, viền và bóng đổ."""
from ursina import Button, Entity, Quad, Text, color

# Màu chuẩn sử dụng color.rgba32 / color.rgb32 để tránh lỗi trắng màn hình của color.rgba(0..255)
C_BG = color.rgba32(15, 23, 42, 230)
C_BG_DEEP = color.rgba32(10, 15, 28, 244)
C_PANEL = color.rgba32(22, 32, 54, 236)
C_CARD = color.rgba32(30, 41, 59, 235)
C_CARD_HOVER = color.rgba32(45, 62, 92, 245)
C_BORDER = color.rgba32(71, 85, 105, 185)
C_SHADOW = color.rgba32(2, 6, 23, 135)

C_GOLD = color.rgb32(250, 204, 21)
C_GREEN = color.rgb32(74, 222, 128)
C_GREEN_DARK = color.rgb32(22, 101, 52)
C_CYAN = color.rgb32(56, 189, 248)
C_BLUE = color.rgb32(37, 99, 235)
C_RED = color.rgb32(248, 113, 113)
C_RED_DARK = color.rgb32(153, 42, 42)
C_AMBER = color.rgb32(245, 158, 11)
C_TEXT = color.rgb32(241, 245, 249)
C_MUTED = color.rgb32(148, 163, 184)


def make_panel(
    parent,
    size=(0.4, 0.2),
    pos=(0, 0),
    origin=(0, 0),
    radius=0.06,
    bg=C_BG,
    border_color=C_BORDER,
    shadow=True,
    z=0.0,
) -> Entity:
    """Tạo khung panel bo góc có viền nhẹ và bóng đổ trên camera.ui."""
    w, h = size
    aspect = max(0.2, w / max(0.001, h))
    holder = Entity(parent=parent, position=(pos[0], pos[1], z))

    if shadow:
        Entity(
            parent=holder,
            model=Quad(radius=radius, aspect=aspect),
            origin=origin,
            position=(0.005, -0.007, 0.02),
            scale=(w, h, 1),
            color=C_SHADOW,
            unlit=True,
        )
    if border_color is not None:
        Entity(
            parent=holder,
            model=Quad(radius=radius, aspect=aspect),
            origin=origin,
            position=(0, 0, 0.01),
            scale=(w + 0.006, h + 0.006, 1),
            color=border_color,
            unlit=True,
        )
    body = Entity(
        parent=holder,
        model=Quad(radius=radius, aspect=aspect),
        origin=origin,
        position=(0, 0, 0),
        scale=(w, h, 1),
        color=bg,
        unlit=True,
    )
    holder.body = body
    return holder


def make_button(
    parent,
    text: str,
    size=(0.24, 0.055),
    pos=(0, 0),
    bg=C_CARD,
    text_color=C_TEXT,
    text_scale=0.80,
    radius=0.14,
    on_click=None,
    z=-0.02,
    border_color=C_BORDER,
) -> Button:
    """Tạo nút bo góc phong cách tối hiện đại có hiệu ứng hover."""
    w, h = size
    aspect = max(0.2, w / max(0.001, h))
    btn = Button(
        parent=parent,
        text=text,
        model=Quad(radius=radius, aspect=aspect),
        scale=(w, h),
        position=(pos[0], pos[1], z),
        color=bg,
        highlight_color=bg.tint(0.14),
        pressed_color=bg.tint(-0.10),
        text_color=text_color,
        highlight_scale=1.02,
        pressed_scale=0.98,
        on_click=on_click,
    )
    if btn.text_entity is not None:
        btn.text_entity.scale *= text_scale
        btn.text_entity.z = -0.02
    if border_color is not None:
        Entity(
            parent=btn,
            model=Quad(radius=radius, aspect=aspect),
            position=(0, 0, 0.02),
            scale=(1.025, 1.06, 1),
            color=border_color,
            unlit=True,
        )
    return btn


def make_progress_bar(
    parent,
    size=(0.28, 0.014),
    pos=(0, 0),
    fill_color=C_GREEN,
    bg_color=color.rgba32(30, 41, 59, 235),
    z=-0.02,
):
    """Tạo thanh tiến trình bo góc và trả về (container, set_ratio_fn)."""
    w, h = size
    aspect = max(0.2, w / max(0.001, h))
    track = Entity(
        parent=parent,
        model=Quad(radius=0.45, aspect=aspect),
        origin=(-0.5, 0),
        position=(pos[0], pos[1], z),
        scale=(w, h, 1),
        color=bg_color,
        unlit=True,
    )
    fill = Entity(
        parent=parent,
        model=Quad(radius=0.45, aspect=aspect),
        origin=(-0.5, 0),
        position=(pos[0], pos[1], z - 0.005),
        scale=(max(0.001, w * 0.5), h, 1),
        color=fill_color,
        unlit=True,
    )

    def set_ratio(ratio: float):
        r = max(0.0, min(1.0, ratio))
        fill.enabled = r > 0.005
        fill.scale_x = max(0.004, w * r)

    return track, set_ratio
