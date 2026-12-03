"""FastAPI backend for RedInk — Visual Maths Error Debugger."""

from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from PIL import Image, ImageOps

from math_verifier import verify_student_step
from schemas import (
    AnalyzeResponse,
    VerifyFixLLMOutput,
    VerifyFixRequest,
    VerifyFixResponse,
)

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
GEMINI_MODEL = "gemini-2.5-flash"
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_GEMINI_DIMENSION = 1400  # Keeps handwriting crisp while cutting upload & vision token latency

ANALYZE_SYSTEM_PROMPT = """You are RedInk, a calm, sharp Class 10 mathematics teacher marking a student's handwritten notebook with a red pen.

CRITICAL PEDAGOGICAL RULES:
1. NEVER dump or reveal the final numerical/algebraic answer to the overall question.
2. Read the image carefully and transcribe every handwritten line of the student's attempt in reading order.
3. Find the FIRST step (`error_step_number`) where the student's reasoning or algebra breaks down.
4. Return `error_bbox` as tight normalized coordinates [ymin, xmin, ymax, xmax] on a 0-1000 scale enclosing ONLY that broken handwritten line.
5. Classify the mistake into the best visual engine (`visual_type`):
   - "trig_triangle": Trigonometry / Heights & Distances (wrong ratio like sin/cos/tan, swapped opp/adj/hyp, wrong elevation angle). Populate `angle_deg`, `height`, `student_base` (implied by their wrong step), `expected_base` (for the SVG engine), `student_ratio_label`, `expected_ratio_label`, `unit`.
   - "area_box": Expanding/factoring (a ± b)^2, quadratics, completing the square, dropped 2ab middle term, or sign error in expansion. Populate `term_a`, `term_b`, `operator` ('+' or '-'), `test_x` (default 7), `rhs_value`, `student_dropped_middle`, `student_sign_error`.
   - "balance_scale": Any other algebraic equation, linear equation, transposition, sign flip, or arithmetic balance error. Populate `test_var`, `test_value` (e.g. 5), `before_expr`, `broken_expr`, `lhs_before`, `rhs_before`, `lhs_broken`, `rhs_broken`, and simple JS expressions `expr_lhs` / `expr_rhs` in variable x if applicable.
6. Write 3 progressive nudges in clear, encouraging English (NEVER reveal the final answer):
   - `nudge_level_1` (Quick learner): 1-2 sharp sentences pointing out the visual contradiction + one guiding question.
   - `nudge_level_2` (Confused learner): Zooms into a simpler sub-question isolating ONLY the broken rule/concept.
   - `nudge_level_3` (Deeply stuck): A fill-in-the-blank scaffold (e.g. "x^2 - [ ? ] + 9 = 16" or "tan 60° = [ ? ] / x") so the student fills in the missing term themselves.
7. Edge cases:
   - If the photo is NOT a math problem/attempt, set `is_math_attempt=false`, `has_error=false`, and give a polite prompt in `nudge_level_1`.
   - If the student's attempt is completely correct, set `is_math_attempt=true`, `has_error=false`, `error_step_number=null`, `error_bbox=null`, and praise them in `nudge_level_1`.
"""

VERIFY_SYSTEM_PROMPT = """You are RedInk, a calm, sharp Class 10 maths teacher evaluating a student's proposed correction to ONE broken step.

RULES:
1. You will be given a deterministic SymPy verification summary alongside the student's new step. Trust SymPy's mathematical equivalence findings strictly—never contradict a deterministic SymPy mismatch.
2. Note that the student might write ONLY the corrected line (equivalent to the step before the error) OR a valid next simplified step OR the missing piece requested in a fill-in-the-blank hint. Judge whether it resolves the broken misconception in `original_broken_step`.
3. If `is_fixed` is True: Give warm, concise 1-2 sentence praise confirming why their corrected step works.
4. If `is_fixed` is False: Give encouraging 1-2 sentence guidance pointing out what is still off WITHOUT giving away the final answer or writing out the full corrected expression for them.
5. Keep language in clear English.
"""

