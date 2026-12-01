import random
from io import BytesIO

from PIL import Image

COLORS: list[tuple[int, int, int]] = [
    (80, 120, 200),   # мягкий синий
    (99, 102, 241),   # индиго
    (139, 92, 246),   # фиолетовый
    (168, 85, 247),   # аметистовый
    (236, 72, 153),   # розовый
    (244, 63, 94),    # коралловый
    (239, 68, 68),    # красный
    (249, 115, 22),   # оранжевый
    (217, 119, 6),    # янтарный
    (101, 163, 13),   # лаймовый
    (34, 160, 107),   # зелёный
    (13, 148, 136),   # бирюзовый
    (6, 182, 212),    # циан
    (14, 165, 233),   # голубой
    (71, 85, 105),    # серо-синий
    (190, 75, 125),   # ягодный
]

def generate_avatar() -> bytes:
    size = 5
    center = size // 2
    scale = 50
    bg_color = "white"
    fg_color = random.choice(COLORS)

    image = Image.new("RGB", (size, size), color=bg_color)

    painted = False

    for y in range(size):
        for x in range((size + 1) // 2):
            if random.getrandbits(1):
                image.putpixel((x, y), fg_color)
                image.putpixel((size - 1 - x, y), fg_color)
                painted = True

    # если ничего не закрасилось - закрасим центр
    if not painted:
        image.putpixel((center, center), fg_color)

    image = image.resize((size * scale, size * scale), resample=Image.Resampling.NEAREST)

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()