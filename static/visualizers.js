/**
 * RedInk Visualizers — 3 Intuitive Interactive SVG Engines + Live Sliders
 *
 * Designed so a student grasps WHY a step breaks in 2 seconds without spoiling the final answer:
 *   1. trig_triangle  — Sun-angle & shadow bar comparison (shows direction contradiction)
 *   2. area_box       — Side-by-side square strips + live numerical mismatch bar
 *   3. balance_scale  — Physical LHS vs RHS beam scale with safe expression evaluator
 */

window.RedInkVisualizers = (() => {
  "use strict";

  const RED_INK = "#C8232C";
  const EMERALD_INK = "#0F8A5F";
  const CHARCOAL = "#141414";
  const MUTED = "#737373";
  const PAPER = "#FFFFFF";
  const DESK = "#F5F1E8";

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /**
   * Safe recursive-descent math expression evaluator (no eval / Function).
   * Supports +, -, *, /, ^, parentheses, numbers, and variable x.
   */
  function evaluateExprInX(rawExpr, xVal) {
    if (!rawExpr || typeof rawExpr !== "string") return null;
    let expr = rawExpr
      .replace(/²/g, "^2")
      .replace(/³/g, "^3")
      .replace(/−/g, "-")
      .replace(/×/g, "*")
      .replace(/÷/g, "/")
      .replace(/\s+/g, "");

    expr = expr
      .replace(/(\d)([a-zA-Z(])/g, "$1*$2")
      .replace(/([a-zA-Z)])(\d)/g, "$1*$2")
      .replace(/(\))(\()/g, "$1*$2")
      .replace(/([a-zA-Z])(\()/g, "$1*$2");

    let pos = 0;
    const peek = () => expr[pos] || "";

    function parseAddSub() {
      let val = parseMulDiv();
      while (peek() === "+" || peek() === "-") {
        const op = expr[pos++];
        const rhs = parseMulDiv();
        val = op === "+" ? val + rhs : val - rhs;
      }
      return val;
    }

    function parseMulDiv() {
      let val = parsePow();
      while (peek() === "*" || peek() === "/") {
        const op = expr[pos++];
        const rhs = parsePow();
        val = op === "*" ? val * rhs : val / rhs;
      }
      return val;
    }

    function parsePow() {
      let base = parseUnary();
      if (peek() === "^") {
        pos++;
        base = Math.pow(base, parsePow());
      }
      return base;
    }

    function parseUnary() {
      if (peek() === "+") {
        pos++;
        return parseUnary();
      }
      if (peek() === "-") {
        pos++;
        return -parseUnary();
      }
      return parsePrimary();
    }

    function parsePrimary() {
      if (peek() === "(") {
        pos++;
        const val = parseAddSub();
        if (peek() !== ")") throw new Error("Unclosed parenthesis");
        pos++;
        return val;
      }
      const numMatch = expr.slice(pos).match(/^\d+(?:\.\d+)?/);
      if (numMatch) {
        pos += numMatch[0].length;
        return parseFloat(numMatch[0]);
      }
      if (/[a-zA-Z]/.test(peek())) {
        pos++;
        return xVal;
      }
      throw new Error("Unexpected token");
    }

    try {
      const result = parseAddSub();
      if (pos !== expr.length || !Number.isFinite(result)) return null;
      return result;
    } catch {
      return null;
    }
  }

  function formatNum(n) {
    if (!Number.isFinite(n)) return "—";
    return Math.abs(n - Math.round(n)) < 0.01 ? String(Math.round(n)) : n.toFixed(1);
  }

  function isHypotenuseTrig(params) {
    if (!params) return false;
    if (params.trig_scenario === "hypotenuse" || params.hypotenuse != null) return true;
    const labels = `${params.student_ratio_label || ""} ${params.expected_ratio_label || ""}`;
    return /\b(?:sin|cos|hyp)\b/i.test(labels);
  }

  /**
   * Engine 1: Trigonometry — Visual Triangle & Side-Length Reality Check
   * Supports both Tower/Shadow (tan/cot) and Rope/Ladder/Hypotenuse (sin/cos) problems.
   */
  function renderTrigTriangle({ container, slider, sliderLabel, sliderValue, caption, params, isFixed, highlightMode }) {
    const baseAngle = Number(params.angle_deg) || 60;
    const unit = params.unit || "m";

    slider.min = "25";
    slider.max = "75";
    slider.step = "1";
    const activeAngle = Number(slider.value) || baseAngle;
    const activeAccent = isFixed ? EMERALD_INK : RED_INK;
    const svgW = 520;
    const svgH = 258;

    if (isHypotenuseTrig(params)) {
      const hyp = Number(params.hypotenuse) || Number(params.height) || 20;
      const rad = (activeAngle * Math.PI) / 180;
      const oppLen = hyp * Math.sin(rad);
      const adjLen = hyp * Math.cos(rad);
      const studentRatioText = params.student_ratio_label || "";
      const studentUsedCos = /\bcos\b/i.test(studentRatioText);
      const studentUsedTan = /\btan\b|\bcot\b/i.test(studentRatioText);
      const studentUsedSin = /\bsin\b|\bcsc\b|\bcosec\b/i.test(studentRatioText);
      const studentRatioLabel = studentRatioText || (studentUsedCos ? "cos θ = Adj / Hyp" : studentUsedTan ? "tan θ = Opp / Adj" : "Wrong ratio");
      const expectedRatioLabel = params.expected_ratio_label || (studentUsedCos ? "sin θ = Opp / Hyp" : "Correct trig ratio");

      sliderLabel.textContent = "Adjust Triangle Angle";
      sliderValue.textContent = `${activeAngle}°`;

      const cornerX = 68;
      const groundY = 144;
      // Keep triangle strictly inside [y=50..144, x=68..248] below the y=38 banner at every slider angle (25°–75°)
      const hypPx = Math.min(180, 94 / Math.max(0.25, Math.sin(rad)), 180 / Math.max(0.25, Math.cos(rad)));
      const triW = Math.max(32, Math.round(hypPx * Math.cos(rad)));
      const triH = Math.max(36, Math.round(hypPx * Math.sin(rad)));
      const topY = groundY - triH;
      const rightX = cornerX + triW;

      const barLeft = 175;
      const barMaxW = 240;
      const barScale = (m) => Math.max(24, Math.min(barMaxW, (m / hyp) * barMaxW));

      const ruleText =
        activeAngle < 45
          ? `Low angle (${activeAngle}° < 45°): Opposite height (${formatNum(oppLen)} ${unit}) is SHORTER than Ground (${formatNum(adjLen)} ${unit})`
          : activeAngle > 45
            ? `Steep angle (${activeAngle}° > 45°): Opposite height (${formatNum(oppLen)} ${unit}) is TALLER than Ground (${formatNum(adjLen)} ${unit})`
            : `45° triangle: Opposite height and Ground side are equal (${formatNum(oppLen)} ${unit})`;

      const oppColor = isFixed ? EMERALD_INK : highlightMode ? RED_INK : CHARCOAL;
      const expectedNeedsAdj = /\bcos\b/i.test(expectedRatioLabel) && !/\bsin\b/i.test(expectedRatioLabel);
      const barLabelExpected = expectedNeedsAdj
        ? `Adj (${formatNum(hyp)}·cos ${activeAngle}°)`
        : `Opp (${formatNum(hyp)}·sin ${activeAngle}°)`;
      const wrongBarVal = studentUsedTan ? oppLen / Math.max(0.1, adjLen) * hyp : expectedNeedsAdj ? oppLen : adjLen;
      const barLabelWrong = studentUsedCos
        ? `Your cos (${formatNum(hyp)}·cos ${activeAngle}°)`
        : studentUsedTan
          ? `Your tan (uses Adj, ignores Hyp)`
          : studentUsedSin
            ? `Your sin (${formatNum(hyp)}·sin ${activeAngle}°)`
            : `Adj (${formatNum(hyp)}·cos ${activeAngle}°)`;
      const targetBarVal = expectedNeedsAdj ? adjLen : oppLen;
      const wrongBarTag = expectedNeedsAdj ? "Height!" : "Ground!";
      const targetBarTag = expectedNeedsAdj ? "Ground" : "Height";

      const wrongLegSvg = !isFixed
        ? expectedNeedsAdj
          ? `<line x1="${cornerX}" y1="${topY}" x2="${cornerX}" y2="${groundY}" stroke="${RED_INK}" stroke-width="4" stroke-dasharray="5 3" />`
          : `<line x1="${cornerX}" y1="${groundY}" x2="${rightX}" y2="${groundY}" stroke="${RED_INK}" stroke-width="4" stroke-dasharray="5 3" />
             <text x="${(cornerX + rightX) / 2}" y="${groundY + 14}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="10" font-weight="700" fill="${RED_INK}">
               ${studentUsedCos ? "Yours (cos → Adj)" : "Wrong side"}
             </text>`
        : "";

      container.innerHTML = `
        <svg viewBox="0 0 ${svgW} ${svgH}" class="w-full h-auto block" role="img" aria-label="Right triangle trigonometry side comparison">
          <rect x="16" y="10" width="${svgW - 32}" height="28" fill="${DESK}" stroke="${CHARCOAL}" stroke-opacity="0.15" />
          <text x="${svgW / 2}" y="28" text-anchor="middle" font-family="Inter, sans-serif" font-size="11.5" font-weight="600" fill="${CHARCOAL}">
            ${escapeHtml(ruleText)}
          </text>

          <!-- Triangle -->
          <polygon points="${cornerX},${topY} ${cornerX},${groundY} ${rightX},${groundY}" fill="${EMERALD_INK}" fill-opacity="0.10" stroke="${CHARCOAL}" stroke-width="1.8" />
          <!-- Highlight Target Side -->
          <line x1="${cornerX}" y1="${topY}" x2="${cornerX}" y2="${groundY}" stroke="${oppColor}" stroke-width="${highlightMode && !isFixed ? 4 : 3}" />
          ${wrongLegSvg}
          <text x="${cornerX - 10}" y="${(topY + groundY) / 2 + 4}" text-anchor="end" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${oppColor}">
            Opp (h)
          </text>
          <polyline points="${cornerX},${groundY - 10} ${cornerX + 10},${groundY - 10} ${cornerX + 10},${groundY}" fill="none" stroke="${CHARCOAL}" stroke-width="1.4" />
          <!-- Hypotenuse label -->
          <text x="${(cornerX + rightX) / 2 + 12}" y="${(topY + groundY) / 2 - 4}" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${CHARCOAL}">
            Hyp: ${formatNum(hyp)}${escapeHtml(unit)}
          </text>
          <!-- Angle label -->
          <text x="${rightX + 8}" y="${groundY - 5}" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${EMERALD_INK}">
            ${activeAngle}°
          </text>

          <!-- Right Callout Box -->
          <rect x="304" y="48" width="200" height="98" fill="${PAPER}" stroke="${activeAccent}" stroke-width="1.5" />
          <text x="316" y="70" font-family="JetBrains Mono, monospace" font-size="10" font-weight="600" fill="${MUTED}">
            ${isFixed ? "RATIO FIXED" : "SIDE MISMATCH"}
          </text>
          <text x="316" y="92" font-family="Inter, sans-serif" font-size="12" font-weight="600" fill="${CHARCOAL}">
            Hypotenuse = ${formatNum(hyp)} ${escapeHtml(unit)}
          </text>
          <text x="316" y="114" font-family="Inter, sans-serif" font-size="11.5" font-weight="700" fill="${activeAccent}">
            ${isFixed ? `${escapeHtml(expectedRatioLabel.slice(0, 24))} ✓` : `Yours: ${escapeHtml(studentRatioLabel.slice(0, 24))}`}
          </text>
          <text x="316" y="134" font-family="Inter, sans-serif" font-size="11" fill="${MUTED}">
            ${isFixed ? "Height is Opposite to θ" : "h is Opposite to θ, not Adjacent!"}
          </text>

          <!-- Comparison Bars -->
          <text x="20" y="186" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${CHARCOAL}">Slant (Hypotenuse)</text>
          <rect x="${barLeft}" y="174" width="${barScale(hyp)}" height="16" fill="${CHARCOAL}" opacity="0.8" />
          <text x="${barLeft + barScale(hyp) + 8}" y="186" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${CHARCOAL}">
            ${formatNum(hyp)} ${escapeHtml(unit)}
          </text>

          ${
            !isFixed
              ? `
            <text x="20" y="214" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${RED_INK}">${escapeHtml(barLabelWrong)}</text>
            <rect x="${barLeft}" y="202" width="${barScale(Math.min(hyp * 1.4, wrongBarVal))}" height="16" fill="${RED_INK}" opacity="0.85" />
            <text x="${barLeft + barScale(Math.min(hyp * 1.4, wrongBarVal)) + 8}" y="214" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${RED_INK}">
              ${studentUsedTan ? "Ignores Hyp!" : `${formatNum(wrongBarVal)} ${escapeHtml(unit)} (${wrongBarTag})`}
            </text>
            <text x="20" y="242" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${EMERALD_INK}">${escapeHtml(barLabelExpected)}</text>
            <rect x="${barLeft}" y="230" width="${barScale(targetBarVal)}" height="14" fill="${EMERALD_INK}" opacity="0.35" stroke="${EMERALD_INK}" stroke-dasharray="3 2" />
            <text x="${barLeft + barScale(targetBarVal) + 8}" y="241" font-family="JetBrains Mono, monospace" font-size="10.5" font-weight="600" fill="${EMERALD_INK}">
              ${formatNum(targetBarVal)} ${escapeHtml(unit)} (${targetBarTag})
            </text>
          `
              : `
            <text x="20" y="216" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${EMERALD_INK}">${escapeHtml(barLabelExpected)}</text>
            <rect x="${barLeft}" y="204" width="${barScale(targetBarVal)}" height="16" fill="${EMERALD_INK}" />
            <text x="${barLeft + barScale(targetBarVal) + 8}" y="216" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${EMERALD_INK}">
              ${formatNum(targetBarVal)} ${escapeHtml(unit)} ✓
            </text>
          `
          }
        </svg>
      `;

      caption.textContent = isFixed
        ? `Fixed! Relative to ${activeAngle}°, the target side uses ${expectedNeedsAdj ? "Adjacent / Hypotenuse (cos)" : "Opposite / Hypotenuse (sin)"} with Hypotenuse = ${formatNum(hyp)} ${unit}.`
        : studentUsedTan
          ? `Look at the slant: the problem gives the Hypotenuse (${formatNum(hyp)} ${unit}), not the Ground base, so tan(${activeAngle}°) uses the wrong pair of sides.`
          : `Look at which side faces ${activeAngle}°: your step mixes up Opposite and Adjacent relative to the ${formatNum(hyp)} ${unit} Hypotenuse.`;
      return;
    }

    const height = Number(params.height) || 30;
    sliderLabel.textContent = "Move the Sun Angle";
    sliderValue.textContent = `${activeAngle}°`;

    const isInitialAngle = Math.abs(activeAngle - baseAngle) < 0.5;
    const trueShadow =
      isInitialAngle && params.expected_base != null
        ? Number(params.expected_base)
        : height / Math.tan((activeAngle * Math.PI) / 180);
    const studentShadow =
      isInitialAngle && params.student_base != null
        ? Number(params.student_base)
        : height * Math.tan((activeAngle * Math.PI) / 180);

    // Top section: clean right-triangle picture (Tower + Real Green Ray + Broken Red Ray)
    const towerX = 72;
    const groundY = 144;
    const towerTopY = 34;
    const maxRayW = 195;
    const maxMeters = Math.max(height * 2.5, studentShadow, trueShadow);
    const toRayPx = (m) => Math.max(36, Math.min(maxRayW, (m / maxMeters) * maxRayW));

    const realTipX = towerX + toRayPx(trueShadow);
    const brokenTipX = towerX + toRayPx(studentShadow);

    // Bottom section: crystal-clear comparison bars (Tower Height vs What Your Step Predicts)
    const barLeft = 175;
    const barMaxW = 245;
    const barScale = (m) => Math.max(24, Math.min(barMaxW, (m / Math.max(height, studentShadow, trueShadow)) * barMaxW));

    const sunText =
      activeAngle > 45
        ? `Steep sun (${activeAngle}° > 45°): Shadow MUST be shorter than ${formatNum(height)} ${unit}`
        : activeAngle < 45
          ? `Low sun (${activeAngle}° < 45°): Shadow MUST be longer than ${formatNum(height)} ${unit}`
          : `45° sun: Shadow equals tower height (${formatNum(height)} ${unit})`;
    const shadowMismatchNote = studentShadow > trueShadow ? "(Too long!)" : "(Too short!)";

    const brokenRaySvg = !isFixed
      ? `
        <line x1="${towerX}" y1="${towerTopY + 14}" x2="${brokenTipX}" y2="${groundY}" stroke="${RED_INK}" stroke-width="2" stroke-dasharray="5 3" />
        <circle cx="${brokenTipX}" cy="${groundY}" r="3.5" fill="${RED_INK}" />
        <text x="${Math.min(brokenTipX, 245)}" y="${groundY + 14}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="10" font-weight="700" fill="${RED_INK}">
          Yours: ${formatNum(studentShadow)}${escapeHtml(unit)}
        </text>
      `
      : "";

    container.innerHTML = `
      <svg viewBox="0 0 ${svgW} ${svgH}" class="w-full h-auto block" role="img" aria-label="Sun angle and shadow comparison">
        <!-- Rule Callout Banner -->
        <rect x="16" y="10" width="${svgW - 32}" height="28" fill="${DESK}" stroke="${CHARCOAL}" stroke-opacity="0.15" />
        <text x="${svgW / 2}" y="28" text-anchor="middle" font-family="Inter, sans-serif" font-size="12" font-weight="600" fill="${CHARCOAL}">
          ${escapeHtml(sunText)}
        </text>

        <!-- Tower (Opposite) -->
        <line x1="36" y1="${groundY}" x2="295" y2="${groundY}" stroke="${CHARCOAL}" stroke-width="1.8" />
        <rect x="${towerX - 10}" y="${towerTopY + 14}" width="10" height="${groundY - towerTopY - 14}" fill="${highlightMode && !isFixed ? RED_INK : CHARCOAL}" />
        <text x="${towerX - 16}" y="${(towerTopY + 14 + groundY) / 2 + 4}" text-anchor="end" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${highlightMode && !isFixed ? RED_INK : CHARCOAL}">
          Opp: ${formatNum(height)}${escapeHtml(unit)}
        </text>
        <polyline points="${towerX},${groundY - 10} ${towerX + 10},${groundY - 10} ${towerX + 10},${groundY}" fill="none" stroke="${CHARCOAL}" stroke-width="1.4" />

        <!-- Real Physical Ray -->
        <polygon points="${towerX},${towerTopY + 14} ${towerX},${groundY} ${realTipX},${groundY}" fill="${EMERALD_INK}" fill-opacity="0.12" stroke="${EMERALD_INK}" stroke-width="2" />
        ${brokenRaySvg}
        <text x="${realTipX + 6}" y="${groundY - 6}" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${EMERALD_INK}">
          ${activeAngle}°
        </text>

        <!-- Right-side Question Box -->
        <rect x="308" y="48" width="196" height="98" fill="${PAPER}" stroke="${activeAccent}" stroke-width="1.5" />
        <text x="320" y="70" font-family="JetBrains Mono, monospace" font-size="10" font-weight="600" fill="${MUTED}">
          ${isFixed ? "RATIO FIXED" : "WHAT HAPPENED?"}
        </text>
        <text x="320" y="92" font-family="Inter, sans-serif" font-size="12" font-weight="600" fill="${CHARCOAL}">
          Tower = ${formatNum(height)} ${escapeHtml(unit)}
        </text>
        <text x="320" y="114" font-family="Inter, sans-serif" font-size="12" font-weight="700" fill="${activeAccent}">
          ${isFixed ? `Shadow = ${formatNum(trueShadow)} ${escapeHtml(unit)} ✓` : `Your step gives: ${formatNum(studentShadow)} ${escapeHtml(unit)}`}
        </text>
        <text x="320" y="134" font-family="Inter, sans-serif" font-size="11" fill="${MUTED}">
          ${isFixed ? "tan(θ) = Opposite / Adjacent" : "Check: Which side is Opposite?"}
        </text>

        <!-- Bottom Bar Comparison (Super easy to scan!) -->
        <text x="20" y="186" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${CHARCOAL}">Tower Height</text>
        <rect x="${barLeft}" y="174" width="${barScale(height)}" height="16" fill="${CHARCOAL}" opacity="0.8" />
        <text x="${barLeft + barScale(height) + 8}" y="186" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${CHARCOAL}">
          ${formatNum(height)} ${escapeHtml(unit)}
        </text>

        ${
          !isFixed
            ? `
          <text x="20" y="214" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${RED_INK}">Your Formula's Shadow</text>
          <rect x="${barLeft}" y="202" width="${barScale(studentShadow)}" height="16" fill="${RED_INK}" opacity="0.85" />
          <text x="${barLeft + barScale(studentShadow) + 8}" y="214" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${RED_INK}">
            ${formatNum(studentShadow)} ${escapeHtml(unit)} ${shadowMismatchNote}
          </text>
          <text x="20" y="242" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${EMERALD_INK}">Real Physical Shadow</text>
          <rect x="${barLeft}" y="230" width="${barScale(trueShadow)}" height="14" fill="${EMERALD_INK}" opacity="0.35" stroke="${EMERALD_INK}" stroke-dasharray="3 2" />
          <text x="${barLeft + barScale(trueShadow) + 8}" y="241" font-family="JetBrains Mono, monospace" font-size="10.5" font-weight="600" fill="${EMERALD_INK}">
            ${formatNum(trueShadow)} ${escapeHtml(unit)}
          </text>
        `
            : `
          <text x="20" y="216" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${EMERALD_INK}">Corrected Shadow</text>
          <rect x="${barLeft}" y="204" width="${barScale(trueShadow)}" height="16" fill="${EMERALD_INK}" />
          <text x="${barLeft + barScale(trueShadow) + 8}" y="216" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${EMERALD_INK}">
            ${formatNum(trueShadow)} ${escapeHtml(unit)} (Matches ${activeAngle}° sun!)
          </text>
        `
        }
      </svg>
    `;

    caption.textContent = isFixed
      ? `At ${activeAngle}°, a steeper sun casts a shorter shadow (${formatNum(trueShadow)} ${unit}) because tan(${activeAngle}°) = Opposite / Adjacent.`
      : `Try sliding the sun higher (${activeAngle}°): a real shadow gets SHORTER than the ${formatNum(height)} ${unit} tower, but your equation stretches it to ${formatNum(studentShadow)} ${unit}!`;
  }

  /**
   * Engine 2: Geometric Area Box + Live Number Check for (a ± b)^2
   */
  function renderAreaBox({ container, slider, sliderLabel, sliderValue, caption, params, isFixed, highlightMode }) {
    const termA = params.term_a || "x";
    const coeffMatch = String(termA).match(/^(\d+(?:\.\d+)?)\s*([a-zA-Z]+)$/);
    const coeffA = coeffMatch ? Number(coeffMatch[1]) : 1;
    const varA = coeffMatch ? coeffMatch[2] : termA;
    const b = Math.abs(Number(params.term_b)) || 3;
    const op = params.operator === "+" ? "+" : "-";
    const defaultX = Math.max(3, Math.round(Number(params.test_x) || 5));

    slider.min = "3";
    slider.max = "12";
    slider.step = "1";
    const xVal = Number(slider.value) || defaultX;
    const aVal = coeffA * xVal;
    const aExprLabel = coeffA === 1 ? `${varA}²` : `${coeffA * coeffA}${varA}²`;

    sliderLabel.textContent = `Plug in a test number for ${varA}`;
    sliderValue.textContent = `${varA} = ${xVal}`;

    const isSignError = Boolean(params.student_sign_error) && !Boolean(params.student_dropped_middle);
    const trueExpanded = op === "-" ? (aVal - b) * (aVal - b) : (aVal + b) * (aVal + b);
    const brokenExpanded = isSignError
      ? (op === "-" ? (aVal + b) * (aVal + b) : (aVal - b) * (aVal - b))
      : aVal * aVal + b * b;
    const gap = Math.abs(trueExpanded - brokenExpanded);

    const svgW = 520;
    const svgH = 240;
    const boxSize = 148;
    const boxX = 36;
    const boxY = 44;
    const splitA = 102;
    const splitB = boxSize - splitA;

    const stripColor = isFixed ? EMERALD_INK : RED_INK;
    const stripFill = isFixed ? "rgba(15, 138, 95, 0.16)" : "rgba(200, 35, 44, 0.18)";
    const stripWidth = highlightMode && !isFixed ? "2.8" : "1.8";

    // Bar scale for instant visual comparison on the right
    const maxVal = Math.max(trueExpanded, brokenExpanded, 1);
    const barW = (v) => Math.max(16, Math.round((v / maxVal) * 220));

    container.innerHTML = `
      <svg viewBox="0 0 ${svgW} ${svgH}" class="w-full h-auto block" role="img" aria-label="Square area and numeric check">
        <!-- Left: 4-piece square visual -->
        <text x="${boxX + boxSize / 2}" y="20" text-anchor="middle" font-family="Inter, sans-serif" font-size="12" font-weight="600" fill="${CHARCOAL}">
          4 pieces inside (${escapeHtml(termA)} ${op} ${b})²
        </text>
        <text x="${boxX + splitA / 2}" y="${boxY - 6}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="11" fill="${CHARCOAL}">
          ${escapeHtml(termA)}
        </text>
        <text x="${boxX + splitA + splitB / 2}" y="${boxY - 6}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${stripColor}">
          ${op}${b}
        </text>

        <!-- a^2 -->
        <rect x="${boxX}" y="${boxY}" width="${splitA}" height="${splitA}" fill="${DESK}" stroke="${CHARCOAL}" stroke-width="1.5" />
        <text x="${boxX + splitA / 2}" y="${boxY + splitA / 2 + 4}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="13" font-weight="600" fill="${CHARCOAL}">
          ${escapeHtml(aExprLabel)}
        </text>

        <!-- Two missing/corrected middle strips -->
        <rect x="${boxX + splitA}" y="${boxY}" width="${splitB}" height="${splitA}" fill="${stripFill}" stroke="${stripColor}" stroke-width="${stripWidth}" ${!isFixed ? 'stroke-dasharray="4 3"' : ""} />
        <text x="${boxX + splitA + splitB / 2}" y="${boxY + splitA / 2 + 4}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="12" font-weight="700" fill="${stripColor}">
          ${isFixed ? `${op}${b * coeffA}${escapeHtml(varA)}` : "?"}
        </text>

        <rect x="${boxX}" y="${boxY + splitA}" width="${splitA}" height="${splitB}" fill="${stripFill}" stroke="${stripColor}" stroke-width="${stripWidth}" ${!isFixed ? 'stroke-dasharray="4 3"' : ""} />
        <text x="${boxX + splitA / 2}" y="${boxY + splitA + splitB / 2 + 4}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="12" font-weight="700" fill="${stripColor}">
          ${isFixed ? `${op}${b * coeffA}${escapeHtml(varA)}` : "?"}
        </text>

        <!-- b^2 -->
        <rect x="${boxX + splitA}" y="${boxY + splitA}" width="${splitB}" height="${splitB}" fill="${DESK}" stroke="${CHARCOAL}" stroke-width="1.5" />
        <text x="${boxX + splitA + splitB / 2}" y="${boxY + splitA + splitB / 2 + 4}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="12" font-weight="600" fill="${CHARCOAL}">
          +${b * b}
        </text>

        <text x="${boxX + boxSize / 2}" y="${boxY + boxSize + 20}" text-anchor="middle" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${stripColor}">
          ${isFixed ? "All 4 pieces included!" : "2 shaded strips are missing!"}
        </text>

        <!-- Right: Dead-simple Number Check -->
        <rect x="220" y="34" width="284" height="186" fill="${PAPER}" stroke="${CHARCOAL}" stroke-opacity="0.2" />
        <text x="236" y="58" font-family="Inter, sans-serif" font-size="12" font-weight="700" fill="${CHARCOAL}">
          Test with ${escapeHtml(varA)} = ${xVal}:
        </text>

        <!-- True bar -->
        <text x="236" y="84" font-family="JetBrains Mono, monospace" font-size="11" fill="${CHARCOAL}">
          Actual: (${aVal} ${op} ${b})² = ${trueExpanded}
        </text>
        <rect x="236" y="92" width="${barW(trueExpanded)}" height="14" fill="${EMERALD_INK}" />

        <!-- Broken bar -->
        <text x="236" y="132" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${isFixed ? EMERALD_INK : RED_INK}">
          ${isFixed ? `Your fix = ${trueExpanded} ✓` : isSignError ? `Your step (wrong sign): ${brokenExpanded}` : `Your step: ${aVal}² + ${b * b} = ${brokenExpanded}`}
        </text>
        <rect x="236" y="140" width="${barW(isFixed ? trueExpanded : brokenExpanded)}" height="14" fill="${isFixed ? EMERALD_INK : RED_INK}" />

        <line x1="236" y1="168" x2="488" y2="168" stroke="${CHARCOAL}" stroke-opacity="0.15" />
        <text x="236" y="192" font-family="Inter, sans-serif" font-size="12" font-weight="700" fill="${isFixed ? EMERALD_INK : RED_INK}">
          ${isFixed ? "Both match completely!" : `Mismatch: Off by ${gap}!`}
        </text>
        <text x="236" y="208" font-family="Inter, sans-serif" font-size="11" fill="${MUTED}">
          ${isFixed ? "Expansion is balanced." : "Missing the 2 red '?' strips."}
        </text>
      </svg>
    `;

    caption.textContent = isFixed
      ? `At ${varA} = ${xVal}, both ${op}${b * coeffA}${varA} strips are included, so both sides equal ${trueExpanded}.`
      : `Quick check at ${varA} = ${xVal}: (${aVal} ${op} ${b})² is ${trueExpanded}, not ${brokenExpanded} (off by ${gap}) because those two red '?' strips were left out.`;
  }

  /**
   * Engine 3: Physical Balance Scale for Algebra / Equations
   */
  function renderBalanceScale({ container, slider, sliderLabel, sliderValue, caption, params, isFixed, highlightMode }) {
    const varName = params.test_var || "x";
    const defaultVal = params.test_value != null ? Math.round(Number(params.test_value)) : 5;

    slider.min = "-4";
    slider.max = "12";
    slider.step = "1";
    const xVal = slider.value !== "" ? Number(slider.value) : defaultVal;

    sliderLabel.textContent = `Test any number for ${varName}`;
    sliderValue.textContent = `${varName} = ${xVal}`;

    let lhs = evaluateExprInX(params.expr_lhs, xVal);
    let rhs = evaluateExprInX(params.expr_rhs, xVal);

    if (lhs === null || rhs === null) {
      const baseX = params.test_value != null ? Number(params.test_value) : 5;
      const delta = xVal - baseX;
      lhs = (params.lhs_broken != null && Number.isFinite(Number(params.lhs_broken)) ? Number(params.lhs_broken) : 12) + delta * 2;
      rhs = (params.rhs_broken != null && Number.isFinite(Number(params.rhs_broken)) ? Number(params.rhs_broken) : 20) + delta;
    }

    if (isFixed) rhs = lhs;

    const diff = lhs - rhs;
    const isBalanced = Math.abs(diff) < 1e-6 || isFixed;
    const tiltDeg = isBalanced ? 0 : diff > 0 ? -11 : 11;
    const accent = isBalanced ? EMERALD_INK : RED_INK;

    const svgW = 520;
    const svgH = 230;
    const pivotX = 260;
    const pivotY = 112;

    container.innerHTML = `
      <svg viewBox="0 0 ${svgW} ${svgH}" class="w-full h-auto block" role="img" aria-label="Equation balance scale diagram">
        <text x="${pivotX}" y="26" text-anchor="middle" font-family="Inter, sans-serif" font-size="13" font-weight="700" fill="${accent}">
          ${isBalanced ? "Both sides stay equal!" : `Scale tips! Left (${formatNum(lhs)}) ≠ Right (${formatNum(rhs)})`}
        </text>
        <text x="${pivotX}" y="44" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="11" fill="${MUTED}">
          ${escapeHtml(isFixed ? (params.fixed_expr || params.before_expr || "Fixed equation balanced") : (params.broken_expr || params.before_expr || "Plug in " + varName + " = " + xVal))}
        </text>

        <!-- Fulcrum Base -->
        <polygon points="${pivotX},${pivotY + 6} ${pivotX - 24},${pivotY + 76} ${pivotX + 24},${pivotY + 76}" fill="${DESK}" stroke="${CHARCOAL}" stroke-width="2" />
        <line x1="170" y1="${pivotY + 76}" x2="350" y2="${pivotY + 76}" stroke="${CHARCOAL}" stroke-width="2.5" />

        <!-- Tilting Beam -->
        <g transform="rotate(${tiltDeg} ${pivotX} ${pivotY})">
          <line x1="95" y1="${pivotY}" x2="425" y2="${pivotY}" stroke="${accent}" stroke-width="${highlightMode && !isFixed ? 5 : 4}" />
          <circle cx="${pivotX}" cy="${pivotY}" r="6" fill="${CHARCOAL}" />

          <line x1="115" y1="${pivotY}" x2="115" y2="${pivotY + 40}" stroke="${CHARCOAL}" stroke-width="1.5" />
          <rect x="60" y="${pivotY + 40}" width="110" height="44" fill="${PAPER}" stroke="${accent}" stroke-width="2" />
          <text x="115" y="${pivotY + 58}" text-anchor="middle" font-family="Inter, sans-serif" font-size="10" fill="${MUTED}">
            Left Side
          </text>
          <text x="115" y="${pivotY + 75}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="13" font-weight="700" fill="${accent}">
            ${formatNum(lhs)}
          </text>

          <line x1="405" y1="${pivotY}" x2="405" y2="${pivotY + 40}" stroke="${CHARCOAL}" stroke-width="1.5" />
          <rect x="350" y="${pivotY + 40}" width="110" height="44" fill="${PAPER}" stroke="${accent}" stroke-width="2" />
          <text x="405" y="${pivotY + 58}" text-anchor="middle" font-family="Inter, sans-serif" font-size="10" fill="${MUTED}">
            Right Side
          </text>
          <text x="405" y="${pivotY + 75}" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="13" font-weight="700" fill="${accent}">
            ${formatNum(rhs)}
          </text>
        </g>
      </svg>
    `;

    caption.textContent = isBalanced
      ? `At ${varName} = ${xVal}, both sides match (${formatNum(lhs)} = ${formatNum(rhs)}), so your algebra keeps the equation true.`
      : `When ${varName} = ${xVal}, the two sides give ${formatNum(lhs)} and ${formatNum(rhs)} instead of staying equal.`;
  }

  function wrapSvgText(str, maxChars) {
    const words = String(str ?? "").trim().split(/\s+/);
    const lines = [];
    let cur = "";
    for (const w of words) {
      const candidate = cur ? `${cur} ${w}` : w;
      if (candidate.length > maxChars && cur) {
        lines.push(cur);
        cur = w;
        if (lines.length === 1 && w.length > maxChars) {
          cur = w.slice(0, maxChars - 1) + "…";
        }
      } else {
        cur = candidate;
      }
    }
    if (cur) lines.push(cur);
    return lines.slice(0, 2);
  }

  /**
   * Engine 4: General Step & Rule Sanity Check (Geometry, Circles, AP, Coordinate Geometry, Mensuration, Probability)
   */
  function renderStepCompare({ container, slider, sliderPanel, sliderLabel, sliderValue, caption, params, isFixed, highlightMode }) {
    const varLabel = params.check_var || "n";
    slider.min = "4";
    slider.max = "10";
    slider.step = "1";

    const ruleName = params.rule_name || "Check the step against the rule";
    const validLabel = params.valid_step_label || params.before_expr || "Previous valid step";
    const brokenLabel = params.broken_claim_label || params.broken_expr || "Broken claim";
    const faultyPart = params.faulty_part || "Check the rule used here";
    const unit = params.check_unit || "";

    const vLow = evaluateExprInX(params.true_rule_expr, 2);
    const vHigh = evaluateExprInX(params.true_rule_expr, 7);
    const sLow = evaluateExprInX(params.student_rule_expr, 2);
    const sHigh = evaluateExprInX(params.student_rule_expr, 7);
    const variesWithX =
      vLow !== null &&
      vHigh !== null &&
      sLow !== null &&
      sHigh !== null &&
      (Math.abs(vLow - vHigh) > 1e-4 || Math.abs(sLow - sHigh) > 1e-4);

    const isRightTriPythagoras = /\b(?:pythagor|hypotenuse|90°|right triangle|tangent)\b/i.test(
      `${ruleName} ${validLabel} ${brokenLabel} ${faultyPart}`
    );

    if (variesWithX) {
      slider.min = "1";
      slider.max = "8";
    }
    const kVal = slider.value !== "" ? Number(slider.value) : variesWithX ? 3 : 6;

    const accent = isFixed ? EMERALD_INK : RED_INK;
    const svgW = 520;
    const svgH = 256;

    const validLines = wrapSvgText(validLabel, 28);
    const brokenLines = wrapSvgText(brokenLabel, 28);
    const faultLines = wrapSvgText(isFixed ? "Matches the rule cleanly ✓" : faultyPart, 30);

    let bottomSection = "";
    let captionText = "";

    if (variesWithX) {
      if (sliderPanel) sliderPanel.classList.remove("hidden");
      sliderLabel.textContent = `Test with a small value (${varLabel})`;
      sliderValue.textContent = `${varLabel} = ${kVal}`;

      const trueVal = evaluateExprInX(params.true_rule_expr, kVal);
      const studentVal = evaluateExprInX(params.student_rule_expr, kVal);
      const displayStudent = isFixed ? trueVal : studentVal;
      const maxBar = Math.max(Math.abs(trueVal), Math.abs(displayStudent), 1);
      const barW = (v) => Math.max(18, Math.round((Math.abs(v) / maxBar) * 230));
      const diff = Math.abs(trueVal - displayStudent);
      bottomSection = `
        <text x="20" y="160" font-family="Inter, sans-serif" font-size="11" font-weight="700" fill="${CHARCOAL}">
          Sanity check at ${escapeHtml(varLabel)} = ${kVal}:
        </text>
        <text x="20" y="188" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${EMERALD_INK}">Rule gives</text>
        <rect x="135" y="176" width="${barW(trueVal)}" height="15" fill="${EMERALD_INK}" />
        <text x="${143 + barW(trueVal)}" y="188" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${EMERALD_INK}">
          ${formatNum(trueVal)}${escapeHtml(unit)}
        </text>

        <text x="20" y="218" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${accent}">${isFixed ? "Fixed step" : "Your step"}</text>
        <rect x="135" y="206" width="${barW(displayStudent)}" height="15" fill="${accent}" />
        <text x="${143 + barW(displayStudent)}" y="218" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${accent}">
          ${formatNum(displayStudent)}${escapeHtml(unit)} ${!isFixed && diff > 0.01 ? `(Off by ${formatNum(diff)})` : "✓"}
        </text>
      `;
      captionText = isFixed
        ? `Fixed! Your step now satisfies "${ruleName}".`
        : `At ${varLabel} = ${kVal}, your formula gives ${formatNum(studentVal)}${unit} while the rule requires ${formatNum(trueVal)}${unit}.`;
    } else if (isRightTriPythagoras) {
      // Dynamic Right-Triangle Longest-Side Sanity Check (Hypotenuse MUST be longer than either leg, without spoiling constants)
      if (sliderPanel) sliderPanel.classList.remove("hidden");
      const hypDemo = Math.max(4, kVal);
      const legA = 3;
      const realLeg = Math.sqrt(hypDemo * hypDemo - legA * legA);
      const brokenLeg = Math.sqrt(hypDemo * hypDemo + legA * legA);
      sliderLabel.textContent = "Test Hypotenuse Size (side opposite 90°)";
      sliderValue.textContent = `Hyp = ${hypDemo}`;

      const maxSide = Math.max(brokenLeg, hypDemo, 1);
      const barW = (v) => Math.max(24, Math.round((v / maxSide) * 180));
      bottomSection = `
        <text x="20" y="160" font-family="Inter, sans-serif" font-size="11" font-weight="700" fill="${CHARCOAL}">
          In any right triangle, the Hypotenuse (opposite 90°) MUST be the longest side:
        </text>
        <text x="20" y="186" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${CHARCOAL}">Hypotenuse (90°)</text>
        <rect x="145" y="174" width="${barW(hypDemo)}" height="14" fill="${CHARCOAL}" opacity="0.82" />
        <text x="${153 + barW(hypDemo)}" y="185" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${CHARCOAL}">
          ${formatNum(hypDemo)} (Longest!)
        </text>

        <text x="20" y="212" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${accent}">${isFixed ? "Real Leg" : "Your formula leg"}</text>
        <rect x="145" y="200" width="${barW(isFixed ? realLeg : brokenLeg)}" height="14" fill="${accent}" />
        <text x="${153 + barW(isFixed ? realLeg : brokenLeg)}" y="211" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${accent}">
          ${isFixed ? `${formatNum(realLeg)} < ${formatNum(hypDemo)} ✓` : `${formatNum(brokenLeg)} > ${formatNum(hypDemo)} (Impossible!)`}
        </text>

        ${
          !isFixed
            ? `
          <text x="20" y="238" font-family="Inter, sans-serif" font-size="11" font-weight="600" fill="${EMERALD_INK}">Real Leg must be</text>
          <rect x="145" y="226" width="${barW(realLeg)}" height="13" fill="${EMERALD_INK}" opacity="0.35" stroke="${EMERALD_INK}" stroke-dasharray="3 2" />
          <text x="${153 + barW(realLeg)}" y="237" font-family="JetBrains Mono, monospace" font-size="10.5" font-weight="600" fill="${EMERALD_INK}">
            ${formatNum(realLeg)} (< Hypotenuse)
          </text>
        `
            : ""
        }
      `;
      captionText = isFixed
        ? `Fixed! With the 90° opposite side as Hypotenuse (${formatNum(hypDemo)}), the other leg (${formatNum(realLeg)}) stays shorter than the Hypotenuse.`
        : `Look at why your formula breaks: if Hypotenuse = ${formatNum(hypDemo)}, your equation makes the leg ${formatNum(brokenLeg)} — LONGER than the Hypotenuse!`;
    } else {
      // Pure qualitative theorem: hide unused slider cleanly instead of showing a dead control
      if (sliderPanel) sliderPanel.classList.add("hidden");
      bottomSection = `
        <text x="20" y="162" font-family="Inter, sans-serif" font-size="11" font-weight="700" fill="${CHARCOAL}">
          Rule Check: ${escapeHtml(ruleName.slice(0, 56))}
        </text>
        <rect x="20" y="176" width="${svgW - 40}" height="52" fill="${DESK}" stroke="${accent}" stroke-opacity="0.4" />
        <text x="34" y="198" font-family="Inter, sans-serif" font-size="11.5" font-weight="600" fill="${accent}">
          ${isFixed ? "Confirmed: Your corrected step follows the theorem cleanly ✓" : `Why it conflicts: ${escapeHtml(faultyPart)}`}
        </text>
        <text x="34" y="216" font-family="Inter, sans-serif" font-size="11" fill="${MUTED}">
          Compare the green valid condition above with the boxed claim to align the theorem.
        </text>
      `;
      captionText = isFixed
        ? `Fixed! Your step now satisfies "${ruleName}".`
        : `Compare the two boxes: "${faultyPart}" breaks the rule (${ruleName}).`;
    }

    container.innerHTML = `
      <svg viewBox="0 0 ${svgW} ${svgH}" class="w-full h-auto block" role="img" aria-label="Step and rule comparison diagram">
        <!-- Rule Banner -->
        <rect x="16" y="10" width="${svgW - 32}" height="26" fill="${DESK}" stroke="${CHARCOAL}" stroke-opacity="0.15" />
        <text x="${svgW / 2}" y="27" text-anchor="middle" font-family="Inter, sans-serif" font-size="11.5" font-weight="600" fill="${CHARCOAL}">
          Key Rule: ${escapeHtml(ruleName.slice(0, 62))}
        </text>

        <!-- Valid Prior Box (2-line wrap, no mid-word clip) -->
        <rect x="16" y="46" width="218" height="82" fill="${PAPER}" stroke="${EMERALD_INK}" stroke-width="1.6" />
        <text x="28" y="64" font-family="JetBrains Mono, monospace" font-size="10" font-weight="700" fill="${EMERALD_INK}">VALID STEP ✓</text>
        <text x="28" y="84" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${CHARCOAL}">
          ${escapeHtml(validLines[0] || "")}
        </text>
        ${validLines[1] ? `<text x="28" y="100" font-family="JetBrains Mono, monospace" font-size="11" font-weight="600" fill="${CHARCOAL}">${escapeHtml(validLines[1])}</text>` : ""}

        <!-- Arrow -->
        <line x1="238" y1="87" x2="274" y2="87" stroke="${accent}" stroke-width="2" />
        <polygon points="274,82 283,87 274,92" fill="${accent}" />

        <!-- Broken / Fixed Claim Box (2-line wrap, no mid-word clip) -->
        <rect x="288" y="46" width="216" height="82" fill="${isFixed ? "rgba(15, 138, 95, 0.08)" : "rgba(200, 35, 44, 0.08)"}" stroke="${accent}" stroke-width="${highlightMode && !isFixed ? 2.6 : 1.8}" />
        <text x="300" y="64" font-family="JetBrains Mono, monospace" font-size="10" font-weight="700" fill="${accent}">
          ${isFixed ? "FIXED STEP ✓" : "BREAKS HERE ✗"}
        </text>
        <text x="300" y="83" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${accent}">
          ${escapeHtml(brokenLines[0] || "")}
        </text>
        ${brokenLines[1] ? `<text x="300" y="98" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700" fill="${accent}">${escapeHtml(brokenLines[1])}</text>` : ""}
        <text x="300" y="114" font-family="Inter, sans-serif" font-size="10" fill="${MUTED}">
          ${escapeHtml(faultLines[0] || "")}
        </text>
        ${faultLines[1] ? `<text x="300" y="125" font-family="Inter, sans-serif" font-size="10" fill="${MUTED}">${escapeHtml(faultLines[1])}</text>` : ""}

        <line x1="16" y1="140" x2="${svgW - 16}" y2="140" stroke="${CHARCOAL}" stroke-opacity="0.12" />
        ${bottomSection}
      </svg>
    `;

    caption.textContent = captionText;
  }

  function render({ visualType, params, isFixed, highlightMode, preserveSlider = false }) {
    const container = document.getElementById("svg-container");
    const slider = document.getElementById("viz-slider");
    const sliderPanel = document.getElementById("slider-panel");
    const sliderLabel = document.getElementById("viz-slider-label");
    const sliderValue = document.getElementById("viz-slider-value");
    const caption = document.getElementById("viz-caption");
    const titleEl = document.getElementById("visualizer-title");
    const badgeEl = document.getElementById("visualizer-engine-badge");

    if (!container || !slider) return;
    if (sliderPanel) sliderPanel.classList.remove("hidden");

    const safeParams = params || {};
    const titles = {
      trig_triangle: [
        isHypotenuseTrig(safeParams) ? "Which side matches your trig ratio?" : "Does your shadow length make sense?",
        "Interactive Diagram",
      ],
      area_box: ["Do both sides equal the same value?", "Interactive Diagram"],
      balance_scale: ["Does the equation stay balanced?", "Interactive Diagram"],
      step_compare: ["Does this step follow the rule?", "Interactive Diagram"],
    };
    const [title, badge] = titles[visualType] || titles.step_compare;
    titleEl.textContent = title;
    badgeEl.textContent = badge;

    const draw = () => {
      const ctx = {
        container,
        slider,
        sliderPanel,
        sliderLabel,
        sliderValue,
        caption,
        params: safeParams,
        isFixed: Boolean(isFixed),
        highlightMode: Boolean(highlightMode),
      };
      if (visualType === "trig_triangle") return renderTrigTriangle(ctx);
      if (visualType === "area_box") return renderAreaBox(ctx);
      if (visualType === "step_compare") return renderStepCompare(ctx);
      return renderBalanceScale(ctx);
    };

    if (!preserveSlider) {
      if (visualType === "trig_triangle") {
        slider.value = String(Math.min(75, Math.max(25, Math.round(Number(safeParams.angle_deg) || 60))));
      } else if (visualType === "area_box") {
        slider.value = String(Math.max(3, Math.round(Number(safeParams.test_x) || 5)));
      } else if (visualType === "step_compare") {
        const sLow = evaluateExprInX(safeParams.student_rule_expr, 2);
        const sHigh = evaluateExprInX(safeParams.student_rule_expr, 7);
        const isVarying = sLow !== null && sHigh !== null && Math.abs(sLow - sHigh) > 1e-4;
        slider.value = isVarying ? "3" : "6";
      } else {
        slider.value = String(Math.round(Number(safeParams.test_value) || 5));
      }
    }

    draw();
    slider.oninput = draw;
  }

  return { render };
})();
