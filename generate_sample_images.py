"""Generate 2 realistic handwritten-style Class 10 notebook sample images.

Creates:
  - static/samples/sample1_trigonometry.png
  - static/samples/sample2_quadratics.png

Run directly with:
    python generate_sample_images.py
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
SAMPLES_DIR = BASE_DIR / "static" / "samples"

WIDTH = 1000
HEIGHT = 760
MARGIN_X = 112
LINE_START_Y = 120
LINE_SPACING = 62

PAPER_BG = (251, 248, 240)
RULE_BLUE = (203, 219, 240)
MARGIN_PINK = (232, 152, 160)
QUESTION_INK = (30, 41, 59)
STUDENT_INK = (24, 58, 138)
SKETCH_INK = (51, 65, 85)


def _load_font(candidates: Iterable[str], size: int) -> ImageFont.ImageFont:
    """Load the first available font from candidate names with safe fallback."""
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _create_notebook_page(seed: int) -> Image.Image:
    """Draw ruled notebook paper with a red margin line, hole punches, and subtle grain."""
    rng = random.Random(seed)
    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER_BG)
    draw = ImageDraw.Draw(img)

    # Subtle paper grain speckles
    for _ in range(2500):
        px = rng.randint(0, WIDTH - 1)
        py = rng.randint(0, HEIGHT - 1)
        shade = rng.randint(236, 247)
        img.putpixel((px, py), (shade, shade - 3, shade - 9))

    # Horizontal ruled lines
    for y in range(LINE_START_Y, HEIGHT - 30, LINE_SPACING):
        draw.line([(0, y), (WIDTH, y)], fill=RULE_BLUE, width=2)

    # Double pink/red margin line
    draw.line([(MARGIN_X, 0), (MARGIN_X, HEIGHT)], fill=MARGIN_PINK, width=2)
    draw.line([(MARGIN_X + 5, 0), (MARGIN_X + 5, HEIGHT)], fill=MARGIN_PINK, width=1)

    # Three-hole punches along the left margin
    for hy in (140, HEIGHT // 2, HEIGHT - 140):
        draw.ellipse([(32, hy - 18), (68, hy + 18)], fill=(228, 224, 214), outline=(195, 190, 180), width=2)

    return img


def _draw_handwritten_line(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.ImageFont,
    color: tuple[int, int, int],
    rng: random.Random,
    jitter: bool = True,
) -> None:
    """Render text character-by-character with organic jitter and a custom √ stroke."""
    cursor_x = float(x)
    i = 0
    while i < len(text):
        ch = text[i]
        dy = rng.uniform(-1.3, 1.3) if jitter else 0.0
        dx = rng.uniform(-0.3, 0.5) if jitter else 0.0

        if ch == "√":
            # Draw a realistic handwritten radical sign + clean roof above the next digit
            rx = cursor_x + 2
            ry = y + 10 + dy
            draw.line(
                [(rx, ry + 8), (rx + 5, ry + 8), (rx + 10, ry + 22), (rx + 18, ry - 7), (rx + 46, ry - 7)],
                fill=color,
                width=2,
            )
            cursor_x += 22
            i += 1
            continue

        draw.text((cursor_x + dx, y + dy), ch, font=font, fill=color)
        bbox = draw.textbbox((0, 0), ch, font=font)
        advance = (bbox[2] - bbox[0]) + (1.4 if ch != " " else 7.0)
        cursor_x += advance
        i += 1


def generate_trigonometry_sample(out_path: Path) -> None:
    """Create Sample 1: Heights & Distances problem with a swapped tan(60°) ratio."""
    rng = random.Random(101)
    img = _create_notebook_page(seed=101)
    draw = ImageDraw.Draw(img)

    q_font = _load_font(["segoepr.ttf", "DejaVuSans.ttf", "arial.ttf"], 25)
    hand_font = _load_font(["Inkfree.ttf", "segoepr.ttf", "comic.ttf", "arial.ttf"], 34)
    label_font = _load_font(["Inkfree.ttf", "segoepr.ttf", "arial.ttf"], 25)

    # Question header above the ruled solution area
    draw.text((135, 36), "Q1. A 30 m tall tower casts a shadow on the ground.", font=q_font, fill=QUESTION_INK)
    draw.text((135, 74), "The sun's angle of elevation is 60°. Find the shadow length.", font=q_font, fill=QUESTION_INK)

    # Hand-drawn right triangle diagram positioned cleanly on the right
    tri_top = (755, 255)
    tri_corner = (755, 455)
    tri_right = (945, 455)
    draw.line([tri_top, tri_corner, tri_right, tri_top], fill=SKETCH_INK, width=3)
    # Right-angle square marker
    draw.line([(755, 437), (773, 437), (773, 455)], fill=SKETCH_INK, width=2)
    draw.text((685, 338), "30 m", font=label_font, fill=SKETCH_INK)
    draw.text((838, 464), "x", font=label_font, fill=SKETCH_INK)
    draw.text((852, 420), "60°", font=label_font, fill=SKETCH_INK)

    # Student's handwritten solution lines sitting cleanly on ruled lines
    lines = [
        "Solution:",
        "Given: h = 30 m,  Angle = 60°",
        "Let shadow length = x",
        "tan 60° = x / 30",      # Broken step: swapped adj/opp instead of opp/adj
        "√3 = x / 30",
        "x = 30√3 m",
    ]
    base_y = LINE_START_Y + 62
    for idx, line in enumerate(lines):
        y = base_y + idx * LINE_SPACING
        _draw_handwritten_line(draw, 142, y, line, hand_font, STUDENT_INK, rng)

    img.save(out_path, format="PNG")


def generate_quadratics_sample(out_path: Path) -> None:
    """Create Sample 2: Binomial/Quadratic problem dropping the -2ab middle term."""
    rng = random.Random(202)
    img = _create_notebook_page(seed=202)
    draw = ImageDraw.Draw(img)

    q_font = _load_font(["segoepr.ttf", "DejaVuSans.ttf", "arial.ttf"], 26)
    hand_font = _load_font(["Inkfree.ttf", "segoepr.ttf", "comic.ttf", "arial.ttf"], 35)

    draw.text((135, 38), "Q2. Expand and solve for x:", font=q_font, fill=QUESTION_INK)
    draw.text((175, 78), "(x - 3)² = 16", font=q_font, fill=QUESTION_INK)

    lines = [
        "Solution:",
        "(x - 3)² = 16",
        "x² + 9 = 16",           # Broken step: dropped -6x middle term
        "x² = 16 - 9",
        "x² = 7",
        "x = ±√7",
    ]
    base_y = LINE_START_Y + 62
    for idx, line in enumerate(lines):
        y = base_y + idx * LINE_SPACING
        _draw_handwritten_line(draw, 145, y, line, hand_font, STUDENT_INK, rng)

    img.save(out_path, format="PNG")


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    trig_path = SAMPLES_DIR / "sample1_trigonometry.png"
    quad_path = SAMPLES_DIR / "sample2_quadratics.png"

    generate_trigonometry_sample(trig_path)
    generate_quadratics_sample(quad_path)

    print(f"Generated: {trig_path}")
    print(f"Generated: {quad_path}")


if __name__ == "__main__":
    main()
