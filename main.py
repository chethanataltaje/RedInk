"""FastAPI backend for RedInk — Visual Maths Error Debugger."""

from __future__ import annotations

import hashlib
import io
import os
import re
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat

try:
    import pillow_heif  # Optional HEIC support if installed

    pillow_heif.register_heif_opener()
    HEIF_SUPPORTED = True
except ImportError:
    HEIF_SUPPORTED = False

from math_verifier import are_equivalent, verify_student_step
from schemas import (
    AnalyzeResponse,
    AskDoubtRequest,
    AskDoubtResponse,
    AttemptStep,
    RevealStepRequest,
    RevealStepResponse,
    VerifyFixLLMOutput,
    VerifyFixRequest,
    VerifyFixResponse,
    VerifyTwinLLMOutput,
    VerifyTwinRequest,
    VerifyTwinResponse,
    VisualParams,
)

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_IMAGE_BYTES = 25 * 1024 * 1024  # 25 MB raw upload limit (client + server downscale before Gemini)
MAX_GEMINI_DIMENSION = 1400  # Keeps handwriting crisp while cutting upload & vision token latency

# In-memory cache keyed by image SHA-256 so repeated sample/demo clicks take <50ms & 0 quota
_ANALYSIS_CACHE: dict[str, AnalyzeResponse] = {}

ANALYZE_SYSTEM_PROMPT = """You are RedInk, a calm, sharp Class 10 mathematics teacher marking a student's handwritten notebook with a red pen.

CRITICAL PEDAGOGICAL RULES:
1. NEVER dump or reveal the final numerical/algebraic answer to the overall question.
2. First locate `question_bbox` around the question statement at the top, then read every active handwritten solution line below it in top-to-bottom reading order into `steps`.
   - For EACH step in `steps`, fill its tight `[ymin, xmin, ymax, xmax]` `bbox` (0-1000 scale, where 0 is top of image and 1000 is bottom) covering ONLY that single line's ink (strictly below `question_bbox` and sequentially ordered from top to bottom without skipping or shifting a line).
   - Ignore any lines that are crossed out, scribbled over, or in a separate rough-work margin—only evaluate the student's active solution steps.
3. First-Error-Wins Rule: Always pinpoint ONLY the earliest broken step (`error_step_number`) where reasoning or algebra breaks down, because fixing the root step invalidates downstream cascading errors.
4. Return `broken_line_text` and `error_bbox` matching that exact `error_step_number` step (`steps[error_step_number - 1].bbox`):
   - `error_bbox` MUST enclose ONLY the broken equation/expression line (e.g. `cos 30° = h / 20`, including its bottom `/ 20` denominator) and MUST NOT box the previous variable-definition line above it (e.g. `height = h`).
5. Classify the mistake into the best visual engine (`visual_type`):
   - "trig_triangle": Trigonometry / Heights & Distances (wrong ratio like sin/cos/tan, swapped opp/adj/hyp, wrong elevation angle).
     * If a slant/hypotenuse is given (rope, ladder, kite string, sin/cos ratio), set `trig_scenario="hypotenuse"`, `hypotenuse` = slant length (e.g. 20), `angle_deg` = angle (e.g. 30), `student_ratio_label` (e.g. "cos 30° = adj / hyp"), `expected_ratio_label` (e.g. "sin 30° = opp / hyp"), `unit`. (Leave `height` null unless height itself is a given constant.)
     * If a tower/pole height and ground shadow/distance are involved (tan/cot ratio), set `trig_scenario="shadow"`, `height` = vertical height, `student_base`, `expected_base`, `angle_deg`, `student_ratio_label`, `expected_ratio_label`, `unit`.
   - "area_box": Expanding/factoring (a ± b)^2, quadratics, completing the square, dropped 2ab middle term, or sign error in expansion. Populate `term_a`, `term_b`, `operator` ('+' or '-'), `test_x` (default 7), `rhs_value`, `student_dropped_middle`, `student_sign_error`.
   - "balance_scale": Algebraic/linear/fractional equations where LHS ≠ RHS can be tested with a number. Populate `test_var`, `test_value` (e.g. 5), `before_expr`, `broken_expr`, `lhs_before`, `rhs_before`, `lhs_broken`, `rhs_broken`, and simple JS expressions `expr_lhs` / `expr_rhs` in variable x if applicable.
   - "step_compare": Non-equation topics like Geometry proofs, Circles/Tangents, Similar Triangles, Arithmetic Progressions (AP), Coordinate Geometry, Mensuration, Statistics, or Probability. Populate `rule_name`, `valid_step_label`, `broken_claim_label`, `faulty_part` (describe the flaw WITHOUT giving away the fix word like 'instead of subtracting'), `check_var`, `student_rule_expr` (MUST use variable `x` so slider updates live—never plug in the problem's exact constants that reveal the answer; leave null if qualitative), `true_rule_expr` (in `x`), and `check_unit`.
6. Write 3 strictly progressive Socratic nudges in clear, encouraging English (NEVER reveal the final answer OR give away the fix operation in Hint 1):
   - `nudge_level_1` (Quick Clue): Visual-first clue ONLY—point out the contradiction in the diagram/scale (`Step 1` vs `Step 2`) and ask ONE open noticing question. **FORBIDDEN in Hint 1:** NEVER tell the student *what operation to do* (e.g. do NOT say "multiply by x", "use sine", "add -2ab", or mention specific replacement terms like `3x`). Let them spot *where* it broke first!
   - `nudge_level_2` (Break It Down): Isolate the underlying general rule (using different numbers or an abstract pattern like `a/k + b = c`, NOT their exact terms) to explain *why* the error happened.
   - `nudge_level_3` (Fill the Blank): Put `[ ? ]` directly in place of the broken/missing piece inside `broken_line_text` while keeping the student's valid terms intact (e.g. `x^2 - 1 = [ ? ]` or `[ ? ] = h / 20` or `4x^2 - [ ? ] + 9 = 25`). Keep all fixed/missing numbers hidden behind `[ ? ]`.
7. Make `twin_question` a super short 1-line (<15 words) check testing ONLY the **single broken step/transformation** with **COMPLETELY DIFFERENT numbers** than the uploaded photo—NEVER ask to "Find the roots of..." or "Solve..." a multi-step problem! (Examples: `"Clear the fraction in: x - 2/x = 1"` -> `twin_answer = "x^2 - 2 = x"`; `"14 m ladder at 45° to ground. Write the trig equation for height h:"` -> `twin_answer = "sin 45° = h / 14"`; `"Expand (x - 4)²:"` -> `twin_answer = "x^2 - 8x + 16"`). Never reuse the uploaded photo's numbers or spoil which trig ratio/sign to use.
8. Image clarity check:
   - If the photo is too blurry, shadowed, cropped mid-equation, upside-down, or illegible to read the steps confidently, set `is_image_clear=false` and explain specifically in `clarity_issue` how to retake it (e.g. "Hold the camera closer and steady—the bottom steps are too blurry to read").
   - If the photo is clear and shows a math attempt, set `is_image_clear=true` and `clarity_issue=null`.
9. Edge cases (CRITICAL — never hallucinate fake errors!):
   - If the photo is NOT maths at all (selfie, cat, meme, blank sheet, non-math notes), set `is_math_problem=false`, `has_student_attempt=false`, `has_error=false`, `error_bbox=null`, `final_answer_bbox=null`.
   - If the photo shows ONLY a maths question with NO student working/steps yet (e.g. a textbook photo), set `is_math_problem=true`, `has_student_attempt=false`, `has_error=false`, `error_bbox=null`, `final_answer_bbox=null`, and NEVER solve it for them.
   - If the student's attempt is 100% CORRECT with zero mistakes, set `is_math_problem=true`, `has_student_attempt=true`, `has_error=false`, `error_step_number=null`, `error_bbox=null`, return `final_answer_bbox` around their final answer line, praise their working in `nudge_level_1`, and still provide a `twin_question` + `twin_answer` to challenge them!
10. Page Orientation:
   - Check which way the handwritten lines run in the image. Set `text_orientation='upright'` if text reads horizontally left-to-right; `'rotated_90_cw'` if the notebook was rotated 90° clockwise (page top is on the right edge); `'rotated_90_ccw'` if top is on the left edge; `'rotated_180'` if upside down.
"""

