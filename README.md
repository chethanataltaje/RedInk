# RedInk — Visual Step-by-Step Maths Error Debugger

**RedInk** is an interactive web application that inspects photos of handwritten maths solutions, locates the **earliest broken step** ("First-Error-Wins"), explains *why* the logic breaks through **interactive SVG visualizations** instead of dumping final answers, and verifies the student's corrected step deterministically with symbolic algebra.

> **Zero-Setup Demo Mode:** Four built-in sample problems (`Trigonometry`, `Quadratics`, `Progressions`, and `All Correct`) run out of the box with **0 Gemini API quota** and work even without a `.env` file.

---

## Demo & Screenshots

### Walkthrough Video


### UI Showcase


| Error Pinpointing & Visual Consequence | Fixed Step & 15-Second Twin Check |
| :---: | :---: |
| ![RedInk Error Localization & Interactive SVG Diagram](docs/screenshots/demo-error-pinpoint.png) | ![RedInk Fixed Step Strike-Through & Twin Question](docs/screenshots/demo-step-fixed.png) |
| **First-Error-Wins + Interactive Diagram** | **Verified Replacement + Twin Check** |

| Sideways Photo Auto-Rotation | 100% Correct Attempt & Study Card |
| :---: | :---: |
| ![RedInk Auto-Upright Notebook Rotation](docs/screenshots/demo-auto-rotate.png) | ![RedInk All-Right Celebration & Study Card](docs/screenshots/demo-all-correct.png) |
| **Auto-Upright Rotation + Balance Scale** | **Clean Attempt Recognition + Mastery Card** |

---

## Core Capabilities

- **First-Error-Wins Localization:** Transcribes handwritten steps in reading order (ignoring rough-work margins and crossed-out lines) and isolates only the earliest faulty step so downstream cascading errors disappear once the root error is fixed.
- **Shadow-Invariant Computer Vision Refinement:** Uses Pillow `BoxBlur` local background subtraction (`_compute_ink_diff`), printed ruled-line & vertical margin filtering, 1-to-1 physical row alignment (`_detect_solution_rows`), and contiguous ink-envelope expansion (`_refine_bbox_to_ink`) so red ink ovals enclose full equations and stacked fractions (`h / 20`).
- **Auto-Upright Sideways Photos + Manual Rotation:** Detects rotated phone shots (`rotated_90_cw`, `rotated_90_ccw`, `rotated_180`), transforms normalized coordinates mathematically, and rotates the notebook upright in the UI (plus a 1-click **Rotate** button).
- **4 Interactive SVG Consequence Visualizers:** Dynamically constructs explorable diagrams with live sliders (`trig_triangle` for both shadow/tangent and rope/ladder hypotenuse modes, `area_box`, `balance_scale`, and `step_compare` for geometry, progressions, and proofs).
- **3-Tier Socratic Hint Ladder + Doubt Chat + 1-Step Unblock:** Escalates from a visual noticing clue (*Quick Clue*) → general concept (*Break It Down*) → spoiler-guarded fill-in-the-blank (*Fill the Blank*), alongside a grounded doubt drawer and a single-line unblock fallback.
- **Deterministic SymPy Verification:** Verifies corrected equations, implicit multiplication, Unicode math (`²`, `√3`, `θ`, `÷`), degree trigonometry (`sin 30°`, `cosec 30°`), and cross-multiplied multi-variable expressions before blending LLM feedback.
- **15-Second Twin Check & Study Card Export:** Unlocks a targeted transfer question with different numbers, handles 2-try verification, and exports a downloadable **Study Card PNG** summarizing the broken step, corrected step, and rule.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Browser Frontend (HTML / Tailwind / Vanilla JS)"]
        UI["app.js Controller\nUpload, Camera, Speech AI, Oval Overlay"]
        VIZ["visualizers.js\n4 Interactive SVG Engines + Safe Expr Parser"]
        CARD["HTML5 Canvas\nStudy Card PNG Export"]
    end

    subgraph Backend["FastAPI Server (main.py + schemas.py)"]
        API["REST Endpoints\n/api/analyze, /api/verify-fix,\n/api/ask-doubt, /api/reveal-step, /api/verify-twin"]
        CACHE["SHA-256 Sample & Analysis Cache\n(0-Quota Built-In Samples)"]
        CV["Pillow CV Pipeline\nEXIF Transpose, Clarity Check,\nBoxBlur Ink Diff, Row Snap, Ink Envelope"]
        GUARD["Reconciliation & Guards\nOrientation Transform, Hint-3 Spoiler Guard,\nSkipped-Ahead Guard"]
        SYMPY["math_verifier.py (SymPy)\nSymbolic & Numeric Equivalence,\nDegree Trig, Fraction Clearing"]
    end

    subgraph LLM["Gemini API (google-genai)"]
        PRIMARY["Primary: gemini-3.8-flash\n(Structured Outputs)"]
        FALLBACK["Automatic Fallback: gemini-3.5-flash-lite\n(Triggered on 429 / 503 / Quota)"]
    end

    UI -->|"Image Upload / JSON Requests"| API
    API --> CACHE
    API --> CV
    CV --> PRIMARY
    PRIMARY -.->|"429 / 503 / Quota"| FALLBACK
    PRIMARY --> GUARD
    FALLBACK --> GUARD
    API --> SYMPY
    SYMPY --> GUARD
    GUARD -->|"Typed Pydantic JSON"| UI
    UI --> VIZ
    UI --> CARD