app = FastAPI(title="RedInk — Visual Maths Error Debugger", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def get_gemini_client() -> genai.Client:
    """Create a Gemini client from GEMINI_API_KEY, failing clearly if unconfigured."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY is not configured. Copy .env.example to .env and set a valid Gemini API key.",
        )
    return genai.Client(api_key=api_key)


def _clamp_bbox(bbox: Optional[list[int]]) -> Optional[list[int]]:
    """Clamp normalized [ymin, xmin, ymax, xmax] bounding box safely inside [0, 1000]."""
    if not bbox or len(bbox) != 4:
        return None
    ymin, xmin, ymax, xmax = [max(0, min(1000, int(v))) for v in bbox]
    if ymin >= ymax or xmin >= xmax:
        return None
    return [ymin, xmin, ymax, xmax]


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
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload a valid image file (PNG, JPEG, or WebP).")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image is too large. Please upload an image under 10 MB.")

    # Validate, normalize EXIF orientation, and downscale + JPEG-compress to cut Vision latency
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            normalized_img = ImageOps.exif_transpose(img).convert("RGB")
            normalized_img.thumbnail((MAX_GEMINI_DIMENSION, MAX_GEMINI_DIMENSION), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            normalized_img.save(buf, format="JPEG", quality=85, optimize=True)
            jpeg_bytes = buf.getvalue()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Could not decode uploaded image.") from exc

    client = get_gemini_client()

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[
                types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg"),
                "Analyze this student's handwritten maths attempt and pinpoint the first broken step.",
            ],
            config=types.GenerateContentConfig(
                system_instruction=ANALYZE_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=AnalyzeResponse,
                temperature=0.2,
                thinking_config=types.ThinkingConfig(thinking_budget=256),
            ),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini Vision request failed: {exc}") from exc

    if response.parsed is not None:
        result: AnalyzeResponse = response.parsed
    elif response.text:
        result = AnalyzeResponse.model_validate_json(response.text)
    else:
        raise HTTPException(status_code=502, detail="Gemini returned an empty analysis response.")

    result.error_bbox = _clamp_bbox(result.error_bbox)
    return result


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
    client = get_gemini_client()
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
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=VERIFY_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=VerifyFixLLMOutput,
                temperature=0.2,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
    except Exception as exc:
        # SymPy deterministic fallback if Gemini is temporarily unavailable
        if sympy_result["matches_previous_step"] is True:
            return VerifyFixResponse(
                is_fixed=True,
                feedback="Nice fix! Your step is mathematically sound and matches the previous equation properly.",
                verification_method="sympy",
                sympy_details=sympy_result["sympy_summary"],
                updated_visual_params=None,
            )
        if sympy_result["contradicts_previous_step"]:
            return VerifyFixResponse(
                is_fixed=False,
                feedback="Not quite yet—your new line is still not algebraically equivalent to the valid step above. Check the visual diagram and try adjusting the highlighted term.",
                verification_method="sympy",
                sympy_details=sympy_result["sympy_summary"],
                updated_visual_params=None,
            )
        raise HTTPException(status_code=502, detail=f"Gemini verification failed: {exc}") from exc

    if response.parsed is not None:
        llm_out: VerifyFixLLMOutput = response.parsed
    elif response.text:
        llm_out = VerifyFixLLMOutput.model_validate_json(response.text)
    else:
        raise HTTPException(status_code=502, detail="Gemini returned an empty verification response.")

    # Guardrail: never let LLM mark an equation mismatch as fixed when SymPy proved a contradiction
    is_fixed = llm_out.is_fixed
    if sympy_result["contradicts_previous_step"] and is_fixed:
        is_fixed = False

    updated_params = (
        llm_out.updated_visual_params.model_dump(exclude_none=True)
        if llm_out.updated_visual_params is not None
        else None
    )

    method = "sympy_and_llm" if sympy_result["parsed_ok"] else "llm"
    return VerifyFixResponse(
        is_fixed=is_fixed,
        feedback=llm_out.feedback,
        verification_method=method,
        sympy_details=sympy_result["sympy_summary"],
        updated_visual_params=updated_params,
    )