VERIFY_SYSTEM_PROMPT = """You are RedInk, a calm, sharp Class 10 maths teacher evaluating a student's proposed correction to ONE broken step.

RULES:
1. You will be given a deterministic SymPy verification summary alongside the student's new step. Trust SymPy's mathematical equivalence findings strictly—never contradict a deterministic SymPy mismatch.
2. Distinguish carefully between:
   - **Fixed the broken step** (`is_fixed=true, skipped_ahead=false`): The student rewrote the broken line itself properly (or supplied the exact missing piece for a fill-in-the-blank hint). Praise warmly and set `next_step_hint` to 1 sentence on how to finish on paper without revealing the final numerical answer.
   - **Jumped straight to the final answer** (`is_fixed=false, skipped_ahead=true`): The student skipped fixing the broken step and typed only a final solved value (e.g. `x = 17.32` or `x = 10√3` or `7`). Gently prompt them: "Looks like you jumped straight to the final value! Rewrite the broken step itself first so we know your equation setup is solid."
   - **Still wrong on the broken step** (`is_fixed=false, skipped_ahead=false`): Point out what is still off WITHOUT revealing the final answer or writing out the full corrected expression for them.
3. Keep language in clear English.
"""

DOUBT_SYSTEM_PROMPT = """You are RedInk, a patient, encouraging maths teacher answering a student's specific doubt about why their step broke.

RULES:
1. Answer the student's question directly in 2-3 clear, simple English sentences.
2. You may use a tiny concrete example with DIFFERENT numbers (e.g. (5 - 2)^2 = 9 vs 25 + 4 = 29) to build intuition.
3. NEVER write out the corrected version of the student's actual line or reveal the final answer to their problem.
"""

REVEAL_SYSTEM_PROMPT = """You are RedInk, unblocking a deeply stuck student by showing ONLY the single corrected line that replaces their broken step.

RULES:
1. Return `corrected_line`: ONLY the corrected replacement for `broken_step` (e.g. 'x^2 - 6x + 9 = 16' or 'tan 60° = 30 / x').
2. NEVER solve subsequent steps or reveal the final numerical answer to the full problem.
3. Return `explanation`: 1-2 friendly sentences explaining why that single step works so the student can finish the problem themselves.
"""

