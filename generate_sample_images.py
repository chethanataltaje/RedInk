"""Generate 3 realistic, messy CBSE Class 10 notebook sample images.

Includes authentic features of real student notebooks:
  - Warm slightly uneven desk-lit ruled paper
  - Organic baseline drift, slant/size jitter, and uneven spacing
  - Scratched-out mistakes with pen scribbles and right-side Rough Work margin
  - Classic NCERT/CBSE Class 10 problems (Trigonometry, Quadratics, AP)

Creates:
  - static/samples/sample1_trigonometry.png
  - static/samples/sample2_quadratics.png
  - static/samples/sample3_ap.png
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE_DIR = Path(__file__).resolve().parent
SAMPLES_DIR = BASE_DIR / "static" / "samples"

WIDTH = 1040
HEIGHT = 800
MARGIN_X = 110
LINE_START_Y = 128
LINE_SPACING = 62

PAPER_BASE = (247, 242, 230)
RULE_BLUE = (190, 208, 232)
MARGIN_PINK = (224, 144, 152)
QUESTION_INK = (28, 32, 42)
STUDENT_INK = (22, 52, 132)
SCRIBBLE_INK = (32, 60, 138)
ROUGH_INK = (65, 75, 95)


def _load_font(candidates: Iterable[str], size: int) -> ImageFont.ImageFont:
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _create_realistic_notebook(seed: int, with_rough_margin: bool = False) -> Image.Image:
    """Create ruled notebook paper with warm lighting falloff, subtle noise, and optional rough-work margin."""
    rng = random.Random(seed)
    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER_BASE)

    # Soft desk lighting gradient (slightly warmer/darker near bottom-right corner)
    px = img.load()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            vignette = int(12 * ((x / WIDTH - 0.35) ** 2 + (y / HEIGHT - 0.35) ** 2))
            grain = rng.randint(-5, 4)
            r = max(210, min(255, PAPER_BASE[0] - vignette + grain))
            g = max(204, min(252, PAPER_BASE[1] - vignette + grain))
            b = max(190, min(244, PAPER_BASE[2] - vignette - 2 + grain))
            px[x, y] = (r, g, b)

    draw = ImageDraw.Draw(img)

    # Ruled lines with very slight hand-printed wobble
    for y in range(LINE_START_Y, HEIGHT - 30, LINE_SPACING):
        draw.line([(0, y), (WIDTH, y + rng.randint(-1, 1))], fill=RULE_BLUE, width=2)

    # Double pink margin
    draw.line([(MARGIN_X, 0), (MARGIN_X, HEIGHT)], fill=MARGIN_PINK, width=2)
    draw.line([(MARGIN_X + 5, 0), (MARGIN_X + 5, HEIGHT)], fill=MARGIN_PINK, width=1)

    # Optional vertical rough-work margin line on the right (no header label, just like a real notebook)
    if with_rough_margin:
        rx = 765
        draw.line([(rx, 130), (rx - 4, HEIGHT - 35)], fill=ROUGH_INK, width=2)

    # Binder holes
    for hy in (145, HEIGHT // 2, HEIGHT - 145):
        draw.ellipse([(28, hy - 18), (64, hy + 18)], fill=(216, 211, 200), outline=(180, 175, 165), width=2)

    return img


def _draw_messy_line(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font_candidates: list[str],
    base_size: int,
    color: tuple[int, int, int],
    rng: random.Random,
    crossed_out: bool = False,
) -> tuple[int, int, int, int]:
    """Render organic student handwriting with baseline drift, size jitter, and optional scribble cross-out."""
    cursor_x = float(x)
    drift_y = rng.uniform(-2.0, 2.0)
    min_x, min_y = int(x), int(y)
    max_x, max_y = int(x), int(y + base_size)

    active_sqrt: Optional[tuple[float, float]] = None
    sqrt_paren_depth = 0
    sqrt_started_paren = False

    i = 0
    while i < len(text):
        ch = text[i]
        drift_y = max(-4.5, min(4.5, drift_y + rng.uniform(-1.3, 1.3)))
        dx = rng.uniform(-0.8, 1.0)
        size_jitter = base_size + rng.randint(-2, 2)
        font = _load_font(font_candidates, size_jitter)

        if ch == "√":
            rx = cursor_x + 2
            ry = y + 9 + drift_y
            has_group = i + 1 < len(text) and text[i + 1] == "("
            draw.line(
                [(rx, ry + 8), (rx + 5, ry + 8), (rx + 10, ry + 22), (rx + 18, ry - 7)],
                fill=color,
                width=2,
            )
            if has_group:
                active_sqrt = (rx + 18, ry - 7)
                sqrt_paren_depth = 0
                sqrt_started_paren = False
            else:
                draw.line([(rx + 18, ry - 7), (rx + 46, ry - 7)], fill=color, width=2)
            cursor_x += 23
            max_x = max(max_x, int(cursor_x + 20))
            i += 1
            continue

        draw.text((cursor_x + dx, y + drift_y), ch, font=font, fill=color)
        bbox = draw.textbbox((0, 0), ch, font=font)
        advance = (bbox[2] - bbox[0]) + (rng.uniform(0.5, 2.2) if ch != " " else rng.uniform(6.0, 10.0))
        cursor_x += advance
        max_x = max(max_x, int(cursor_x))
        min_y = min(min_y, int(y + drift_y))
        max_y = max(max_y, int(y + drift_y + base_size))

        if active_sqrt is not None:
            if ch == "(":
                sqrt_paren_depth += 1
                sqrt_started_paren = True
            elif ch == ")":
                sqrt_paren_depth -= 1
                if sqrt_started_paren and sqrt_paren_depth <= 0:
                    sx, sy = active_sqrt
                    draw.line([(sx, sy), (cursor_x + 4, sy)], fill=color, width=2)
                    active_sqrt = None

        i += 1

    if active_sqrt is not None:
        sx, sy = active_sqrt
        draw.line([(sx, sy), (cursor_x + 4, sy)], fill=color, width=2)

    if crossed_out:
        # Realistic messy pen strike-through + loop scribble over abandoned work
        mid_y = (min_y + max_y) // 2 + 2
        pts = []
        steps = 14
        for s in range(steps + 1):
            px = min_x - 6 + (max_x - min_x + 16) * (s / steps)
            py = mid_y + math.sin(s * 1.4) * 7 + rng.uniform(-2, 2)
            pts.append((px, py))
        draw.line(pts, fill=SCRIBBLE_INK, width=3)
        draw.line([(min_x - 4, mid_y + 4), (max_x + 8, mid_y - 6)], fill=SCRIBBLE_INK, width=2)

    return min_x, min_y, max_x, max_y


def generate_trigonometry_sample(out_path: Path) -> None:
    """CBSE Class 10 Ch.9 NCERT-style: 30 m from foot of tower, angle 60° -> swapped tan ratio + scratch."""
    rng = random.Random(401)
    img = _create_realistic_notebook(seed=401, with_rough_margin=False)
    draw = ImageDraw.Draw(img)

    q_font = _load_font(["segoepr.ttf", "DejaVuSans.ttf", "arial.ttf"], 23)
    hand_fonts = ["Inkfree.ttf", "segoepr.ttf", "comic.ttf", "arial.ttf"]
    label_font = _load_font(hand_fonts, 24)

    draw.text((130, 32), "Q1. From a point 30 m away from the foot of a tower,", font=q_font, fill=QUESTION_INK)
    draw.text((130, 68), "the angle of elevation of its top is 60°. Find the height (h).", font=q_font, fill=QUESTION_INK)

    # Hand-drawn uneven right triangle sketch on right
    tri_top = (765, 235)
    tri_corner = (765, 455)
    tri_right = (955, 455)
    draw.line([tri_top, tri_corner, tri_right, tri_top], fill=ROUGH_INK, width=3)
    draw.line([(765, 437), (783, 437), (783, 455)], fill=ROUGH_INK, width=2)
    draw.text((715, 335), "h", font=label_font, fill=ROUGH_INK)
    draw.text((835, 464), "30 m", font=label_font, fill=ROUGH_INK)
    draw.text((875, 418), "60°", font=label_font, fill=ROUGH_INK)

    base_y = LINE_START_Y + 56
    entries = [
        ("Soln:", False),
        ("Given: Base = 30 m,  Angle = 60°", False),
        ("tan 60° = 30 / h", False),      # Active broken step (flipped opp/adj)
        ("√3 = 30 / h", False),
        ("h = 30 / √3 = 10√3 m", False),
    ]
    for idx, (line, scratched) in enumerate(entries):
        y = base_y + idx * LINE_SPACING
        _draw_messy_line(draw, 134 + rng.randint(-4, 6), y, line, hand_fonts, 33, STUDENT_INK, rng, crossed_out=scratched)

    # Very light camera softness (realistic phone shot, still sharp)
    img = img.filter(ImageFilter.GaussianBlur(radius=0.35))
    img.save(out_path, format="PNG")


def generate_quadratics_sample(out_path: Path) -> None:
    """CBSE Class 10 Ch.4 Quadratic Equations: Solve (2x - 3)^2 = 25 with rough margin & dropped middle term."""
    rng = random.Random(502)
    img = _create_realistic_notebook(seed=502, with_rough_margin=True)
    draw = ImageDraw.Draw(img)

    q_font = _load_font(["segoepr.ttf", "DejaVuSans.ttf", "arial.ttf"], 24)
    hand_fonts = ["Inkfree.ttf", "segoepr.ttf", "comic.ttf", "arial.ttf"]

    draw.text((130, 34), "Q2. Solve the quadratic equation for x:", font=q_font, fill=QUESTION_INK)
    draw.text((168, 72), "(2x - 3)² = 25", font=q_font, fill=QUESTION_INK)

    # Rough work scribble in right margin
    _draw_messy_line(draw, 792, 200, "25 - 9 = 16", hand_fonts, 24, ROUGH_INK, rng)
    _draw_messy_line(draw, 795, 255, "16 / 4 = 4", hand_fonts, 24, ROUGH_INK, rng)
    _draw_messy_line(draw, 795, 315, "2x² - 3", hand_fonts, 24, ROUGH_INK, rng, crossed_out=True)

    base_y = LINE_START_Y + 56
    entries = [
        ("Soln:", False),
        ("(2x - 3)² = 25", False),
        ("2x² - 3² = 25", True),         # Scratched-out rough false start
        ("4x² + 9 = 25", False),         # Active broken step: dropped -12x
        ("4x² = 16", False),
        ("x² = 4  =>  x = ±2", False),
    ]
    for idx, (line, scratched) in enumerate(entries):
        y = base_y + idx * LINE_SPACING
        _draw_messy_line(draw, 136 + rng.randint(-4, 6), y, line, hand_fonts, 33, STUDENT_INK, rng, crossed_out=scratched)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.35))
    img.save(out_path, format="PNG")


def generate_ap_sample(out_path: Path) -> None:
    """Class 10 Arithmetic Progressions: Which term of AP 21, 18, 15, ... is -81?"""
    rng = random.Random(603)
    img = _create_realistic_notebook(seed=603, with_rough_margin=False)
    draw = ImageDraw.Draw(img)

    q_font = _load_font(["segoepr.ttf", "DejaVuSans.ttf", "arial.ttf"], 24)
    hand_fonts = ["Inkfree.ttf", "segoepr.ttf", "comic.ttf", "arial.ttf"]

    draw.text((130, 34), "Q3. Which term of the AP:  21,  18,  15,  ...", font=q_font, fill=QUESTION_INK)
    draw.text((168, 72), "is -81?", font=q_font, fill=QUESTION_INK)

    base_y = LINE_START_Y + 56
    entries = [
        ("Soln:", False),
        ("a = 21,  d = 18 - 21 = -3,  t = -81", False),
        ("-81 = 21 + n(-3)", False),      # Active broken step: used n instead of (n - 1)
        ("-102 = -3n", False),
        ("n = 34", False),
    ]
    for idx, (line, scratched) in enumerate(entries):
        y = base_y + idx * LINE_SPACING
        _draw_messy_line(draw, 134 + rng.randint(-4, 6), y, line, hand_fonts, 33, STUDENT_INK, rng, crossed_out=scratched)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.35))
    img.save(out_path, format="PNG")


def generate_correct_sample(out_path: Path) -> None:
    """Class 10 Coordinate Geometry: Distance between A(2, 3) and B(4, 1) solved 100% accurately."""
    rng = random.Random(704)
    img = _create_realistic_notebook(seed=704, with_rough_margin=False)
    draw = ImageDraw.Draw(img)

    q_font = _load_font(["segoepr.ttf", "DejaVuSans.ttf", "arial.ttf"], 24)
    hand_fonts = ["Inkfree.ttf", "segoepr.ttf", "comic.ttf", "arial.ttf"]

    draw.text((130, 34), "Q4. Find the distance between A(2, 3) and B(4, 1).", font=q_font, fill=QUESTION_INK)

    base_y = LINE_START_Y + 56
    entries = [
        ("Soln:", False),
        ("x1 = 2,  y1 = 3,   x2 = 4,  y2 = 1", False),
        ("d = √((x2 - x1)² + (y2 - y1)²)", False),
        ("d = √((4 - 2)² + (1 - 3)²)", False),
        ("d = √(4 + 4) = √8 = 2√2 units", False),
    ]
    for idx, (line, scratched) in enumerate(entries):
        y = base_y + idx * LINE_SPACING
        _draw_messy_line(draw, 134 + rng.randint(-4, 6), y, line, hand_fonts, 33, STUDENT_INK, rng, crossed_out=scratched)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.35))
    img.save(out_path, format="PNG")


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    trig_path = SAMPLES_DIR / "sample1_trigonometry.png"
    quad_path = SAMPLES_DIR / "sample2_quadratics.png"
    ap_path = SAMPLES_DIR / "sample3_ap.png"
    correct_path = SAMPLES_DIR / "sample4_correct.png"

    generate_trigonometry_sample(trig_path)
    generate_quadratics_sample(quad_path)
    generate_ap_sample(ap_path)
    generate_correct_sample(correct_path)

    print(f"Generated: {trig_path}")
    print(f"Generated: {quad_path}")
    print(f"Generated: {ap_path}")
    print(f"Generated: {correct_path}")


if __name__ == "__main__":
    main()
