"""Pydantic models for Gemini Structured Outputs and RedInk API endpoints."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


VisualType = Literal["trig_triangle", "area_box", "balance_scale"]


class AttemptStep(BaseModel):
    """A single transcribed line from the student's handwritten attempt."""

    step_number: int = Field(..., description="1-based line/step index in reading order.")
    expression: str = Field(..., description="Exact transcribed math expression or text on this line.")
    is_valid: bool = Field(..., description="True if mathematically valid from the previous step, False if broken.")
    note: str = Field(..., description="Brief 1-sentence teacher remark on this line.")


class VisualParams(BaseModel):
    """Typed parameters driving the 3 interactive SVG consequence visualizers."""

    # trig_triangle fields
    angle_deg: Optional[float] = Field(None, description="Angle in degrees for trigonometry problems (e.g. 60).")
    height: Optional[float] = Field(None, description="Vertical/opposite side value (e.g. 30).")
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


class AnalyzeResponse(BaseModel):
    """Structured output returned by Gemini Vision and /api/analyze."""

    is_math_attempt: bool = Field(
        ..., description="True if the image contains a math question and student attempt."
    )
    problem_statement: str = Field(
        ..., description="Concise transcription of the maths question shown in the image."
    )
    steps: list[AttemptStep] = Field(
        default_factory=list, description="Every handwritten line of the student's attempt in order."
    )
    has_error: bool = Field(
        ..., description="True if there is a mathematical/reasoning error in the student's attempt."
    )
    error_step_number: Optional[int] = Field(
        None, description="1-based step number of the FIRST line where reasoning breaks down."
    )
    error_bbox: Optional[list[int]] = Field(
        None,
        description="Normalized [ymin, xmin, ymax, xmax] bounding box (0-1000 scale) around the broken handwritten line.",
    )
    broken_line_text: Optional[str] = Field(
        None, description="Exact text of the broken line highlighted by error_bbox."
    )
    expected_concept: str = Field(
        ..., description="Core mathematical rule or step needed to fix the broken line, without solving to the final answer."
    )
    visual_type: VisualType = Field(
        ..., description="Best visual consequence engine: 'trig_triangle', 'area_box', or 'balance_scale'."
    )
    visual_params: VisualParams = Field(
        ..., description="Numeric and symbolic parameters extracted from the student's problem for the SVG visualizer."
    )
    nudge_level_1: str = Field(
        ...,
        description="Quick-learner nudge: 1-2 sharp encouraging sentences pointing out the visual contradiction + a guiding question. NEVER reveal the final answer.",
    )
    nudge_level_2: str = Field(
        ...,
        description="Confused-learner nudge: zooms into a simpler sub-question isolating just the broken concept. NEVER reveal the final answer.",
    )
    nudge_level_3: str = Field(
        ...,
        description="Deeply-stuck scaffold: a fill-in-the-blank hint like 'x^2 - [ ? ] + 9 = 16' so the student fills the missing piece themselves.",
    )
    misconception_tag: str = Field(
        ..., description="Short 3-8 word label summarizing the student's misconception."
    )
    twin_question: str = Field(
        ..., description="A quick 15-second mini follow-up question testing the same concept with different numbers."
    )
    twin_answer: str = Field(
        ..., description="Concise expected answer to twin_question for instant self-check after mastery."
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
        ..., description="True only if student_new_step resolves the misconception in original_broken_step."
    )
    feedback: str = Field(
        ...,
        description="Warm, concise 1-2 sentence teacher feedback. If still wrong, guide without giving away the answer.",
    )
    updated_visual_params: Optional[VisualParams] = Field(
        None, description="Updated visualizer parameters reflecting the student's corrected step (if applicable)."
    )


class VerifyFixResponse(BaseModel):
    """Response body returned by POST /api/verify-fix."""

    is_fixed: bool
    feedback: str
    verification_method: Literal["sympy", "sympy_and_llm", "llm"] = "sympy_and_llm"
    sympy_details: Optional[str] = None
    updated_visual_params: Optional[dict[str, Any]] = None