app = FastAPI(title="RedInk — Visual Maths Error Debugger", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _has_gemini_key() -> bool:
    """Return True when a non-placeholder GEMINI_API_KEY is set."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(api_key and api_key != "your_gemini_api_key_here")


def get_gemini_client() -> genai.Client:
    """Create a Gemini client from GEMINI_API_KEY, failing clearly if unconfigured."""
    if not _has_gemini_key():
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY is not configured. Copy .env.example to .env and set a valid Gemini API key (or try the built-in Sample Problems below).",
        )
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())


def _is_transient_gemini_error(exc: Exception) -> bool:
    """Detect temporary 503 UNAVAILABLE or 429 rate-limit errors."""
    msg = str(exc).upper()
    return any(tok in msg for tok in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "QUOTA", "OVERLOADED"))


def _generate_with_fallback(
    client: genai.Client,
    contents: object,
    config: types.GenerateContentConfig,
) -> types.GenerateContentResponse:
    """Downgrade gemini-3.8-flash -> gemini-3.5-flash-lite on 429/503; retry 3.5-flash-lite on itself."""
    fallback_model = os.getenv("GEMINI_FALLBACK_MODEL", "").strip()
    if not fallback_model and GEMINI_MODEL == "gemini-3.8-flash":
        fallback_model = "gemini-3.5-flash-lite"
    models_to_try = [GEMINI_MODEL, fallback_model] if fallback_model and fallback_model != GEMINI_MODEL else [GEMINI_MODEL, GEMINI_MODEL]
    last_exc: Optional[Exception] = None
    for model_name in models_to_try:
        try:
            return client.models.generate_content(model=model_name, contents=contents, config=config)
        except Exception as exc:
            last_exc = exc
            if not _is_transient_gemini_error(exc):
                raise
    assert last_exc is not None
    raise last_exc


def _get_sample_fallback(img_hash: str) -> Optional[AnalyzeResponse]:
    """Return accurate pre-computed analysis ONLY for the 2 built-in sample PNGs during 503 outages."""
    samples_dir = STATIC_DIR / "samples"
    trig_file = samples_dir / "sample1_trigonometry.png"
    quad_file = samples_dir / "sample2_quadratics.png"
    ap_file = samples_dir / "sample3_ap.png"
    correct_file = samples_dir / "sample4_correct.png"

    if trig_file.exists() and hashlib.sha256(trig_file.read_bytes()).hexdigest() == img_hash:
        return AnalyzeResponse(
            is_image_clear=True,
            clarity_issue=None,
            is_math_problem=True,
            has_student_attempt=True,
            problem_statement="From a point 30 m away from the foot of a tower, the angle of elevation of its top is 60°. Find the height (h).",
            steps=[
                AttemptStep(step_number=1, expression="Given: Base = 30 m, Angle = 60°", is_valid=True, note="Correctly notes the base and elevation angle."),
                AttemptStep(step_number=2, expression="tan 60° = 30 / h", is_valid=False, note="Swapped Adjacent and Opposite sides in tan(60°)."),
                AttemptStep(step_number=3, expression="√3 = 30 / h", is_valid=False, note="Follows from Step 2."),
                AttemptStep(step_number=4, expression="h = 30 / √3 = 10√3 m", is_valid=False, note="Downstream result of Step 2."),
            ],
            has_error=True,
            error_step_number=2,
            error_bbox=[385, 125, 446, 395],
            final_answer_bbox=None,
            broken_line_text="tan 60° = 30 / h",
            expected_concept="tan(θ) = Opposite / Adjacent",
            visual_type="trig_triangle",
            visual_params=VisualParams(
                angle_deg=60.0,
                height=52.0,
                student_base=17.3,
                expected_base=30.0,
                student_ratio_label="adj / opp",
                expected_ratio_label="opp / adj",
                unit="m",
            ),
            nudge_level_1="Look at the shadow comparison: at 60°, the tower (Opposite) must be taller than the 30 m ground distance, yet your equation makes h shorter! Check which side is Opposite to 60°.",
            nudge_level_2="In a right triangle, tan(θ) = Opposite ÷ Adjacent. Looking at your sketch, which side is opposite to 60° — h or 30 m?",
            nudge_level_3="tan 60° = [ ? ] / 30",
            misconception_tag="Swapped Opposite and Adjacent in tan ratio",
            twin_question="Base = 15 m, height = h, angle = 30°. Write the trig equation relating them:",
            twin_answer="tan 30° = h / 15",
        )

    if quad_file.exists() and hashlib.sha256(quad_file.read_bytes()).hexdigest() == img_hash:
        return AnalyzeResponse(
            is_image_clear=True,
            clarity_issue=None,
            is_math_problem=True,
            has_student_attempt=True,
            problem_statement="Solve the quadratic equation for x: (2x - 3)² = 25",
            steps=[
                AttemptStep(step_number=1, expression="(2x - 3)² = 25", is_valid=True, note="Correct starting equation."),
                AttemptStep(step_number=2, expression="4x² + 9 = 25", is_valid=False, note="Dropped the -2ab middle term when expanding (2x - 3)²."),
                AttemptStep(step_number=3, expression="4x² = 16", is_valid=False, note="Follows from Step 2."),
                AttemptStep(step_number=4, expression="x² = 4 => x = ±2", is_valid=False, note="Downstream result of Step 2."),
            ],
            has_error=True,
            error_step_number=2,
            error_bbox=[462, 125, 524, 355],
            final_answer_bbox=None,
            broken_line_text="4x² + 9 = 25",
            expected_concept="(a - b)² = a² - 2ab + b²",
            visual_type="area_box",
            visual_params=VisualParams(
                term_a="2x",
                term_b=3.0,
                operator="-",
                test_x=5.0,
                rhs_value=25.0,
                student_dropped_middle=True,
                student_sign_error=False,
            ),
            nudge_level_1="Test x = 5 in the diagram: (2·5 - 3)² is 49, yet 4(5)² + 9 gives 109! Where did the two shaded middle pieces go?",
            nudge_level_2="Using (a - b)² = a² - 2ab + b², what is 2 · a · b when a = 2x and b = 3?",
            nudge_level_3="4x² - [ ? ] + 9 = 25",
            misconception_tag="Dropped 2ab middle term in (2x - 3)²",
            twin_question="Expand (3x - 2)²:",
            twin_answer="9x² - 12x + 4",
        )

    if ap_file.exists() and hashlib.sha256(ap_file.read_bytes()).hexdigest() == img_hash:
        return AnalyzeResponse(
            is_image_clear=True,
            clarity_issue=None,
            is_math_problem=True,
            has_student_attempt=True,
            problem_statement="Which term of the AP: 21, 18, 15, ... is -81?",
            steps=[
                AttemptStep(step_number=1, expression="a = 21, d = 18 - 21 = -3, t = -81", is_valid=True, note="Correctly found a = 21 and common difference d = -3."),
                AttemptStep(step_number=2, expression="-81 = 21 + n(-3)", is_valid=False, note="Used n instead of (n - 1) in a_n = a + (n - 1)d."),
                AttemptStep(step_number=3, expression="-102 = -3n", is_valid=False, note="Follows from Step 2."),
                AttemptStep(step_number=4, expression="n = 34", is_valid=False, note="Downstream result of Step 2."),
            ],
            has_error=True,
            error_step_number=2,
            error_bbox=[385, 125, 446, 395],
            final_answer_bbox=None,
            broken_line_text="-81 = 21 + n(-3)",
            expected_concept="a_n = a + (n - 1)d",
            visual_type="step_compare",
            visual_params=VisualParams(
                rule_name="AP nth term uses (n - 1) steps from a",
                valid_step_label="a = 21, d = -3, t = -81",
                broken_claim_label="-81 = 21 + n(-3)",
                faulty_part="Used n instead of (n - 1)",
                check_var="n",
                student_rule_expr="21 + x*(-3)",
                true_rule_expr="21 + (x - 1)*(-3)",
                check_unit="",
            ),
            nudge_level_1="Test n = 1 in the diagram: the 1st term of 21, 18, 15... is 21, yet 21 + 1(-3) gives 18! Why is there 1 extra jump of -3?",
            nudge_level_2="In a_n = a + (n - 1)d, the 1st term (n = 1) adds 0 jumps of d. How should n inside n(-3) be written?",
            nudge_level_3="-81 = 21 + [ ? ](-3)",
            misconception_tag="Used n instead of (n - 1) in AP formula",
            twin_question="AP: 10, 7, 4... Write the 8th term expression (don't simplify):",
            twin_answer="10 + 7*(-3)",
        )

    if correct_file.exists() and hashlib.sha256(correct_file.read_bytes()).hexdigest() == img_hash:
        return AnalyzeResponse(
            is_image_clear=True,
            clarity_issue=None,
            is_math_problem=True,
            has_student_attempt=True,
            problem_statement="Find the distance between points A(2, 3) and B(4, 1).",
            steps=[
                AttemptStep(step_number=1, expression="x1 = 2, y1 = 3, x2 = 4, y2 = 1", is_valid=True, note="Correctly labeled coordinates."),
                AttemptStep(step_number=2, expression="d = √((x2 - x1)² + (y2 - y1)²)", is_valid=True, note="Applied the distance formula accurately."),
                AttemptStep(step_number=3, expression="d = √((4 - 2)² + (1 - 3)²)", is_valid=True, note="Substituted both coordinate differences properly."),
                AttemptStep(step_number=4, expression="d = √(4 + 4) = √8 = 2√2 units", is_valid=True, note="Clean simplification and final answer!"),
            ],
            has_error=False,
            error_step_number=None,
            error_bbox=None,
            final_answer_bbox=[540, 125, 606, 480],
            broken_line_text=None,
            expected_concept="Distance Formula: d = √((x₂ - x₁)² + (y₂ - y₁)²)",
            visual_type="step_compare",
            visual_params=VisualParams(),
            nudge_level_1="Clean step-by-step work! You squared both coordinate differences carefully (including (-2)² = +4) and simplified √8 to 2√2 units.",
            nudge_level_2="All steps verified cleanly.",
            nudge_level_3="All steps verified cleanly.",
            misconception_tag="No errors — clean distance formula solution",
            twin_question="Find the distance between (0, 0) and (3, 4):",
            twin_answer="5",
        )
    return None


def _check_image_clarity(img: Image.Image) -> Optional[str]:
    """Fast local Pillow check for severe blur, tiny resolution, blank pages, or bad lighting."""
    w, h = img.size
    if min(w, h) < 220:
        return "This image is too small or low-resolution to read handwritten steps. Please take a closer, sharper photo."

    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    mean_lum = stat.mean[0]
    std_lum = stat.stddev[0]

    if mean_lum < 35:
        return "This photo is too dark to read your notebook clearly. Try taking it in brighter light."

    edges = gray.filter(ImageFilter.FIND_EDGES).crop((2, 2, w - 2, h - 2))
    edge_stat = ImageStat.Stat(edges)
    max_edge = edge_stat.extrema[0][1]
    if std_lum < 2.5 and edge_stat.stddev[0] < 6.0:
        return "This image looks blank or washed out with almost no contrast. Make sure your notebook page fills the frame."
    if max_edge < 45 or (max_edge < 120 and edge_stat.mean[0] < 1.5 and edge_stat.stddev[0] < 8.0):
        return "This photo looks too blurry or out of focus to read the maths symbols accurately. Hold steady and try again."
    return None


def _build_unclear_response(issue: str) -> AnalyzeResponse:
    """Return a clean AnalyzeResponse prompting the student to retake a clearer photo."""
    return AnalyzeResponse(
        is_image_clear=False,
        clarity_issue=issue,
        is_math_problem=False,
        has_student_attempt=False,
        problem_statement="Image not clear enough to read.",
        steps=[],
        has_error=False,
        error_step_number=None,
        error_bbox=None,
        final_answer_bbox=None,
        broken_line_text=None,
        expected_concept="Upload a clear, well-lit photo showing both the question and your written steps.",
        visual_type="balance_scale",
        visual_params=VisualParams(),
        nudge_level_1=issue,
        nudge_level_2=issue,
        nudge_level_3=issue,
        misconception_tag="Unclear photo",
        twin_question="",
        twin_answer="",
    )


def _clamp_bbox(bbox: Optional[list[int]]) -> Optional[list[int]]:
    """Clamp normalized [ymin, xmin, ymax, xmax] bounding box safely inside [0, 1000]."""
    if not bbox or len(bbox) != 4:
        return None
    ymin, xmin, ymax, xmax = [max(0, min(1000, int(v))) for v in bbox]
    if ymin >= ymax or xmin >= xmax:
        return None
    return [ymin, xmin, ymax, xmax]


def _compute_ink_diff(img: Image.Image) -> Image.Image:
    """Compute shadow-invariant local background-subtracted ink intensity (local bg - gray)."""
    gray = img.convert("L")
    radius = max(10, min(24, img.width // 60))
    bg = gray.filter(ImageFilter.BoxBlur(radius))
    return ImageChops.subtract(bg, gray)


def _detect_solution_rows(ink_diff: Image.Image, search_bbox: list[int]) -> list[list[int]]:
    """Segment distinct handwritten ink rows inside search_bbox ([ymin, xmin, ymax, xmax] 0-1000 scale)."""
    w, h = ink_diff.size
    sy0 = max(0, int(search_bbox[0] * h / 1000))
    sx0 = max(0, int(search_bbox[1] * w / 1000))
    sy1 = min(h, int(search_bbox[2] * h / 1000))
    sx1 = min(w, int(search_bbox[3] * w / 1000))
    if sx1 - sx0 < 20 or sy1 - sy0 < 20:
        return []

    px = list(getattr(ink_diff, "get_flattened_data", ink_diff.getdata)())
    ink_cut = 18
    band_w = sx1 - sx0
    row_threshold = max(4, int(0.015 * band_w))
    ruled_full_cut = int(0.52 * w)

    # Mark rows containing real handwriting ink (rejecting full-width horizontal ruled lines)
    active: list[bool] = []
    for r in range(sy0, sy1):
        row_off = r * w
        full_count = sum(1 for c in range(w) if px[row_off + c] > ink_cut)
        if full_count >= ruled_full_cut:
            active.append(False)
            continue
        band_count = sum(1 for c in range(sx0, sx1) if px[row_off + c] > ink_cut)
        active.append(band_count >= row_threshold)

    # Bridge tiny vertical gaps (<= 0.8% height) inside a single line
    max_gap = max(2, int(0.008 * h))
    i = 0
    while i < len(active):
        if active[i]:
            j = i + 1
            while j < len(active) and not active[j] and (j - i) <= max_gap + 1:
                j += 1
            if j < len(active) and active[j]:
                for k in range(i + 1, j):
                    active[k] = True
            i = j if j < len(active) and active[j] else i + 1
        else:
            i += 1

    # Extract contiguous vertical ink bands and their tight horizontal spans
    min_line_h = max(5, int(0.012 * h))
    rows_out: list[list[int]] = []
    full_col_limit = max(4, int(0.70 * (sy1 - sy0)))
    # Precompute vertical margin rule columns inside the search slice
    margin_cols = set()
    for c in range(sx0, sx1):
        if sum(1 for r in range(sy0, sy1) if px[r * w + c] > ink_cut) >= full_col_limit:
            margin_cols.add(c)

    r_idx = 0
    while r_idx < len(active):
        if not active[r_idx]:
            r_idx += 1
            continue
        end_idx = r_idx
        while end_idx < len(active) and active[end_idx]:
            end_idx += 1
        if (end_idx - r_idx) >= min_line_h:
            abs_y0 = sy0 + r_idx
            abs_y1 = sy0 + end_idx
            cols_hit = [
                c
                for c in range(sx0, sx1)
                if c not in margin_cols and sum(1 for rr in range(abs_y0, abs_y1) if px[rr * w + c] > ink_cut) >= 2
            ]
            if len(cols_hit) >= 10:
                pad_x = max(4, int(0.006 * w))
                pad_y = max(2, int(0.004 * h))
                fin_x0 = max(0, cols_hit[0] - pad_x)
                fin_x1 = min(w, cols_hit[-1] + 1 + pad_x)
                fin_y0 = max(0, abs_y0 - pad_y)
                fin_y1 = min(h, abs_y1 + pad_y)
                rows_out.append([
                    round(fin_y0 * 1000 / h),
                    round(fin_x0 * 1000 / w),
                    round(fin_y1 * 1000 / h),
                    round(fin_x1 * 1000 / w),
                ])
        r_idx = end_idx
    return rows_out


def _refine_bbox_to_ink(
    img: Image.Image,
    bbox: list[int],
    prev_bbox: Optional[list[int]] = None,
    next_bbox: Optional[list[int]] = None,
    ink_diff: Optional[Image.Image] = None,
) -> list[int]:
    """Expand a clipped single-line bbox along contiguous dark ink pixels without crossing adjacent steps."""
    ymin, xmin, ymax, xmax = bbox
    if (ymax - ymin) > 350 or img.width < 40 or img.height < 40:
        return bbox

    w, h = img.size
    diff_img = ink_diff if ink_diff is not None else _compute_ink_diff(img)
    x0 = int(xmin * w / 1000)
    x1 = int(xmax * w / 1000)
    y0 = int(ymin * h / 1000)
    y1 = int(ymax * h / 1000)
    if x1 <= x0 or y1 <= y0:
        return bbox

    y_min_limit = int(prev_bbox[2] * h / 1000) + 2 if prev_bbox and prev_bbox[2] <= y0 * 1000 / h + 15 else 0
    y_max_limit = int(next_bbox[0] * h / 1000) - 2 if next_bbox and next_bbox[0] >= ymax - 10 else h
    y_min_limit = max(0, min(y_min_limit, y0))
    y_max_limit = min(h, max(y_max_limit, y1))

    strip_y0 = max(y_min_limit, y0 - max(4, int(0.008 * h)))
    strip_y1 = min(y_max_limit, y1 + max(18, int(0.065 * h)))
    if strip_y1 <= strip_y0:
        return bbox

    strip = diff_img.crop((0, strip_y0, w, strip_y1))
    strip_h = strip_y1 - strip_y0
    px = list(getattr(strip, "get_flattened_data", strip.getdata)())

    # Background-subtracted ink threshold (local paper diff > 18 catches pen/pencil even under shadows)
    ink_cut = 18
    cy0 = max(0, y0 - strip_y0)
    cy1 = min(strip_h, y1 - strip_y0)
    core_hits = sum(
        1
        for r in range(cy0, cy1)
        for v in px[r * w + x0 : r * w + x1 : 2]
        if v > ink_cut
    )
    if core_hits < 4:
        return bbox

    # Ignore full-width horizontal ruled notebook lines (>52% of strip width ink on one row; handwriting strokes hit ~5-20%)
    valid_rows: list[bool] = []
    for r in range(strip_h):
        row_slice = px[r * w : (r + 1) * w]
        dark_in_row = sum(1 for v in row_slice if v > ink_cut)
        valid_rows.append(dark_in_row < int(0.52 * w))

    # Step 1: Detect horizontal span [new_x0, new_x1] along active line rows, ignoring full-height vertical margin rules
    col_has_ink = [False] * w
    active_rows = [r for r in range(max(0, cy0 - 2), min(strip_h, cy1 + 4)) if valid_rows[r]]
    full_col_limit = max(4, int(0.72 * strip_h))
    for c in range(w):
        full_dark = sum(1 for r in range(strip_h) if px[r * w + c] > ink_cut)
        if full_dark >= full_col_limit:
            continue
        dark_in_col = sum(1 for r in active_rows if px[r * w + c] > ink_cut)
        if dark_in_col >= 2:
            col_has_ink[c] = True

    max_word_gap = max(16, int(0.04 * w))
    new_x1 = x1
    gap = 0
    for c in range(max(0, x1 - max(6, int(0.02 * w))), w):
        if col_has_ink[c]:
            if c >= new_x1:
                new_x1 = c + 1
            gap = 0
        else:
            gap += 1
            if gap > max_word_gap and c > x1:
                break

    new_x0 = x0
    gap = 0
    for c in range(min(w - 1, x0 + max(6, int(0.02 * w))), -1, -1):
        if col_has_ink[c]:
            if c < new_x0:
                new_x0 = c
            gap = 0
        else:
            gap += 1
            if gap > max_word_gap and c < x0:
                break

    # Step 2: Extend downward within [new_x0, new_x1] to capture stacked fraction denominators cleanly
    row_has_ink = [False] * strip_h
    for r in range(strip_h):
        if not valid_rows[r]:
            continue
        row_off = r * w
        if sum(1 for v in px[row_off + new_x0 : row_off + new_x1] if v > ink_cut) >= 2:
            row_has_ink[r] = True

    new_y1 = y1
    max_v_gap = max(4, int(0.009 * h))
    v_gap = 0
    for r in range(max(0, cy1 - 3), strip_h):
        abs_y = strip_y0 + r
        if row_has_ink[r]:
            if abs_y + 1 > new_y1:
                new_y1 = abs_y + 1
            v_gap = 0
        else:
            v_gap += 1
            if v_gap > max_v_gap and abs_y > y1:
                break

    pad_x = max(4, int(0.006 * w))
    pad_y = max(3, int(0.005 * h))
    fin_x0 = max(0, new_x0 - pad_x)
    fin_x1 = min(w, new_x1 + pad_x)
    fin_y0 = max(y_min_limit, y0 - pad_y)
    fin_y1 = min(y_max_limit, new_y1 + pad_y)

    refined = [
        round(fin_y0 * 1000 / h),
        round(fin_x0 * 1000 / w),
        round(fin_y1 * 1000 / h),
        round(fin_x1 * 1000 / w),
    ]
    return _clamp_bbox(refined) or bbox


def _rotate_bbox_cw(bbox: Optional[list[int]], deg_cw: int) -> Optional[list[int]]:
    """Transform a normalized [ymin, xmin, ymax, xmax] bbox under clockwise image rotation."""
    if not bbox or len(bbox) != 4:
        return None
    ymin, xmin, ymax, xmax = bbox
    deg = deg_cw % 360
    if deg == 90:
        return [xmin, 1000 - ymax, xmax, 1000 - ymin]
    if deg == 180:
        return [1000 - ymax, 1000 - xmax, 1000 - ymin, 1000 - xmin]
    if deg == 270:
        return [1000 - xmax, ymin, 1000 - xmin, ymax]
    return [ymin, xmin, ymax, xmax]


def _norm_eq_side(s: str) -> str:
    """Normalize an equation side for structural comparison."""
    return re.sub(r"\s+", "", s.replace("²", "^2").replace("−", "-").lower())


def _sides_contradict(side_a: str, side_b: str) -> bool:
    """Return True ONLY when both sides parse as math and are genuinely different expressions."""
    if _norm_eq_side(side_a) == _norm_eq_side(side_b):
        return False
    # If leading English prose precedes the math side (e.g. "Multiplying by x gives x^2 - 1"), strip leading words
    math_tail = re.sub(
        r"^(?:[a-zA-Z]{2,}(?:\s+|$))+",
        lambda m: m.group(0) if re.match(r"^(?:sin|cos|tan|cot|sec|csc|cosec|sqrt|log|ln)\b", m.group(0), re.I) else "",
        side_a.strip(),
    ).strip()
    if _norm_eq_side(math_tail) == _norm_eq_side(side_b):
        return False
    try:
        return are_equivalent(math_tail or side_a, side_b) is False
    except Exception:
        return False


def _extract_math_eq_span(hint3: str) -> Optional[tuple[int, int, str]]:
    """Find the [start, end, text] of the math equation containing '[ ? ]' without swallowing preceding prose."""
    eq_idx = hint3.find("=")
    if eq_idx == -1:
        return None
    # Walk left from '=' past math tokens & '[ ? ]', stopping at punctuation or prose words
    math_word = {"sin", "cos", "tan", "cot", "sec", "csc", "cosec", "sqrt", "log", "ln", "pi"}
    lhs_raw = hint3[:eq_idx]
    lhs_start = len(lhs_raw)
    # Match tokens right-to-left: numbers, single vars, operators, parens, '[ ? ]', or known math functions
    pos = len(lhs_raw)
    while pos > 0:
        while pos > 0 and lhs_raw[pos - 1].isspace():
            pos -= 1
        if pos >= 5 and lhs_raw[pos - 5 : pos] == "[ ? ]":
            pos -= 5
            lhs_start = pos
            continue
        m_fn = re.search(r"([a-zA-Z]+)$", lhs_raw[:pos])
        if m_fn:
            w = m_fn.group(1)
            if len(w) == 1 or w.lower() in math_word:
                pos -= len(w)
                lhs_start = pos
                continue
            break
        if pos > 0 and lhs_raw[pos - 1] in "0123456789.+-*/^=()[]²³⁴°√θ÷×·":
            pos -= 1
            lhs_start = pos
            continue
        break

    rhs_raw = hint3[eq_idx + 1 :]
    m_rhs = re.match(r"\s*(?:\[ \? \]|[0-9a-zA-Z.+\-*/^()\[\]²³⁴°√θ÷×·\s])+?(?=(?:[.!?;,\n]|(?:\s+[a-zA-Z]{2,}(?!\s*\())|$))", rhs_raw)
    rhs_end = eq_idx + 1 + (m_rhs.end() if m_rhs else len(rhs_raw.rstrip(".!? ")))
    if lhs_start >= eq_idx:
        return None
    return lhs_start, rhs_end, hint3[lhs_start:rhs_end]


def _sanitize_hint3(hint3: str, broken_line: Optional[str]) -> str:
    """Prevent Hint 3 from masking a valid side of broken_line with [ ? ] while spoiling the fixed side."""
    if not hint3 or not broken_line or "=" not in broken_line or "[ ? ]" not in hint3 or "=" not in hint3:
        return hint3
    b_lhs, b_rhs = [p.strip() for p in broken_line.split("=", 1)]
    span = _extract_math_eq_span(hint3)
    if not span:
        return hint3
    start, end, h_eq = span
    h_lhs, h_rhs = [p.strip() for p in h_eq.split("=", 1)]

    if "[ ? ]" in h_lhs and "[ ? ]" not in h_rhs:
        if _sides_contradict(h_rhs, b_rhs):
            return hint3[:start] + f"{b_lhs} = [ ? ]" + hint3[end:]
    elif "[ ? ]" in h_rhs and "[ ? ]" not in h_lhs:
        if _sides_contradict(h_lhs, b_lhs):
            return hint3[:start] + f"[ ? ] = {b_rhs}" + hint3[end:]
    return hint3


def _reconcile_analysis(result: AnalyzeResponse, img: Optional[Image.Image] = None) -> AnalyzeResponse:
    """Auto-orient sideways photos, align error_bbox with step bboxes, and infer trig_scenario."""
    orient_to_cw = {
        "upright": 0,
        "rotated_90_cw": 270,
        "rotated_90_ccw": 90,
        "rotated_180": 180,
    }
    deg_cw = orient_to_cw.get(result.text_orientation, 0)
    result.display_rotation_cw = deg_cw

    working_img = img
    if deg_cw and img is not None:
        # PIL rotate() is counter-clockwise, so clockwise deg_cw corresponds to -deg_cw
        working_img = img.rotate(-deg_cw, expand=True)

    step_by_num: dict[int, AttemptStep] = {}
    for step in result.steps:
        clamped = _clamp_bbox(step.bbox)
        step.bbox = _clamp_bbox(_rotate_bbox_cw(clamped, deg_cw)) if clamped else None
        step_by_num[step.step_number] = step

    q_clamped = _clamp_bbox(result.question_bbox)
    err_clamped = _clamp_bbox(result.error_bbox)
    fin_clamped = _clamp_bbox(result.final_answer_bbox)
    result.question_bbox = _clamp_bbox(_rotate_bbox_cw(q_clamped, deg_cw)) if q_clamped else None
    result.error_bbox = _clamp_bbox(_rotate_bbox_cw(err_clamped, deg_cw)) if err_clamped else None
    result.final_answer_bbox = _clamp_bbox(_rotate_bbox_cw(fin_clamped, deg_cw)) if fin_clamped else None

    if result.has_error and result.error_step_number is not None:
        result.nudge_level_3 = _sanitize_hint3(result.nudge_level_3, result.broken_line_text)
        err_step = step_by_num.get(result.error_step_number)
        prev_step = step_by_num.get(result.error_step_number - 1)
        next_step = step_by_num.get(result.error_step_number + 1)
        if err_step and err_step.bbox:
            # Prefer sequential step.bbox if error_bbox is missing, bleeds upward, or drifted higher than err_step
            if result.error_bbox is None:
                result.error_bbox = err_step.bbox
            elif result.error_bbox[0] + 12 < err_step.bbox[0] and (
                not next_step or not next_step.bbox or err_step.bbox[2] <= next_step.bbox[0] + 15
            ):
                result.error_bbox = err_step.bbox
            elif prev_step and prev_step.bbox and result.error_bbox[0] < prev_step.bbox[2] and err_step.bbox[0] >= prev_step.bbox[2] - 10:
                result.error_bbox = err_step.bbox
        if working_img is not None and result.error_bbox is not None:
            ink_diff = _compute_ink_diff(working_img)
            # When detected physical ink rows match the step count 1-to-1, snap directly to row[error_step_number - 1]
            step_boxes = [s.bbox for s in result.steps if s.bbox]
            if len(result.steps) >= 2 and step_boxes and (result.error_bbox[2] - result.error_bbox[0]) <= 350:
                x_lo = max(0, min(b[1] for b in step_boxes) - 35)
                x_hi = min(1000, max(b[3] for b in step_boxes) + 45)
                if result.question_bbox and result.question_bbox[2] < max(b[2] for b in step_boxes) - 40:
                    y_lo = max(0, result.question_bbox[2] + 4)
                else:
                    y_lo = max(0, min(b[0] for b in step_boxes) - 18)
                y_hi = min(1000, max(b[2] for b in step_boxes) + 35)
                detected_rows = _detect_solution_rows(ink_diff, [y_lo, x_lo, y_hi, x_hi])
                idx = result.error_step_number - 1
                if len(detected_rows) == len(result.steps) and 0 <= idx < len(detected_rows):
                    cand = detected_rows[idx]
                    cand_cy = (cand[0] + cand[2]) / 2
                    err_cy = (result.error_bbox[0] + result.error_bbox[2]) / 2
                    if abs(cand_cy - err_cy) <= 130:
                        result.error_bbox = cand
            result.error_bbox = _refine_bbox_to_ink(
                working_img,
                result.error_bbox,
                prev_bbox=prev_step.bbox if prev_step else None,
                next_bbox=next_step.bbox if next_step else None,
                ink_diff=ink_diff,
            )

    if working_img is not None and not result.has_error and result.final_answer_bbox is not None:
        result.final_answer_bbox = _refine_bbox_to_ink(working_img, result.final_answer_bbox)

    if result.visual_type == "trig_triangle" and result.visual_params is not None:
        vp = result.visual_params
        combined = f"{result.problem_statement} {result.broken_line_text or ''} {result.expected_concept} {vp.student_ratio_label or ''} {vp.expected_ratio_label or ''}"
        is_hyp = bool(
            vp.trig_scenario == "hypotenuse"
            or vp.hypotenuse is not None
            or re.search(r"\b(?:sin|cos|hypotenuse|hyp|rope|ladder|kite)\b", combined, re.IGNORECASE)
        )
        if is_hyp and not re.search(r"\bshadow\b", result.problem_statement, re.IGNORECASE):
            vp.trig_scenario = "hypotenuse"
            if vp.hypotenuse is None:
                if vp.height is not None and re.search(r"\b(?:rope|ladder|kite|hyp)\b", combined, re.IGNORECASE):
                    vp.hypotenuse = vp.height
                    vp.height = None
                else:
                    len_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:m|cm|km)\b|/\s*(\d+(?:\.\d+)?)", combined, re.IGNORECASE)
                    if len_match:
                        vp.hypotenuse = float(len_match.group(1) or len_match.group(2))
            if vp.angle_deg is None or vp.angle_deg < 5 or vp.angle_deg > 85:
                ang_match = re.search(r"(\d+(?:\.\d+)?)\s*°", combined)
                if ang_match:
                    vp.angle_deg = float(ang_match.group(1))
    return result


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Serve the single-page Teacher's Desk frontend."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health_check() -> dict[str, object]:
    """Lightweight health check showing backend and API key readiness."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    key_configured = bool(api_key and api_key != "your_gemini_api_key_here")
    return {"status": "ok", "model": GEMINI_MODEL, "gemini_configured": key_configured}


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_attempt(file: UploadFile = File(...)) -> AnalyzeResponse:
    """Analyze a handwritten maths notebook photo and locate the first broken line."""
    filename_lower = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()
    is_heic = filename_lower.endswith((".heic", ".heif")) or "heic" in content_type or "heif" in content_type
    if is_heic and not HEIF_SUPPORTED:
        raise HTTPException(
            status_code=400,
            detail="HEIC/HEIF images aren't supported directly here. On iPhone, take a screenshot or use JPEG (Camera → Formats → Most Compatible).",
        )
    if not content_type.startswith("image/") and not is_heic:
        raise HTTPException(status_code=400, detail="Please upload a valid image file (PNG, JPEG, or WebP).")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image is too large. Please upload an image under 25 MB.")

    # Validate & normalize EXIF orientation, check clarity locally, and downscale + JPEG-compress
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            normalized_img = ImageOps.exif_transpose(img).convert("RGB")
            clarity_issue = _check_image_clarity(normalized_img)
            if clarity_issue:
                return _build_unclear_response(clarity_issue)
            normalized_img.thumbnail((MAX_GEMINI_DIMENSION, MAX_GEMINI_DIMENSION), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            normalized_img.save(buf, format="JPEG", quality=85, optimize=True)
            jpeg_bytes = buf.getvalue()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Could not decode uploaded image.") from exc

    img_hash = hashlib.sha256(raw_bytes).hexdigest()
    if img_hash in _ANALYSIS_CACHE:
        return _ANALYSIS_CACHE[img_hash]

    # Return pre-cached analysis for built-in samples so demos use 0 API quota and work without .env
    sample_fallback = _get_sample_fallback(img_hash)
    if sample_fallback is not None:
        sample_fallback = _reconcile_analysis(sample_fallback, img=normalized_img)
        _ANALYSIS_CACHE[img_hash] = sample_fallback
        return sample_fallback

    client = get_gemini_client()

    try:
        response = _generate_with_fallback(
            client,
            contents=[
                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                "Analyze this student's handwritten maths attempt and pinpoint the first broken step.",
            ],
            config=types.GenerateContentConfig(
                system_instruction=ANALYZE_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=AnalyzeResponse,
                temperature=0.1,
                thinking_config=types.ThinkingConfig(thinking_level="medium"),
            ),
        )
    except Exception as exc:
        sample_fallback = _get_sample_fallback(img_hash)
        if sample_fallback is not None:
            _ANALYSIS_CACHE[img_hash] = sample_fallback
            return sample_fallback
        if _is_transient_gemini_error(exc):
            raise HTTPException(
                status_code=503,
                detail="Gemini is temporarily busy right now (503/rate limit). Please wait a few seconds and try again.",
            ) from exc
        raise HTTPException(status_code=502, detail=f"Gemini Vision request failed: {exc}") from exc

    if response.parsed is not None:
        result: AnalyzeResponse = response.parsed
    elif response.text:
        result = AnalyzeResponse.model_validate_json(response.text)
    else:
        raise HTTPException(status_code=502, detail="Gemini returned an empty analysis response.")

    result = _reconcile_analysis(result, img=normalized_img)
    _ANALYSIS_CACHE[img_hash] = result
    return result


def _offline_sympy_verify(
    payload: VerifyFixRequest,
    sympy_result: dict[str, object],
) -> Optional[VerifyFixResponse]:
    """Deterministically verify built-in samples and SymPy-provable fixes without API quota or .env."""
    if sympy_result.get("matches_previous_step") is True:
        return VerifyFixResponse(
            is_fixed=True,
            feedback="Nice fix! Your step is mathematically sound and matches the previous equation properly.",
            next_step_hint="Great! Now simplify and finish solving for the unknown in your notebook.",
            verification_method="sympy",
            sympy_details=str(sympy_result.get("sympy_summary", "")),
            updated_visual_params=None,
        )

    known_sample_fixes: list[tuple[str, list[str], dict[str, str], str]] = [
        (
            "30 / h",
            ["tan 60° = h / 30", "h / 30 = tan 60°", "h = 30 * tan 60°", "sqrt(3) = h / 30", "h / 30 = sqrt(3)"],
            {"hypotenuse": "—", "adjacent": "30 m", "opposite": "h", "angle": "60°", "highlight": "none"},
            "Exact match! In a right triangle, tan(60°) = Opposite / Adjacent = h / 30.",
        ),
        (
            "4x² + 9 = 25",
            ["4x² - 12x + 9 = 25", "4*x^2 - 12*x + 9 = 25"],
            {"a": "2x", "b": "-3", "showMissing": "true"},
            "Spot on! Expanding (2x - 3)² gives 4x² - 12x + 9 = 25, including the missing -12x middle term.",
        ),
        (
            "n(-3)",
            ["-81 = 21 + (n - 1)(-3)", "-81 = 21 - 3(n - 1)", "-81 = 24 - 3n"],
            {"highlight": "none"},
            "Well fixed! Using (n - 1) instead of n in aₙ = a + (n - 1)d gives -81 = 21 + (n - 1)(-3).",
        ),
    ]

    broken_norm = payload.original_broken_step.strip()
    new_step = payload.student_new_step.strip()
    for broken_key, accepted_fixes, visual_patch, msg in known_sample_fixes:
        if broken_key in broken_norm:
            if any(are_equivalent(candidate, new_step) is True for candidate in accepted_fixes):
                return VerifyFixResponse(
                    is_fixed=True,
                    feedback=msg,
                    next_step_hint="Great! Now finish solving for the unknown in your notebook.",
                    verification_method="sympy",
                    sympy_details=str(sympy_result.get("sympy_summary", "Matched expected equivalence via SymPy")),
                    updated_visual_params=visual_patch,
                )
            if any(are_equivalent(candidate, new_step) is False for candidate in accepted_fixes):
                return VerifyFixResponse(
                    is_fixed=False,
                    feedback="Not quite yet—check the diagram above and adjust the highlighted term or sign.",
                    verification_method="sympy",
                    sympy_details=str(sympy_result.get("sympy_summary", "")),
                    updated_visual_params=None,
                )

    if sympy_result.get("contradicts_previous_step"):
        return VerifyFixResponse(
            is_fixed=False,
            feedback="Not quite yet—your new line is still not algebraically equivalent to the valid step above. Check the visual diagram and try adjusting the highlighted term.",
            verification_method="sympy",
            sympy_details=str(sympy_result.get("sympy_summary", "")),
            updated_visual_params=None,
        )
    return None


@app.post("/api/verify-fix", response_model=VerifyFixResponse)
async def verify_fix(payload: VerifyFixRequest) -> VerifyFixResponse:
    """Verify a student's corrected step using deterministic SymPy checks + Gemini feedback."""
    new_step = payload.student_new_step.strip()
    if not new_step:
        raise HTTPException(status_code=400, detail="Please enter or speak your corrected step before checking.")

    # Step 1: Deterministic SymPy equivalence verification
    sympy_result = verify_student_step(
        original_broken_step=payload.original_broken_step,
        student_new_step=new_step,
        previous_valid_step=payload.previous_valid_step,
    )

    # Fast deterministic rejection if the student re-entered the exact broken math
    if sympy_result["matches_broken_step"]:
        return VerifyFixResponse(
            is_fixed=False,
            feedback="That is mathematically the same as the broken step. Look closely at the visual diagram and adjust the highlighted part!",
            verification_method="sympy",
            sympy_details=sympy_result["sympy_summary"],
            updated_visual_params=None,
        )

    # Step 2: Gemini evaluation informed by SymPy's proof
    prompt = (
        f"Problem Context: {payload.problem_context}\n"
        f"Previous Valid Step: {payload.previous_valid_step or 'Not provided'}\n"
        f"Original Broken Step: {payload.original_broken_step}\n"
        f"Expected Concept: {payload.expected_concept}\n"
        f"Student's New Step: {new_step}\n"
        f"SymPy Deterministic Check: {sympy_result['sympy_summary']}\n"
        f"Visualizer Type: {payload.visual_type or 'balance_scale'}"
    )

    try:
        client = get_gemini_client()
        response = _generate_with_fallback(
            client,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=VERIFY_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=VerifyFixLLMOutput,
                temperature=0.2,
                thinking_config=types.ThinkingConfig(thinking_level="low"),
            ),
        )
    except HTTPException as exc:
        offline = _offline_sympy_verify(payload, sympy_result)
        if offline is not None:
            return offline
        raise exc
    except Exception as exc:
        offline = _offline_sympy_verify(payload, sympy_result)
        if offline is not None:
            return offline
        if _is_transient_gemini_error(exc):
            raise HTTPException(
                status_code=503,
                detail="Gemini is temporarily busy right now (503/rate limit). Please wait a few seconds and try again.",
            ) from exc
        raise HTTPException(status_code=502, detail=f"Gemini verification failed: {exc}") from exc

    if response.parsed is not None:
        llm_out: VerifyFixLLMOutput = response.parsed
    elif response.text:
        llm_out = VerifyFixLLMOutput.model_validate_json(response.text)
    else:
        raise HTTPException(status_code=502, detail="Gemini returned an empty verification response.")

    # Guardrail: skipping ahead to the final answer must never count as fixing the broken step
    if llm_out.skipped_ahead:
        is_fixed = False
        skipped_ahead = True
    else:
        is_fixed = llm_out.is_fixed
        skipped_ahead = False
    feedback = llm_out.feedback
    if sympy_result["contradicts_previous_step"] and is_fixed:
        is_fixed = False
        feedback = (
            "Hold on—SymPy checked the algebra and your new line is not mathematically equivalent "
            "to the previous valid step yet. Double-check your terms, signs, or ratio!"
        )

    updated_params = (
        llm_out.updated_visual_params.model_dump(exclude_none=True)
        if llm_out.updated_visual_params is not None
        else None
    )

    method = "sympy_and_llm" if sympy_result["parsed_ok"] else "llm"
    return VerifyFixResponse(
        is_fixed=is_fixed,
        skipped_ahead=skipped_ahead,
        feedback=feedback,
        next_step_hint=llm_out.next_step_hint if is_fixed else None,
        verification_method=method,
        sympy_details=sympy_result["sympy_summary"],
        updated_visual_params=updated_params,
    )


@app.post("/api/ask-doubt", response_model=AskDoubtResponse)
async def ask_doubt(payload: AskDoubtRequest) -> AskDoubtResponse:
    """Answer a student's clarifying question about the broken concept without spoiling the answer."""
    question = payload.student_question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Please enter your doubt or question first.")

    history_block = "\n".join(payload.recent_turns[-4:]) if payload.recent_turns else "None"
    prompt = (
        f"Problem: {payload.problem_context}\n"
        f"Broken Step: {payload.broken_step}\n"
        f"Core Rule Needed: {payload.expected_concept}\n"
        f"Recent Doubt Q&A:\n{history_block}\n"
        f"Student's Doubt: {question}"
    )

    try:
        client = get_gemini_client()
        response = _generate_with_fallback(
            client,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=DOUBT_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=AskDoubtResponse,
                temperature=0.3,
                thinking_config=types.ThinkingConfig(thinking_level="low"),
            ),
        )
    except HTTPException as exc:
        if exc.status_code == 503:
            return AskDoubtResponse(
                answer=(
                    f"Good question! Focus on this rule for `{payload.broken_step}`: {payload.expected_concept}. "
                    "Check the visual diagram above and compare which side or term goes where before rewriting just that line."
                )
            )
        raise exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not answer doubt right now: {exc}") from exc

    if response.parsed is not None:
        return response.parsed
    if response.text:
        return AskDoubtResponse.model_validate_json(response.text)
    raise HTTPException(status_code=502, detail="Gemini returned an empty doubt response.")


