"""Pydantic models for Gemini Structured Outputs and RedInk API endpoints."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


VisualType = Literal["trig_triangle", "area_box", "balance_scale", "step_compare"]


class AttemptStep(BaseModel):
    """A single transcribed line from the student's handwritten attempt."""

    step_number: int = Field(..., description="1-based line/step index in reading order.")
    expression: str = Field(..., description="Exact transcribed math expression or text on this line.")
    bbox: Optional[list[int]] = Field(
        None,
        description="Tight normalized [ymin, xmin, ymax, xmax] bounding box (0-1000 scale) around ONLY this single handwritten step/line (include stacked fraction denominators).",
    )
    is_valid: bool = Field(..., description="True if mathematically valid from the previous step, False if broken.")
    note: str = Field(..., description="Brief 1-sentence teacher remark on this line.")


class VisualParams(BaseModel):
    """Typed parameters driving the 3 interactive SVG consequence visualizers."""

    # trig_triangle fields
    trig_scenario: Optional[Literal["shadow", "hypotenuse"]] = Field(
        "shadow",
        description="Set 'hypotenuse' when a slant/rope/ladder/kite length is given (sin/cos); set 'shadow' for tower-height & ground/shadow problems (tan/cot).",
    )
    angle_deg: Optional[float] = Field(None, description="Angle in degrees for trigonometry problems (e.g. 60 or 30).")
    height: Optional[float] = Field(None, description="Vertical/opposite side value when known (e.g. 30).")
    hypotenuse: Optional[float] = Field(None, description="Slant/hypotenuse length when known (e.g. 20 for a 20 m rope or ladder).")
    student_base: Optional[float] = Field(
        None, description="Horizontal/adjacent base value implied by the student's wrong ratio."
    )
    expected_base: Optional[float] = Field(
        None, description="Correct horizontal/adjacent base value from the right ratio."
    )
    student_ratio_label: Optional[str] = Field(
        None, description="Short label of the wrong ratio the student used (e.g. 'tan 30°' or 'adj/opp')."
    )
    expected_ratio_label: Optional[str] = Field(
        None, description="Short label of the right concept without spoiling the numeric answer (e.g. 'opp / adj')."
    )
    unit: Optional[str] = Field("m", description="Measurement unit if applicable (e.g. 'm', 'cm').")

    # area_box fields
    term_a: Optional[str] = Field("x", description="Leading variable/term inside (a ± b)^2, e.g. 'x'.")
    term_b: Optional[float] = Field(None, description="Positive constant magnitude b in (a ± b)^2, e.g. 3.")
    operator: Optional[Literal["+", "-"]] = Field(
        None, description="Sign inside the binomial: '+' for (a+b)^2 or '-' for (a-b)^2."
    )
    test_x: Optional[float] = Field(7.0, description="Numeric test value for x to demonstrate area mismatch.")
    rhs_value: Optional[float] = Field(None, description="Right-hand side value if solving an equation.")
    student_dropped_middle: Optional[bool] = Field(
        None, description="True if the student omitted the 2ab middle term."
    )
    student_sign_error: Optional[bool] = Field(
        None, description="True if the student used the wrong sign on the middle or constant term."
    )

    # balance_scale fields
    test_var: Optional[str] = Field("x", description="Variable name used for numeric balance testing.")
    test_value: Optional[float] = Field(5.0, description="Numeric value plugged into LHS and RHS.")
    before_expr: Optional[str] = Field(None, description="Equation or expression from the last valid step.")
    broken_expr: Optional[str] = Field(None, description="Equation or expression from the student's broken step.")
    lhs_before: Optional[float] = Field(None, description="Numeric LHS of the valid step at test_value.")
    rhs_before: Optional[float] = Field(None, description="Numeric RHS of the valid step at test_value.")
    lhs_broken: Optional[float] = Field(None, description="Numeric LHS of the broken step at test_value.")
    rhs_broken: Optional[float] = Field(None, description="Numeric RHS of the broken step at test_value.")
    expr_lhs: Optional[str] = Field(None, description="Simplified JS-evaluable LHS expression in x (optional).")
    expr_rhs: Optional[str] = Field(None, description="Simplified JS-evaluable RHS expression in x (optional).")

    # step_compare fields (Geometry proofs, Circles, AP, Coordinate Geometry, Mensuration, Probability)
    rule_name: Optional[str] = Field(None, description="Short rule name for step_compare (e.g. 'AP nth term uses (n - 1)' or 'Tangent ⊥ Radius = 90°').")
    valid_step_label: Optional[str] = Field(None, description="Short given/valid line before the mistake.")
    broken_claim_label: Optional[str] = Field(None, description="Short broken line or assumption.")
    faulty_part: Optional[str] = Field(
        None,
        description="Short 3-7 word flaw naming ONLY what is wrong (e.g. 'treated PQ as hypotenuse' or 'used n instead of n-1' — NEVER write 'instead of subtracting/adding').",
    )
    check_var: Optional[str] = Field("k", description="Short variable label for the sanity-check slider (e.g. 'n', 'r', 'θ').")
    student_rule_expr: Optional[str] = Field(None, description="Optional JS-safe expression in x representing the student's faulty formula on a test value x.")
    true_rule_expr: Optional[str] = Field(None, description="Optional JS-safe expression in x representing the general rule on a test value x.")
    check_unit: Optional[str] = Field("", description="Optional unit for step_compare readout (e.g. '°', 'cm²', '').")