```

---

## End-to-End Activity Diagram

```mermaid
flowchart TD
    Start(["Student Opens RedInk"]) --> Source{"Input Method"}
    Source -->|"Built-In Sample 1-4"| AnalyzeReq["POST /api/analyze"]
    Source -->|"Upload Photo / Camera"| PreResize["Client Guard & Resize (>1.5 MB JPEG / HEIC Check)"]
    PreResize --> AnalyzeReq

    AnalyzeReq --> SampleHit{"SHA-256 Matches\nBuilt-In Sample?"}
    SampleHit -->|"Yes"| Reconcile["Reconcile Orientation & Refine Ink BBox"]
    SampleHit -->|"No"| Clarity{"Local Pillow\nClarity Check"}
    Clarity -->|"Too Dark / Blurry / Blank"| Retake["Show Photo Retake Banner"]
    Clarity -->|"Sharp"| GeminiVision["Gemini Vision Structured Output\n(3.8-flash -> 3.5-flash-lite fallback)"]
    GeminiVision --> Reconcile

    Reconcile --> RouteCase{"Attempt Classification"}
    RouteCase -->|"Not Maths / Question Only"| InfoNotice["Prompt Student to Upload Worked Steps"]
    RouteCase -->|"All Steps Valid (has_error=false)"| AllRight["Green Final-Answer Oval + Praise + Challenge Twin Q"]
    RouteCase -->|"Broken Step Found"| Workspace["Show Red Ink Oval + Interactive SVG Diagram + Hint 1"]

    Workspace --> Interact{"Student Action"}
    Interact -->|"Drag Diagram Slider"| LiveSVG["Recompute Consequence Visuals Live"]
    Interact -->|"Escalate / Doubt Chat"| Nudges["Unlock Hint 2 & 3 / POST /api/ask-doubt"]
    Interact -->|"Submit Fix Step"| VerifyFix["POST /api/verify-fix (SymPy + Gemini)"]

    VerifyFix --> Verdict{"Step Equivalent?"}
    Verdict -->|"Skipped Straight to Final Value"| NudgeStep["Prompt to Rewrite Broken Step First"]
    Verdict -->|"Still Broken (2+ Fails on Hint 3)"| RevealOpt["Offer 1-Line Reveal (POST /api/reveal-step)"]
    RevealOpt -->|"Step Revealed"| NotebookStrike["Red Strike-Through + Green Tag + Check Rule"]
    Verdict -->|"Fixed"| Mastery["Red Strike-Through + Green Fixed Tag + Balanced SVG"]

    NotebookStrike --> TwinFlow["15-Second Twin Question (POST /api/verify-twin)"]
    Mastery --> TwinFlow
    AllRight --> TwinFlow

    TwinFlow --> TwinPass{"Passed or 2nd Attempt?"}
    TwinPass -->|"Attempt 1 Wrong"| TwinHint["1-Sentence Hint Without Answer"]
    TwinPass -->|"Passed / Revealed after Attempt 2"| Export(["Unlock Downloadable Study Card PNG"])