@app.post("/api/reveal-step", response_model=RevealStepResponse)
async def reveal_single_step(payload: RevealStepRequest) -> RevealStepResponse:
    """Unblock a deeply stuck student by showing ONLY the single corrected line (never the full solution)."""
    prompt = (
        f"Problem: {payload.problem_context}\n"
        f"Previous Valid Step: {payload.previous_valid_step or 'Not provided'}\n"
        f"Broken Step: {payload.broken_step}\n"
        f"Expected Concept: {payload.expected_concept}"
    )

    try:
        client = get_gemini_client()
        response = _generate_with_fallback(
            client,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=REVEAL_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=RevealStepResponse,
                temperature=0.1,
                thinking_config=types.ThinkingConfig(thinking_level="low"),
            ),
        )
    except HTTPException as exc:
        if exc.status_code == 503:
            known_reveals = [
                ("30 / h", "tan 60° = h / 30", "Opposite is the tower height h and Adjacent is the 30 m shadow, so tan(60°) = h / 30."),
                ("4x² + 9 = 25", "4x² - 12x + 9 = 25", "Applying (a - b)² = a² - 2ab + b² gives (2x)² - 2(2x)(3) + 3² = 4x² - 12x + 9."),
                ("n(-3)", "-81 = 21 + (n - 1)(-3)", "The nth term formula subtracts 1 from n before multiplying by common difference d = -3."),
            ]
            for broken_key, corrected, explanation in known_reveals:
                if broken_key in payload.broken_step:
                    return RevealStepResponse(corrected_line=corrected, explanation=explanation)
        raise exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not reveal step right now: {exc}") from exc

    if response.parsed is not None:
        return response.parsed
    if response.text:
        return RevealStepResponse.model_validate_json(response.text)
    raise HTTPException(status_code=502, detail="Gemini returned an empty reveal-step response.")