class AnalyzeResponse(BaseModel):
    """Structured output returned by Gemini Vision and /api/analyze."""

    is_image_clear: bool = Field(
        True,
        description="False if the photo is too blurry, dark, cropped, or illegible to read the maths steps reliably.",
    )
    clarity_issue: Optional[str] = Field(
        None,
        description="If is_image_clear is False, a specific 1-2 sentence tip telling the student how to retake a clearer photo.",
    )
    text_orientation: Literal["upright", "rotated_90_cw", "rotated_90_ccw", "rotated_180"] = Field(
        "upright",
        description="Orientation of the handwritten maths lines: 'upright' if normal left-to-right, 'rotated_90_cw' if top of notebook points right, 'rotated_90_ccw' if top points left, 'rotated_180' if upside-down.",
    )
    display_rotation_cw: int = Field(
        0,
        description="Clockwise degrees (0, 90, 180, 270) needed to display the notebook upright in UI.",
    )
    is_math_problem: bool = Field(
        ..., description="True if the image actually shows a mathematics question or equations."
    )
    has_student_attempt: bool = Field(
        ...,
        description="True if the image shows the student's own attempted solution steps (False if it is ONLY a printed/written question with zero working).",
    )
    problem_statement: str = Field(
        ..., description="Concise transcription of the maths question shown in the image."
    )
    question_bbox: Optional[list[int]] = Field(
        None,
        description="Normalized [ymin, xmin, ymax, xmax] bounding box (0-1000 scale) enclosing ONLY the question text above the student's solution steps.",
    )
    steps: list[AttemptStep] = Field(
        default_factory=list, description="Every handwritten line of the student's attempt in order."
    )
    has_error: bool = Field(
        ..., description="True if there is a mathematical/reasoning error in the student's attempt. False if all student steps are 100% correct."
    )
    error_step_number: Optional[int] = Field(
        None, description="1-based step number of the FIRST line where reasoning breaks down (null when has_error is False)."
    )
    broken_line_text: Optional[str] = Field(
        None, description="Exact handwritten text of ONLY the broken step (`error_step_number`)."
    )
    error_bbox: Optional[list[int]] = Field(
        None,
        description=(
            "Tight normalized [ymin, xmin, ymax, xmax] bounding box (0-1000 scale, where y=0 is image top and y=1000 is image bottom) "
            "enclosing ONLY `broken_line_text` (including any stacked fraction denominator below a bar), strictly excluding the valid step above or below (null when has_error is False)."
        ),
    )
    final_answer_bbox: Optional[list[int]] = Field(
        None,
        description="When has_error is False and the student got it 100% right, normalized [ymin, xmin, ymax, xmax] bounding box around their final answer line.",
    )
    expected_concept: str = Field(
        ..., description="Core mathematical rule or step needed to fix the broken line, without solving to the final answer."
    )
    visual_type: VisualType = Field(
        ..., description="Best visual consequence engine: 'trig_triangle', 'area_box', 'balance_scale', or 'step_compare'."
    )
    visual_params: VisualParams = Field(
        ..., description="Numeric and symbolic parameters extracted from the student's problem for the SVG visualizer."
    )
    nudge_level_1: str = Field(
        ...,
        description=(
            "Hint 1 (Quick Clue): 1-2 sentences pointing out the visual diagram/scale contradiction + an open noticing question. "
            "STRICT: Do NOT name the missing term, formula, or exact fix operation yet (e.g. NEVER say 'multiply by x' or 'use sin')."
        ),
    )
    nudge_level_2: str = Field(
        ...,
        description="Hint 2 (Break It Down): Isolates the general rule/concept (with a small parallel example if helpful) WITHOUT writing the fixed expression or final answer.",
    )
    nudge_level_3: str = Field(
        ...,
        description=(
            "Hint 3 (Fill the Blank): Put '[ ? ]' directly over the faulty/missing piece of `broken_line_text` while keeping the student's other terms "
            "unchanged (e.g. 'x^2 - 1 = [ ? ]' or '[ ? ] = h / 20' or '4x^2 - [ ? ] + 9 = 25'). Keep the corrected piece hidden inside '[ ? ]'."
        ),
    )
    misconception_tag: str = Field(
        ..., description="Short 3-8 word label summarizing the student's misconception."
    )
    twin_question: str = Field(
        ...,
        description=(
            "A super short 1-line (under 15 words) check testing ONLY the single broken step/transformation with DIFFERENT numbers from the uploaded photo—NEVER ask to 'Find the roots' or 'Solve' the whole problem "
            "(e.g. 'Clear the fraction in: x - 2/x = 1', 'Expand (x - 4)^2:', or 'A 14 m ladder leans at 45° to the ground. Write the trig equation for height h:'). Never spoil the trig ratio name."
        ),
    )
    twin_answer: str = Field(
        ..., description="Concise single-line equation/expression answering ONLY that single step (e.g. 'x^2 - 2 = x', 'x^2 - 8x + 16', or 'sin 45° = h / 14')."
    )