```

---

## Interactive Visualizers & Syllabus Scope

Rather than showing static text feedback, RedInk classifies each error into one of four interactive SVG engines in `static/visualizers.js`:

| `visual_type` | Maths Domains Covered | What the Interactive Diagram Shows |
| :--- | :--- | :--- |
| **`trig_triangle`** | Heights & Distances (`tan`/`cot` shadows) and Slant Right Triangles (`sin`/`cos` ropes, ladders, kites) | Auto-switches between **Sun/Shadow mode** (live angle slider vs. real & broken rays) and **Hypotenuse mode** (slanted hypotenuse vs. `Opp` / `Adj` legs highlighting the mistaken ratio leg). |
| **`area_box`** | Expanding `(a ± b)²`, quadratics, dropped `2ab` middle terms, or middle-sign errors | 4-region geometric square breakdown highlighting the missing/wrong-sign middle strips paired with a live numeric `x` substitution comparison bar. |
| **`balance_scale`** | Linear, fractional, and algebraic equations where transformation breaks `LHS = RHS` | Tilting physical fulcrum beam driven by a safe recursive-descent expression parser (`evaluateExprInX`), comparing both sides as you vary `x`. |
| **`step_compare`** | Geometry proofs, Circles & Tangents, Arithmetic Progressions, Coordinate Geometry, Mensuration, and Probability | Valid-step vs. broken-claim cards with 2-line wrapping, live formula sliders when variable expressions are present, a **Hypotenuse Longest-Side Check** for right-triangle theorems, or clean rule verification when purely qualitative. |

> **Visualizer Scope Note:** Algebraic equations, binomial quadratics, and trigonometry use dedicated spatial/physical metaphors, while non-equation geometry proofs and sequence/coordinate topics route cleanly through `step_compare` so students still see the exact valid premise beside the broken claim without stretching an ill-fitting diagram.

---

## API Endpoints

All routes are defined in `main.py` using Pydantic schemas from `schemas.py`:

| Endpoint | Method | Purpose | Verification / Fallback Behavior |
| :--- | :---: | :--- | :--- |
| `/` | `GET` | Serves the single-page frontend (`static/index.html`). | — |
| `/api/health` | `GET` | Reports service status, active Gemini model, and API key readiness. | Safe boolean `gemini_configured` (never leaks key). |
| `/api/analyze` | `POST` | Analyzes uploaded photo, checks clarity, runs Vision + CV bbox refinement. | Returns cached JSON at **0 quota** for Samples 1–4; returns `503` setup notice on custom uploads if no key is set. |
| `/api/verify-fix` | `POST` | Checks student's rewritten step against previous valid step & broken step. | Deterministic SymPy runs first; offline SymPy fallback handles Samples 1–4 and provable equations without a key. |
| `/api/ask-doubt` | `POST` | Answers a student's concept question in 2–3 sentences without spoiling answers. | Offline concept-focused guidance fallback on `503`. |
| `/api/reveal-step` | `POST` | Unblocks deeply stuck students with **only** the single corrected line. | Built-in single-line fallback for sample steps when unconfigured. |
| `/api/verify-twin` | `POST` | Verifies the 15-second Twin Question using SymPy (`are_equivalent`) + 2-try reveal. | SymPy handles unit stripping (`m`, `cm`, `units`) & algebraic rearrangements directly; falls back to LLM for prose/rounding. |

---

## Setup & Running Locally

### Prerequisites
- Python 3.11+ (tested on Python 3.14)
- A Google Gemini API key from Google AI Studio *(optional if only testing the 4 built-in samples)*

### Installation

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd RedInk
   ```

2. **Create and activate a virtual environment**
   ```bash
   # Windows (cmd / PowerShell)
   python -m venv venv
   venv\Scripts\activate

   # macOS / Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables (for custom photo uploads)**
   ```bash
   cp .env.example .env
   ```
   Open `.env` and set your key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
   *(Optional: set `GEMINI_MODEL=gemini-3.5-flash-lite` in `.env` during heavy testing to preserve `gemini-3.8-flash` daily quota.)*

5. **Start the server**
   ```bash
   uvicorn main:app --reload
   ```
   Open `http://127.0.0.1:8000` in your browser.

---

## Key Engineering & Design Decisions