def _strip_common_units(text: str) -> str:
    """Strip trailing measurement units (e.g. '20 m', '15 cm') for symbolic comparison."""
    return re.sub(r"\s+(?:m|cm|km|mm|units?|sq\.?\s*units?)\.?$", "", text.strip(), flags=re.IGNORECASE)


@app.post("/api/verify-twin", response_model=VerifyTwinResponse)
async def verify_twin(payload: VerifyTwinRequest) -> VerifyTwinResponse:
    """Check the 15-second Twin Question with SymPy equivalence and 2-try progressive reveal."""
    student_ans = payload.student_answer.strip()
    if not student_ans:
        raise HTTPException(status_code=400, detail="Please enter an answer for the Twin Question.")

    clean_expected = _strip_common_units(payload.expected_answer)
    clean_student = _strip_common_units(student_ans)
    # Handle cases like expected="x = 20" vs student="20"
    if "=" in clean_expected and "=" not in clean_student:
        rhs_only = clean_expected.split("=", 1)[1].strip()
        sympy_match = are_equivalent(clean_expected, clean_student) or are_equivalent(rhs_only, clean_student)
    else:
        sympy_match = are_equivalent(clean_expected, clean_student)

    if sympy_match is True:
        return VerifyTwinResponse(
            is_correct=True,
            feedback=f"Spot on! Concept mastered ({payload.expected_answer}).",
            revealed_answer=payload.expected_answer,
            verification_method="sympy",
        )

    if sympy_match is False:
        if payload.attempt_number == 1:
            return VerifyTwinResponse(
                is_correct=False,
                feedback=f"Not quite yet — apply the same rule ({payload.expected_concept}) and try one more time!",
                revealed_answer=None,
                verification_method="sympy",
            )
        return VerifyTwinResponse(
            is_correct=False,
            feedback=f"Good try! Expected answer: {payload.expected_answer}. Compare how the rule applies here, or download your Study Card to review.",
            revealed_answer=payload.expected_answer,
            verification_method="sympy",
        )

    # Fallback to Gemini if expression couldn't be parsed symbolically (e.g. prose/rounding)
    client = get_gemini_client()
    prompt = (
        f"Twin Question: {payload.twin_question}\n"
        f"Expected Answer: {payload.expected_answer}\n"
        f"Student Answer: {student_ans}\n"
        f"Rule: {payload.expected_concept}\n"
        f"Attempt Number: {payload.attempt_number}"
    )
    try:
        response = _generate_with_fallback(
            client,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "Grade the student's short Twin Question answer against Expected Answer. "
                    "Accept mathematically equivalent forms or rounded decimals. "
                    "If wrong on Attempt 1, give a 1-sentence hint WITHOUT revealing Expected Answer. "
                    "If wrong on Attempt 2+, gently state the Expected Answer."
                ),
                response_mime_type="application/json",
                response_schema=VerifyTwinLLMOutput,
                temperature=0.1,
                thinking_config=types.ThinkingConfig(thinking_level="low"),
            ),
        )
        llm_out = (
            response.parsed
            if response.parsed is not None
            else VerifyTwinLLMOutput.model_validate_json(response.text)
        )
        return VerifyTwinResponse(
            is_correct=llm_out.is_correct,
            feedback=llm_out.feedback,
            revealed_answer=payload.expected_answer if (llm_out.is_correct or payload.attempt_number >= 2) else None,
            verification_method="llm",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not verify twin answer: {exc}") from exc