class VerifyFixRequest(BaseModel):
    """Request body for POST /api/verify-fix."""

    original_broken_step: str = Field(..., min_length=1)
    student_new_step: str = Field(..., min_length=1)
    expected_concept: str = Field(..., min_length=1)
    problem_context: str = Field(..., min_length=1)
    previous_valid_step: Optional[str] = None
    visual_type: Optional[VisualType] = None


class VerifyFixLLMOutput(BaseModel):
    """Structured output returned by Gemini when evaluating a student's fix."""

    is_fixed: bool = Field(
        ..., description="True only if student_new_step fixes the broken step itself (False if still wrong OR if student skipped straight to the final numeric answer without fixing the step)."
    )
    skipped_ahead: bool = Field(
        False,
        description="True if student_new_step jumped straight to the final answer instead of rewriting/fixing the broken step itself.",
    )
    feedback: str = Field(
        ...,
        description="Warm, concise 1-2 sentence teacher feedback. If still wrong, guide without giving away the answer.",
    )
    next_step_hint: Optional[str] = Field(
        None,
        description="When is_fixed is True, 1 short sentence telling the student what next step to do in their notebook WITHOUT revealing the final answer.",
    )
    updated_visual_params: Optional[VisualParams] = Field(
        None, description="Updated visualizer parameters reflecting the student's corrected step (if applicable)."
    )


class VerifyFixResponse(BaseModel):
    """Response body returned by POST /api/verify-fix."""

    is_fixed: bool
    skipped_ahead: bool = False
    feedback: str
    next_step_hint: Optional[str] = None
    verification_method: Literal["sympy", "sympy_and_llm", "llm"] = "sympy_and_llm"
    sympy_details: Optional[str] = None
    updated_visual_params: Optional[dict[str, Any]] = None


class AskDoubtRequest(BaseModel):
    """Request body for POST /api/ask-doubt."""

    problem_context: str = Field(..., min_length=1)
    broken_step: str = Field(..., min_length=1)
    expected_concept: str = Field(..., min_length=1)
    student_question: str = Field(..., min_length=1)
    recent_turns: list[str] = Field(default_factory=list)


class AskDoubtResponse(BaseModel):
    """Response body returned by POST /api/ask-doubt."""

    answer: str


class RevealStepRequest(BaseModel):
    """Request body for POST /api/reveal-step (unblocks only the single broken line)."""

    problem_context: str = Field(..., min_length=1)
    previous_valid_step: Optional[str] = None
    broken_step: str = Field(..., min_length=1)
    expected_concept: str = Field(..., min_length=1)


class RevealStepResponse(BaseModel):
    """Response body returned by POST /api/reveal-step."""

    corrected_line: str = Field(..., description="ONLY the single corrected line replacing broken_step, NOT later steps.")
    explanation: str = Field(..., description="1-2 clear sentences explaining why this one line works.")


class VerifyTwinRequest(BaseModel):
    """Request body for POST /api/verify-twin."""

    twin_question: str = Field(..., min_length=1)
    expected_answer: str = Field(..., min_length=1)
    student_answer: str = Field(..., min_length=1)
    expected_concept: str = Field(..., min_length=1)
    attempt_number: int = Field(1, ge=1)


class VerifyTwinLLMOutput(BaseModel):
    """Structured Gemini output when SymPy cannot parse a twin-question answer directly."""

    is_correct: bool
    feedback: str


class VerifyTwinResponse(BaseModel):
    """Response body returned by POST /api/verify-twin."""

    is_correct: bool
    feedback: str
    revealed_answer: Optional[str] = None
    verification_method: Literal["sympy", "llm"] = "sympy"