1. **Hybrid Vision + Deterministic SymPy (`math_verifier.py`):** LLMs frequently misjudge algebraic rearrangements (e.g., `h = 30 / √3` vs. `tan 60° = 30 / h`) or let subtle sign errors slip. SymPy parses expressions with `implicit_multiplication_application` and `convert_xor`, normalizes Indian notation (`cosec` → `csc`, degree trig `tan 60°`, Unicode `²`, `√3`, `θ`), clears denominators (`sp.fraction(sp.together(...))`) for cross-multiplied multi-variable equations, and rejects natural-language prose before calling the LLM guardrail.
2. **Primary Model + Automatic Quota Fallback (`_generate_with_fallback`):** Defaults to `gemini-3.8-flash` for crisp spatial handwriting grounding and automatically downgrades transient `429` / `RESOURCE_EXHAUSTED` / `QUOTA` / `503` errors to `gemini-3.5-flash-lite` so live demos remain resilient under free-tier limits.
3. **Shadow-Invariant Computer Vision Refinement (`_compute_ink_diff` + `_detect_solution_rows` + `_refine_bbox_to_ink`):** Raw bounding boxes from vision models often clip wide equations (`cos 30° = h / 20`), cut off stacked denominators, or drift 1 line on dense ruled pages. Subtracting a `BoxBlur` local paper estimate removes uneven lighting shadows, filters horizontal ruled lines (`>= 52%` width) and vertical pink margins (`>= 72%` column height), snaps 1-to-1 when detected physical row count matches `steps`, and expands horizontally/downward along contiguous dark ink.
4. **Anti-Spoiler Safeguards (`_sanitize_hint3`, `skipped_ahead`, `Twin Question`):**
   - **Hint 3 Guard (`_sanitize_hint3`):** Extracts only the mathematical equation span around `=` and uses SymPy equivalence to ensure `[ ? ]` never masks an already-correct side while leaking the fixed term on the other side.
   - **Skip-Ahead Guard:** Prevents typing only the final numeric answer (e.g., `10`) from marking an unfixed setup equation as solved.
   - **Visual-Only Safe JS Evaluator (`evaluateExprInX`):** Parses dynamic slider expressions on the frontend with a zero-`eval()` recursive-descent parser.
5. **Client Pre-Resize & Browser Compatibility:** Large mobile photos (`> 1.5 MB`) are downscaled on `<canvas>` in the browser before upload, `.heic`/`.heif` uploads fail fast with actionable iPhone instructions, and query-versioned static script tags prevent stale browser caches during development.

---

## Project Structure

```text
RedInk/
├── main.py                      # FastAPI app, Gemini orchestration, CV ink-line & orientation pipeline
├── schemas.py                   # Pydantic structured-output & API request/response contracts
├── math_verifier.py             # SymPy normalization, prose filtering & symbolic equivalence engine
├── generate_sample_images.py    # Procedural notebook PNG generator (4 realistic samples)
├── requirements.txt             # Python dependencies
├── .env.example                 # Safe environment variable template
├── .gitignore                   # Excludes .env, venv/, caches & local docs
└── static/
    ├── index.html               # Single-page responsive frontend UI
    ├── app.js                   # State machine, rotation, nudge ladder, Speech AI & Study Card export
    ├── visualizers.js           # 4 interactive SVG engines + safe expression parser
    └── samples/
        ├── sample1_trigonometry.png
        ├── sample2_quadratics.png
        ├── sample3_ap.png
        └── sample4_correct.png
```

---

## Open-Source Libraries & Attributions

RedInk builds upon the following open-source libraries, web standards, and tools:

- **[FastAPI](https://fastapi.tiangolo.com/)** & **[Uvicorn](https://www.uvicorn.org/)** — ASGI web framework and server powering the REST API and static asset delivery.
- **[Pydantic](https://docs.pydantic.dev/)** — Typed schema definitions driving Gemini Structured Outputs and API validation.
- **[Google GenAI SDK (`google-genai`)](https://pypi.org/project/google-genai/)** — Official Python client interfacing with Gemini (`gemini-3.8-flash` and `gemini-3.5-flash-lite`).
- **[SymPy](https://www.sympy.org/)** — Open-source Python symbolic mathematics library powering deterministic equivalence checking and equation solving.
- **[Pillow (PIL Fork)](https://python-pillow.org/)** — Image decoding, EXIF orientation normalization, `BoxBlur` background subtraction, blur/contrast checks, and procedural sample image rendering.
- **[python-dotenv](https://pypi.org/project/python-dotenv/)** & **[python-multipart](https://pypi.org/project/python-multipart/)** — Environment loading and multipart image upload parsing.
- **[pytest](https://docs.pytest.org/)** & **[HTTPX](https://www.python-httpx.org/)** — Automated verification and testing dependencies.
- **[Tailwind CSS](https://tailwindcss.com/)** (Play CDN) & **[Google Fonts](https://fonts.google.com/)** (**Inter** & **JetBrains Mono**) — Frontend utility styling and typography.
- **Browser Web APIs:** **Web Speech API** (`SpeechRecognition` / `SpeechSynthesis`) for optional voice dictation and read-aloud, and **MediaDevices (`getUserMedia`)** + **HTML5 Canvas** for live notebook camera capture and Study Card PNG export.
