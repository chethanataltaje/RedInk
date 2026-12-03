/**
 * RedInk Frontend Controller
 * Handles image uploads, one-click samples, normalized red/green bounding box overlay,
 * 3-tier adaptive nudge state machine, Web Speech AI, /api/verify-fix, Twin Check & Study Card PNG export.
 */

(() => {
  "use strict";

  const state = {
    analysis: null,
    imageObjectUrl: null,
    cameraStream: null,
    nudgeLevel: 1,
    maxUnlockedLevel: 1,
    failedAttempts: 0,
    twinAttempts: 0,
    twinNeedsPractice: false,
    stepRevealed: false,
    doubtTurns: [],
    isFixed: false,
    fixedStepText: "",
    recognition: null,
    isListening: false,
  };

  // DOM Elements
  const el = {
    btnHome: document.getElementById("btn-home"),
    btnBackSamples: document.getElementById("btn-back-samples"),
    btnCamera: document.getElementById("btn-camera"),
    cameraUpload: document.getElementById("camera-upload"),
    cameraModal: document.getElementById("camera-modal"),
    cameraVideo: document.getElementById("camera-video"),
    btnCloseCamera: document.getElementById("btn-close-camera"),
    btnCapturePhoto: document.getElementById("btn-capture-photo"),
    btnCameraFallback: document.getElementById("btn-camera-fallback"),
    btnSampleTrig: document.getElementById("btn-sample-trig"),
    btnSampleQuad: document.getElementById("btn-sample-quad"),
    btnSampleAp: document.getElementById("btn-sample-ap"),
    btnSampleCorrect: document.getElementById("btn-sample-correct"),
    fileUpload: document.getElementById("file-upload"),
    emptyState: document.getElementById("empty-state"),
    emptyDropzone: document.getElementById("empty-dropzone"),
    loadingState: document.getElementById("loading-state"),
    workspace: document.getElementById("workspace"),
    globalAlert: document.getElementById("global-alert"),
    globalAlertText: document.getElementById("global-alert-text"),
    btnDismissAlert: document.getElementById("btn-dismiss-alert"),
    notebookImg: document.getElementById("notebook-img"),
    btnRotateImage: document.getElementById("btn-rotate-image"),
    notebookStatusDot: document.getElementById("notebook-status-dot"),
    notebookBadge: document.getElementById("notebook-badge"),
    errorOval: document.getElementById("error-oval"),
    ovalPointer: document.getElementById("oval-pointer"),
    problemStatement: document.getElementById("problem-statement"),
    btnToggleTrace: document.getElementById("btn-toggle-trace"),
    traceChevron: document.getElementById("trace-chevron"),
    traceDrawerBody: document.getElementById("trace-drawer-body"),
    stepTraceDrawer: document.getElementById("step-trace-drawer"),
    btnToggleVisual: document.getElementById("btn-toggle-visual"),
    btnToggleVisualLabel: document.getElementById("btn-toggle-visual-label"),
    btnToggleVisualHeader: document.getElementById("btn-toggle-visual-header"),
    visualCard: document.getElementById("visual-card"),
    visualizerStepHeading: document.getElementById("visualizer-step-heading"),
    diagramLead: document.getElementById("diagram-lead"),
    fixStepHeading: document.getElementById("fix-step-heading"),
    unclearPhotoCard: document.getElementById("unclear-photo-card"),
    unclearPhotoKicker: document.getElementById("unclear-photo-kicker"),
    unclearPhotoHeading: document.getElementById("unclear-photo-heading"),
    unclearPhotoReason: document.getElementById("unclear-photo-reason"),
    btnRetakeCamera: document.getElementById("btn-retake-camera"),
    btnRetakeUpload: document.getElementById("btn-retake-upload"),
    visualChevron: document.getElementById("visual-chevron"),
    visualDrawerBody: document.getElementById("visual-drawer-body"),
    btnToggleDoubt: document.getElementById("btn-toggle-doubt"),
    btnToggleDoubtLabel: document.getElementById("btn-toggle-doubt-label"),
    doubtDrawer: document.getElementById("doubt-drawer"),
    doubtThread: document.getElementById("doubt-thread"),
    doubtForm: document.getElementById("doubt-form"),
    doubtInput: document.getElementById("doubt-input"),
    btnSendDoubt: document.getElementById("btn-send-doubt"),
    unblockPanel: document.getElementById("unblock-panel"),
    btnRevealStep: document.getElementById("btn-reveal-step"),
    revealedStepBox: document.getElementById("revealed-step-box"),
    revealedStepCode: document.getElementById("revealed-step-code"),
    revealedStepExplain: document.getElementById("revealed-step-explain"),
    teacherGuidanceCard: document.getElementById("teacher-guidance-card"),
    teacherAvatar: document.getElementById("teacher-avatar"),
    masteryTeacherAvatar: document.getElementById("mastery-teacher-avatar"),
    nudgeTierBadge: document.getElementById("nudge-tier-badge"),
    nudgeBox: document.getElementById("nudge-box"),
    tierPill1: document.getElementById("tier-pill-1"),
    tierPill2: document.getElementById("tier-pill-2"),
    tierPill3: document.getElementById("tier-pill-3"),
    nudgeText: document.getElementById("nudge-text"),
    btnEscalate: document.getElementById("btn-escalate"),
    btnEscalateLabel: document.getElementById("btn-escalate-label"),
    brokenLinePreview: document.getElementById("broken-line-preview"),
    btnSpeakNudge: document.getElementById("btn-speak-nudge"),
    toggleAutoVoice: document.getElementById("toggle-auto-voice"),
    fixForm: document.getElementById("fix-form"),
    fixInput: document.getElementById("fix-input"),
    btnMicFix: document.getElementById("btn-mic-fix"),
    micStatus: document.getElementById("mic-status"),
    btnCheckFix: document.getElementById("btn-check-fix"),
    verifyFeedback: document.getElementById("verify-feedback"),
    verifyStatusLabel: document.getElementById("verify-status-label"),
    verifyMethodBadge: document.getElementById("verify-method-badge"),
    verifyFeedbackText: document.getElementById("verify-feedback-text"),
    masteryCard: document.getElementById("mastery-card"),
    masteryKicker: document.getElementById("mastery-kicker"),
    masteryStatusPill: document.getElementById("mastery-status-pill"),
    misconceptionPill: document.getElementById("misconception-pill"),
    nextStepHintBox: document.getElementById("next-step-hint-box"),
    nextStepHintText: document.getElementById("next-step-hint-text"),
    twinQuestionText: document.getElementById("twin-question-text"),
    twinInput: document.getElementById("twin-input"),
    btnCheckTwin: document.getElementById("btn-check-twin"),
    twinFeedback: document.getElementById("twin-feedback"),
    btnDownloadCard: document.getElementById("btn-download-card"),
    btnTryAnother: document.getElementById("btn-try-another"),
  };

  function showAlert(msg) {
    el.globalAlertText.textContent = msg;
    el.globalAlert.classList.remove("hidden");
  }

  function hideAlert() {
    el.globalAlert.classList.add("hidden");
  }

  function speakText(text) {
    if (!("speechSynthesis" in window) || !text) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const voices = window.speechSynthesis.getVoices();
    const preferred =
      voices.find((v) => v.lang === "en-IN") ||
      voices.find((v) => v.lang.startsWith("en"));
    if (preferred) utterance.voice = preferred;
    utterance.rate = 0.98;
    window.speechSynthesis.speak(utterance);
  }

  function stopSpeech() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }

  function setLoading(isLoading) {
    if (isLoading) {
      el.emptyState.classList.add("hidden");
      el.workspace.classList.add("hidden");
      el.loadingState.classList.remove("hidden");
      el.btnBackSamples.classList.remove("hidden");
    } else {
      el.loadingState.classList.add("hidden");
    }
  }

  function positionErrorOval(bbox, isFixed) {
    if (!bbox || bbox.length !== 4) {
      el.errorOval.classList.add("hidden");
      return;
    }
    const [ymin, xmin, ymax, xmax] = bbox;
    const padY = 0.6;
    const padX = 0.8;
    const topPct = Math.max(0, ymin / 10 - padY);
    const leftPct = Math.max(0, xmin / 10 - padX);
    const heightPct = Math.min(100 - topPct, (ymax - ymin) / 10 + padY * 2);
    const widthPct = Math.min(100 - leftPct, (xmax - xmin) / 10 + padX * 2);

    el.errorOval.style.top = `${topPct}%`;
    el.errorOval.style.left = `${leftPct}%`;
    el.errorOval.style.height = `${heightPct}%`;
    el.errorOval.style.width = `${widthPct}%`;

    const isAllCorrectAttempt = Boolean(state.analysis && state.analysis.has_error === false);
    const isWideFixedBadge = isFixed && !isAllCorrectAttempt;

    // Keep pointer/correction pill comfortably inside the notebook card without clipping or covering ink
    if (isWideFixedBadge && leftPct + widthPct > 68) {
      el.ovalPointer.className = "absolute left-0 -bottom-7 flex items-center";
    } else if (leftPct + widthPct > 91) {
      el.ovalPointer.className = "absolute right-0 -top-3.5 flex items-center";
    } else {
      el.ovalPointer.className = "absolute left-[calc(100%+6px)] top-1/2 -translate-y-1/2 flex items-center";
    }

    el.errorOval.classList.remove("hidden", "ink-oval-broken", "ink-oval-fixed", "ink-oval-replaced");
    if (isWideFixedBadge) {
      // Keep the wrong ink on paper crossed out in red while showing the student's fixed replacement beside it
      el.errorOval.classList.add("ink-oval-replaced");
      const badge = document.createElement("span");
      badge.className = "px-2 py-0.5 bg-emeraldink text-paper border border-paper shadow-sm font-mono text-[11px] font-semibold whitespace-nowrap";
      badge.textContent = state.fixedStepText ? `${state.fixedStepText} ✓` : "Replaced ✓";
      el.ovalPointer.replaceChildren(badge);
    } else if (isFixed) {
      el.errorOval.classList.add("ink-oval-fixed");
      el.ovalPointer.innerHTML = `
        <svg width="24" height="24" viewBox="0 0 24 24" aria-label="Step fixed checkmark">
          <rect x="1" y="1" width="22" height="22" fill="#0F8A5F" stroke="#FFFFFF" stroke-width="1.5" />
          <polyline points="6.5 12.5 10.2 16 17.5 8.5" fill="none" stroke="#FFFFFF" stroke-width="2.4" stroke-linecap="square" />
        </svg>
      `;
    } else {
      el.errorOval.classList.add("ink-oval-broken");
      el.ovalPointer.innerHTML = `
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-label="Red fountain pen pointing at broken step">
          <!-- Sleek angled fountain pen nib pointing bottom-left at the red oval -->
          <path d="M16.5 3.5L20.5 7.5L10.5 17.5L4.5 19.5L6.5 13.5L16.5 3.5Z" fill="#C8232C" stroke="#141414" stroke-width="1.5" stroke-linejoin="round" />
          <path d="M14.5 5.5L18.5 9.5" stroke="#FFFFFF" stroke-width="1.3" />
          <path d="M6.5 13.5L10.5 17.5L4.5 19.5Z" fill="#FFFFFF" stroke="#141414" stroke-width="1.3" stroke-linejoin="round" />
          <line x1="4.5" y1="19.5" x2="8.5" y2="15.5" stroke="#C8232C" stroke-width="1.3" />
        </svg>
      `;
    }
  }

  function buildTeacherAvatarSvg(mood) {
    // 56x56 zoomed-in editorial portrait so facial expressions are immediately clear
    const accent = mood === "celebrating" ? "#0F8A5F" : "#C8232C";
    let eyesAndBrows = "";
    let mouth = "";
    let moodCue = "";

    if (mood === "celebrating") {
      eyesAndBrows = `
        <path d="M16 25 Q19.5 21 23 25" fill="none" stroke="#141414" stroke-width="2.2" stroke-linecap="round" />
        <path d="M33 25 Q36.5 21 40 25" fill="none" stroke="#141414" stroke-width="2.2" stroke-linecap="round" />
      `;
      mouth = `<path d="M21 32 Q28 38.5 35 32" fill="#C8232C" fill-opacity="0.18" stroke="#141414" stroke-width="2.2" stroke-linecap="round" />`;
      moodCue = `<polygon points="48,7 49.8,11.2 54,13 49.8,14.8 48,19 46.2,14.8 42,13 46.2,11.2" fill="#0F8A5F" />`;
    } else if (mood === "encouraging") {
      eyesAndBrows = `
        <path d="M16 18.5 Q19.5 16 23 18" fill="none" stroke="#141414" stroke-width="1.8" stroke-linecap="round" />
        <path d="M33 18 Q36.5 16 40 18.5" fill="none" stroke="#141414" stroke-width="1.8" stroke-linecap="round" />
        <circle cx="19.5" cy="24.5" r="2" fill="#141414" />
        <circle cx="36.5" cy="24.5" r="2" fill="#141414" />
      `;
      mouth = `<path d="M22 32.5 Q28 36.5 34 32.5" fill="none" stroke="#141414" stroke-width="2.1" stroke-linecap="round" />`;
    } else {
      // curious (Hint 1): one raised eyebrow + thinking mouth + tiny '?' cue
      eyesAndBrows = `
        <line x1="16" y1="19" x2="23" y2="19" stroke="#141414" stroke-width="1.8" stroke-linecap="round" />
        <path d="M32.5 17.5 Q36.5 13.5 40.5 17" fill="none" stroke="#141414" stroke-width="1.9" stroke-linecap="round" />
        <circle cx="19.5" cy="24.5" r="2" fill="#141414" />
        <circle cx="36.5" cy="24.5" r="2" fill="#141414" />
      `;
      mouth = `<path d="M24 33 Q28 31.8 32 33.5" fill="none" stroke="#141414" stroke-width="2.1" stroke-linecap="round" />`;
      moodCue = `<text x="48" y="16" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="13" font-weight="700" fill="#C8232C">?</text>`;
    }

    return `
      <svg width="56" height="56" viewBox="0 0 56 56" aria-label="Teacher avatar (${mood})">
        <!-- Shoulders & Collar -->
        <path d="M6 56 C8 44, 17 40, 28 40 C39 40, 48 44, 50 56 Z" fill="#141414" />
        <polygon points="22,40 28,48 34,40" fill="#FFFFFF" />
        <!-- Neck & Ears -->
        <rect x="24" y="35" width="8" height="7" fill="#FFFFFF" stroke="#141414" stroke-width="1.6" />
        <circle cx="12.5" cy="25.5" r="3" fill="#FFFFFF" stroke="#141414" stroke-width="1.6" />
        <circle cx="43.5" cy="25.5" r="3" fill="#FFFFFF" stroke="#141414" stroke-width="1.6" />
        <!-- Face -->
        <circle cx="28" cy="24.5" r="14" fill="#FFFFFF" stroke="#141414" stroke-width="2" />
        <!-- Parted Hair -->
        <path d="M14 23 C14 11.5, 22 8, 30.5 9 C38 10, 42 15, 42 22.5 C38 17, 33 15.5, 27 16 C21 16.4, 17 18.8, 14 23 Z" fill="#141414" />
        <!-- Thin Wireframe Glasses -->
        <circle cx="19.5" cy="24.5" r="5" fill="none" stroke="#141414" stroke-width="1.5" />
        <circle cx="36.5" cy="24.5" r="5" fill="none" stroke="#141414" stroke-width="1.5" />
        <line x1="24.5" y1="24.5" x2="31.5" y2="24.5" stroke="#141414" stroke-width="1.5" />
        ${eyesAndBrows}
        ${mouth}
        <!-- Slim Red Pen -->
        <line x1="43" y1="53" x2="51" y2="37" stroke="${accent}" stroke-width="3" stroke-linecap="round" />
        <polygon points="51,37 52.5,33.5 49.2,35.6" fill="#141414" />
        ${moodCue}
      </svg>
    `;
  }

  function renderTeacherAvatars(mood) {
    if (el.teacherAvatar) el.teacherAvatar.innerHTML = buildTeacherAvatarSvg(mood);
    if (el.masteryTeacherAvatar) el.masteryTeacherAvatar.innerHTML = buildTeacherAvatarSvg("celebrating");
  }

  function renderStepTrace(steps) {
    el.stepTraceDrawer.innerHTML = "";
    if (!steps || !steps.length) {
      el.stepTraceDrawer.innerHTML =
        '<p class="p-4 text-xs text-muted font-mono">No steps extracted from image.</p>';
      return;
    }

    steps.forEach((step, idx) => {
      const row = document.createElement("div");
      row.style.animationDelay = `${idx * 70}ms`;
      row.className = `px-4 py-3 flex items-start gap-3 animate-step-in ${
        step.is_valid ? "bg-paper" : "bg-redink/5"
      }`;

      const iconSvg = step.is_valid
        ? `<svg class="w-4 h-4 text-emeraldink shrink-0 mt-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><polyline points="20 6 9 17 4 12" /></svg>`
        : `<svg class="w-4 h-4 text-redink shrink-0 mt-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg>`;

      const textWrap = document.createElement("div");
      textWrap.className = "min-w-0 flex-1";

      const topLine = document.createElement("div");
      topLine.className = "flex flex-wrap items-center gap-2";

      const numSpan = document.createElement("span");
      numSpan.className = "font-mono text-[11px] uppercase tracking-wider text-muted";
      numSpan.textContent = `Step ${step.step_number}`;

      const exprCode = document.createElement("code");
      exprCode.className = `font-mono text-xs sm:text-sm font-medium ${
        step.is_valid ? "text-charcoal" : "text-redink"
      }`;
      exprCode.textContent = step.expression;

      const noteP = document.createElement("p");
      noteP.className = "text-xs text-muted mt-0.5";
      noteP.textContent = step.note;

      topLine.append(numSpan, exprCode);
      textWrap.append(topLine, noteP);
      row.innerHTML = iconSvg;
      row.appendChild(textWrap);
      el.stepTraceDrawer.appendChild(row);
    });
  }

  function renderNudge() {
    const a = state.analysis;
    if (!a) return;

    const labels = {
      1: ["Teacher's Note · Hint 1 of 3", "I'm still confused — break it down", a.nudge_level_1],
      2: ["Teacher's Note · Hint 2 of 3", "Still stuck — give me a blank to fill", a.nudge_level_2],
      3: ["Teacher's Note · Hint 3 of 3", "Final hint shown", a.nudge_level_3],
    };
    const [badgeText, btnText, content] = labels[state.nudgeLevel] || labels[1];

    el.nudgeTierBadge.textContent = badgeText;
    el.nudgeText.textContent = content;
    el.btnEscalateLabel.textContent = btnText;

    // Update 3-tier ladder tabs (lock future hints until escalated or wrong try)
    const tierNames = ["1. Quick Clue", "2. Break It Down", "3. Fill the Blank"];
    [el.tierPill1, el.tierPill2, el.tierPill3].forEach((pill, index) => {
      const tier = index + 1;
      const unlocked = tier <= state.maxUnlockedLevel;
      pill.disabled = !unlocked;
      pill.classList.remove("hint-unlock-pulse");
      if (!unlocked) {
        pill.innerHTML = `<span class="inline-flex items-center justify-center gap-1"><svg class="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="11" width="18" height="11" rx="0"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>${tierNames[index]}</span>`;
        pill.className = "px-2 py-1.5 border border-charcoal/15 bg-desk/40 text-muted text-center opacity-50 cursor-not-allowed transition-colors";
      } else if (tier === state.nudgeLevel) {
        pill.textContent = tierNames[index];
        pill.className = "px-2 py-1.5 border border-redink bg-redink/10 text-redink font-semibold text-center cursor-pointer transition-colors";
      } else {
        pill.textContent = tierNames[index];
        pill.className = "px-2 py-1.5 border border-charcoal/30 bg-paper text-charcoal hover:bg-desk text-center cursor-pointer transition-colors";
      }
    });

    if (state.justUnlockedTier && state.justUnlockedTier >= 2) {
      const newlyUnlocked = [el.tierPill1, el.tierPill2, el.tierPill3][state.justUnlockedTier - 1];
      if (newlyUnlocked) newlyUnlocked.classList.add("hint-unlock-pulse");
      state.justUnlockedTier = null;
    }
    el.btnEscalate.disabled = state.nudgeLevel >= 3 || state.isFixed || !a.has_error;
    el.btnEscalate.classList.toggle("opacity-50", el.btnEscalate.disabled);
    el.btnEscalate.classList.toggle("cursor-not-allowed", el.btnEscalate.disabled);

    // Update reactive teacher avatar: curious (Hint 1) -> encouraging (Hints 2 & 3) -> celebrating (fixed)
    const avatarMood = state.isFixed
      ? "celebrating"
      : state.nudgeLevel >= 2
        ? "encouraging"
        : "curious";
    renderTeacherAvatars(avatarMood);

    // Highlight broken region on SVG automatically at Level 2+ (preserve user's slider position after initial render)
    window.RedInkVisualizers.render({
      visualType: a.visual_type,
      params: a.visual_params,
      isFixed: state.isFixed,
      highlightMode: state.nudgeLevel >= 2,
      preserveSlider: Boolean(state.hasRenderedViz),
    });
    state.hasRenderedViz = true;

    if (el.toggleAutoVoice.checked && !state.isFixed) {
      speakText(content);
    }
  }

  function renderWorkspace(analysis, imageUrl) {
    state.analysis = analysis;
    state.nudgeLevel = 1;
    state.maxUnlockedLevel = 1;
    state.justUnlockedTier = null;
    state.failedAttempts = 0;
    state.twinAttempts = 0;
    state.twinNeedsPractice = false;
    state.stepRevealed = false;
    state.doubtTurns = [];
    state.hasRenderedViz = false;
    state.isFixed = !analysis.has_error;
    state.fixedStepText = "";

    if (state.imageObjectUrl && state.imageObjectUrl !== imageUrl) {
      URL.revokeObjectURL(state.imageObjectUrl);
    }
    state.imageObjectUrl = imageUrl;

    el.notebookImg.src = imageUrl;
    el.problemStatement.textContent = analysis.problem_statement || "Uploaded maths attempt";
    el.brokenLinePreview.textContent = analysis.broken_line_text || "None";

    // Reset UI & collapse extras by default
    el.fixInput.value = "";
    el.verifyFeedback.classList.add("hidden");
    el.teacherGuidanceCard.classList.remove("hidden");
    el.visualCard.classList.remove("hidden");
    el.unclearPhotoCard.classList.add("hidden");
    el.masteryCard.classList.add("hidden");
    el.masteryKicker.textContent = "Step Fixed ✓ · Concept Mastered";
    el.masteryStatusPill.textContent = "SOLVED";
    el.nextStepHintBox.classList.remove("hidden");
    el.nextStepHintText.textContent = "";
    el.btnDownloadCard.disabled = false;
    el.btnDownloadCard.classList.remove("opacity-40", "cursor-not-allowed");
    el.btnDownloadCard.title = "";
    el.twinInput.value = "";
    el.twinFeedback.classList.add("hidden");
    el.unblockPanel.classList.add("hidden");
    el.revealedStepBox.classList.add("hidden");
    el.btnRevealStep.disabled = false;
    el.btnRevealStep.classList.remove("hidden");
    el.doubtThread.innerHTML = "";
    el.doubtInput.value = "";
    el.doubtDrawer.classList.add("hidden");
    el.btnToggleDoubt.setAttribute("aria-expanded", "false");
    el.btnToggleDoubtLabel.textContent = "Ask a doubt";
    el.traceDrawerBody.classList.add("hidden");
    el.traceChevron.classList.remove("rotate-180");
    el.btnToggleTrace.setAttribute("aria-expanded", "false");
    setVisualOpen(true);

    const stepLabel = analysis.error_step_number ? `Step ${analysis.error_step_number}` : "this step";
    el.visualizerStepHeading.textContent = `Look at why ${stepLabel} breaks`;
    el.diagramLead.textContent = `This drawing uses your numbers from ${stepLabel}. Drag the slider below to see why it doesn't match the question.`;
    el.fixStepHeading.textContent = `Fix ${stepLabel} below`;

    // Edge Case 1: Blurry / dark / illegible photo
    if (analysis.is_image_clear === false) {
      el.notebookBadge.textContent = "Photo Unclear";
      el.notebookBadge.className = "font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-redink text-redink bg-redink/5";
      el.notebookStatusDot.className = "w-2 h-2 bg-redink";
      positionErrorOval(null, false);
      renderStepTrace(analysis.steps);
      el.visualCard.classList.add("hidden");
      el.teacherGuidanceCard.classList.add("hidden");
      el.unclearPhotoKicker.textContent = "Photo Needs a Retake";
      el.unclearPhotoHeading.textContent = "I couldn't read this attempt clearly";
      el.unclearPhotoReason.textContent =
        analysis.clarity_issue ||
        "Please take a sharper, well-lit photo showing both the maths question and your written steps.";
      el.unclearPhotoCard.classList.remove("hidden");
      el.btnBackSamples.classList.remove("hidden");
      el.workspace.classList.remove("hidden");
      return;
    }

    // Edge Case 2: Non-maths image (meme, selfie, blank page, other subject)
    if (analysis.is_math_problem === false) {
      el.notebookBadge.textContent = "No Maths Found";
      el.notebookBadge.className = "font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-taupe text-charcoal bg-desk";
      el.notebookStatusDot.className = "w-2 h-2 bg-taupe";
      positionErrorOval(null, false);
      renderStepTrace([]);
      el.visualCard.classList.add("hidden");
      el.teacherGuidanceCard.classList.add("hidden");
      el.unclearPhotoKicker.textContent = "Not a Maths Problem";
      el.unclearPhotoHeading.textContent = "I couldn't find a maths question here";
      el.unclearPhotoReason.textContent =
        "Upload a photo of a maths problem and your working so I can check your steps!";
      el.unclearPhotoCard.classList.remove("hidden");
      el.btnBackSamples.classList.remove("hidden");
      el.workspace.classList.remove("hidden");
      return;
    }

    // Edge Case 3: Question only — no student working yet
    if (analysis.has_student_attempt === false) {
      el.notebookBadge.textContent = "No Working Yet";
      el.notebookBadge.className = "font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-taupe text-charcoal bg-desk";
      el.notebookStatusDot.className = "w-2 h-2 bg-taupe";
      positionErrorOval(null, false);
      renderStepTrace([]);
      el.visualCard.classList.add("hidden");
      el.teacherGuidanceCard.classList.add("hidden");
      el.unclearPhotoKicker.textContent = "Your Turn First";
      el.unclearPhotoHeading.textContent = "I see the question, but no working yet!";
      el.unclearPhotoReason.textContent =
        "Try writing your first 1–2 steps in your notebook and upload again so I can guide you without giving away the answer.";
      el.unclearPhotoCard.classList.remove("hidden");
      el.btnBackSamples.classList.remove("hidden");
      el.workspace.classList.remove("hidden");
      return;
    }

    // Edge Case 4: Student got the question 100% right (zero mistakes!)
    if (analysis.has_error === false) {
      el.notebookBadge.textContent = "100% Correct ✓";
      el.notebookBadge.className = "font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-emeraldink/40 text-emeraldink bg-emeraldink/10";
      el.notebookStatusDot.className = "w-2 h-2 bg-emeraldink";
      const greenBox = analysis.final_answer_bbox || analysis.error_bbox;
      positionErrorOval(greenBox, true);
      renderStepTrace(analysis.steps);
      renderTeacherAvatars("celebrating");

      el.visualCard.classList.add("hidden");
      el.teacherGuidanceCard.classList.add("hidden");
      el.masteryKicker.textContent = "100% Spot On · Every Step Valid";
      el.misconceptionPill.textContent = analysis.expected_concept || "All Steps Verified";
      el.masteryStatusPill.textContent = "ALL RIGHT ✓";
      el.nextStepHintText.textContent =
        analysis.nudge_level_1 ||
        "Great work — every single step in your solution is solid! Try the 15-second challenge below.";
      el.twinQuestionText.textContent = analysis.twin_question;
      state.fixedStepText = analysis.steps?.length ? analysis.steps[analysis.steps.length - 1].expression : "All steps valid";
      el.masteryCard.classList.remove("hidden");
      el.btnBackSamples.classList.remove("hidden");
      el.workspace.classList.remove("hidden");
      return;
    }

    // Standard case: Broken step pinpointed
    el.notebookBadge.textContent = `Step ${analysis.error_step_number || "?"} · RedInk`;
    el.notebookBadge.className = "font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-redink/40 text-redink bg-redink/5";
    el.notebookStatusDot.className = "w-2 h-2 bg-redink";

    positionErrorOval(analysis.error_bbox, false);
    renderStepTrace(analysis.steps);
    renderNudge();

    el.fixInput.disabled = false;
    el.btnCheckFix.disabled = false;
    el.btnCheckFix.classList.remove("opacity-50");

    el.btnBackSamples.classList.remove("hidden");
    el.workspace.classList.remove("hidden");
  }

  async function prepareImageForUpload(fileOrBlob, filename) {
    const isHeic = /\.heic$|\.heif$/i.test(filename || "") || /heic|heif/i.test(fileOrBlob.type || "");
    if (isHeic) {
      throw new Error(
        "iPhone .HEIC photos can't preview directly in this browser. Please take a quick screenshot or switch iPhone Camera → Formats → Most Compatible (JPG)."
      );
    }

    // Client-side pre-resize for large Android/phone JPEGs (> 1.5 MB) to keep uploads instant
    if (fileOrBlob.size > 1.5 * 1024 * 1024 && typeof createImageBitmap === "function") {
      try {
        const bitmap = await createImageBitmap(fileOrBlob);
        const maxDim = 1600;
        const scale = Math.min(1, maxDim / Math.max(bitmap.width, bitmap.height));
        const targetW = Math.round(bitmap.width * scale);
        const targetH = Math.round(bitmap.height * scale);
        const canvas = document.createElement("canvas");
        canvas.width = targetW;
        canvas.height = targetH;
        canvas.getContext("2d").drawImage(bitmap, 0, 0, targetW, targetH);
        bitmap.close();
        const compressed = await new Promise((resolve) =>
          canvas.toBlob(resolve, "image/jpeg", 0.88)
        );
        if (compressed) {
          return { blob: compressed, uploadName: (filename || "photo").replace(/\.[^.]+$/, "") + ".jpg" };
        }
      } catch {
        // Fall through to raw upload if browser bitmap decoding fails
      }
    }
    return { blob: fileOrBlob, uploadName: filename || "attempt.png" };
  }

  function rotateBboxCw(bbox, degCw) {
    if (!bbox || bbox.length !== 4) return bbox;
    const [ymin, xmin, ymax, xmax] = bbox;
    const deg = ((degCw % 360) + 360) % 360;
    if (deg === 90) return [xmin, 1000 - ymax, xmax, 1000 - ymin];
    if (deg === 180) return [1000 - ymax, 1000 - xmax, 1000 - ymin, 1000 - xmin];
    if (deg === 270) return [1000 - xmax, ymin, 1000 - xmin, ymax];
    return bbox;
  }

  async function rotateImageUrlCw(url, degCw) {
    const deg = ((degCw % 360) + 360) % 360;
    if (!deg) return url;
    const img = new Image();
    img.src = url;
    await new Promise((resolve, reject) => {
      img.onload = resolve;
      img.onerror = reject;
    });
    const canvas = document.createElement("canvas");
    const swap = deg === 90 || deg === 270;
    canvas.width = swap ? img.naturalHeight : img.naturalWidth;
    canvas.height = swap ? img.naturalWidth : img.naturalHeight;
    const ctx = canvas.getContext("2d");
    ctx.translate(canvas.width / 2, canvas.height / 2);
    ctx.rotate((deg * Math.PI) / 180);
    ctx.drawImage(img, -img.naturalWidth / 2, -img.naturalHeight / 2);
    const rotatedBlob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
    return rotatedBlob ? URL.createObjectURL(rotatedBlob) : url;
  }

  async function analyzeFile(fileOrBlob, filename = "attempt.png") {
    hideAlert();
    stopSpeech();
    setLoading(true);

    let localUrl = null;
    try {
      const { blob, uploadName } = await prepareImageForUpload(fileOrBlob, filename);
      const formData = new FormData();
      formData.append("file", blob, uploadName);
      localUrl = URL.createObjectURL(blob);

      const res = await fetch("/api/analyze", {
        method: "POST",
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `Server returned ${res.status}`);
      }
      if (data.display_rotation_cw) {
        const rotatedUrl = await rotateImageUrlCw(localUrl, data.display_rotation_cw);
        if (rotatedUrl !== localUrl) {
          URL.revokeObjectURL(localUrl);
          localUrl = rotatedUrl;
        }
      }
      setLoading(false);
      renderWorkspace(data, localUrl);
    } catch (err) {
      if (localUrl) URL.revokeObjectURL(localUrl);
      setLoading(false);
      el.btnBackSamples.classList.add("hidden");
      el.emptyState.classList.remove("hidden");
      showAlert(err.message || "Could not analyze the image. Check your GEMINI_API_KEY in .env.");
    }
  }

  async function loadSample(samplePath, sampleName) {
    try {
      const res = await fetch(samplePath);
      if (!res.ok) throw new Error(`Missing sample image at ${samplePath}`);
      const blob = await res.blob();
      await analyzeFile(blob, sampleName);
    } catch (err) {
      showAlert(err.message);
    }
  }

  function getPreviousValidStep(analysis) {
    if (!analysis || !analysis.steps || !analysis.error_step_number) return null;
    const prevSteps = analysis.steps.filter(
      (s) => s.step_number < analysis.error_step_number && s.is_valid
    );
    return prevSteps.length ? prevSteps[prevSteps.length - 1].expression : null;
  }

  async function handleFixSubmit(e) {
    e.preventDefault();
    const a = state.analysis;
    if (!a || !a.has_error) return;

    const studentStep = el.fixInput.value.trim();
    if (!studentStep) {
      showAlert("Please type or speak your corrected step first.");
      return;
    }

    hideAlert();
    el.btnCheckFix.disabled = true;
    el.btnCheckFix.textContent = "Checking...";

    try {
      const res = await fetch("/api/verify-fix", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          original_broken_step: a.broken_line_text || "",
          student_new_step: studentStep,
          expected_concept: a.expected_concept,
          problem_context: a.problem_statement,
          previous_valid_step: getPreviousValidStep(a),
          visual_type: a.visual_type,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Verification failed");

      el.verifyFeedback.classList.remove("hidden", "border-redink", "border-emeraldink", "border-taupe", "bg-redink/5", "bg-emeraldink/5", "bg-desk");
      if (data.is_fixed) {
        state.isFixed = true;
        state.fixedStepText = studentStep;

        el.verifyFeedback.classList.add("border-emeraldink", "bg-emeraldink/5");
        el.verifyStatusLabel.textContent = "Step Fixed";
        el.verifyStatusLabel.className = "font-mono text-[11px] uppercase tracking-wider font-semibold text-emeraldink";
        el.notebookBadge.textContent = "Step Fixed ✓";
        el.notebookBadge.className = "font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-emeraldink/40 text-emeraldink bg-emeraldink/10";
        el.notebookStatusDot.className = "w-2 h-2 bg-emeraldink";

        // Transition red ink oval to emerald green
        positionErrorOval(a.error_bbox, true);

        // Update SVG diagram into solved equilibrium state
        const mergedParams = {
          ...(a.visual_params || {}),
          ...(data.updated_visual_params || {}),
          fixed_expr: studentStep,
        };
        window.RedInkVisualizers.render({
          visualType: a.visual_type,
          params: mergedParams,
          isFixed: true,
          highlightMode: false,
        });

        // Unlock Mastery + Twin Question Card (replace hint box cleanly on solved state)
        el.misconceptionPill.textContent = a.misconception_tag;
        el.nextStepHintText.textContent =
          data.next_step_hint ||
          data.feedback ||
          "Great! Now continue solving the remaining steps in your notebook.";
        el.nextStepHintBox.classList.remove("hidden");
        el.twinQuestionText.textContent = a.twin_question;
        el.teacherGuidanceCard.classList.add("hidden");
        el.masteryCard.classList.remove("hidden");
        renderTeacherAvatars("celebrating");
        el.unblockPanel.classList.add("hidden");
        el.btnEscalate.disabled = true;
        el.btnEscalate.classList.add("opacity-50");
      } else if (data.skipped_ahead) {
        el.verifyFeedback.classList.add("border-taupe", "bg-desk");
        el.verifyStatusLabel.textContent = "Rewrite This Step First";
        el.verifyStatusLabel.className = "font-mono text-[11px] uppercase tracking-wider font-semibold text-charcoal";
      } else {
        state.failedAttempts += 1;
        // Unlock the next hint tab automatically after an incorrect attempt with gentle pulse
        if (state.maxUnlockedLevel < 3) {
          state.maxUnlockedLevel = Math.min(3, state.maxUnlockedLevel + 1);
          state.justUnlockedTier = state.maxUnlockedLevel;
          renderNudge();
        }
        el.verifyFeedback.classList.add("border-redink", "bg-redink/5");
        el.verifyStatusLabel.textContent = "Still Not Quite";
        el.verifyStatusLabel.className = "font-mono text-[11px] uppercase tracking-wider font-semibold text-redink";
        maybeShowUnblock();
      }

      const methodLabels = {
        sympy: "Math Verified",
        sympy_and_llm: "Math + AI Verified",
        llm: "AI Checked",
      };
      el.verifyMethodBadge.textContent = methodLabels[data.verification_method] || "Verified";
      el.verifyMethodBadge.className =
        "font-mono text-[10px] uppercase tracking-wider px-1.5 py-0.5 border border-charcoal/20 bg-paper text-muted";
      el.verifyFeedbackText.textContent = data.feedback;

      if (el.toggleAutoVoice.checked) {
        speakText(data.feedback);
      }
    } catch (err) {
      showAlert(err.message);
    } finally {
      el.btnCheckFix.disabled = false;
      el.btnCheckFix.textContent = "Check My Step";
    }
  }

  function maybeShowUnblock() {
    if (state.nudgeLevel >= 3 && state.failedAttempts >= 2 && !state.isFixed && !state.stepRevealed) {
      el.unblockPanel.classList.remove("hidden");
    }
  }

  async function handleDoubtSubmit(e) {
    e.preventDefault();
    const a = state.analysis;
    if (!a) return;
    const question = el.doubtInput.value.trim();
    if (!question) return;

    const studentBubble = document.createElement("div");
    studentBubble.className = "bg-paper border border-charcoal/15 px-3 py-2 text-charcoal";
    studentBubble.innerHTML = `<span class="font-semibold">You:</span> `;
    studentBubble.appendChild(document.createTextNode(question));
    el.doubtThread.appendChild(studentBubble);
    el.doubtInput.value = "";
    el.btnSendDoubt.disabled = true;
    el.btnSendDoubt.textContent = "...";

    try {
      const res = await fetch("/api/ask-doubt", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          problem_context: a.problem_statement,
          broken_step: a.broken_line_text || "",
          expected_concept: a.expected_concept,
          student_question: question,
          recent_turns: state.doubtTurns,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Could not answer doubt");

      state.doubtTurns.push(`Student: ${question}`, `Teacher: ${data.answer}`);

      const teacherBubble = document.createElement("div");
      teacherBubble.className = "bg-paper border-l-2 border-redink px-3 py-2 text-charcoal";
      teacherBubble.innerHTML = `<span class="font-semibold text-redink">Teacher:</span> `;
      teacherBubble.appendChild(document.createTextNode(data.answer));
      el.doubtThread.appendChild(teacherBubble);
      el.doubtThread.scrollTop = el.doubtThread.scrollHeight;

      if (el.toggleAutoVoice.checked) {
        speakText(data.answer);
      }
    } catch (err) {
      showAlert(err.message);
    } finally {
      el.btnSendDoubt.disabled = false;
      el.btnSendDoubt.textContent = "Ask";
    }
  }

  async function handleRevealStep() {
    const a = state.analysis;
    if (!a || state.stepRevealed) return;

    el.btnRevealStep.disabled = true;
    el.btnRevealStep.textContent = "Loading...";

    try {
      const res = await fetch("/api/reveal-step", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          problem_context: a.problem_statement,
          previous_valid_step: getPreviousValidStep(a),
          broken_step: a.broken_line_text || "",
          expected_concept: a.expected_concept,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Could not reveal step");

      state.stepRevealed = true;
      state.fixedStepText = data.corrected_line;

      el.notebookBadge.textContent = "Step Shown ✓";
      el.notebookBadge.className = "font-mono text-[11px] uppercase tracking-wider px-2 py-0.5 border border-emeraldink/40 text-emeraldink bg-emeraldink/10";
      el.notebookStatusDot.className = "w-2 h-2 bg-emeraldink";
      positionErrorOval(a.error_bbox, true);
      window.RedInkVisualizers.render({
        visualType: a.visual_type,
        params: { ...(a.visual_params || {}), fixed_expr: data.corrected_line },
        isFixed: true,
        highlightMode: false,
        preserveSlider: true,
      });

      el.btnRevealStep.classList.add("hidden");
      el.revealedStepCode.textContent = data.corrected_line;
      el.revealedStepExplain.textContent = data.explanation;
      el.revealedStepBox.classList.remove("hidden");

      // Show Twin Question immediately so the student must prove understanding
      el.misconceptionPill.textContent = a.misconception_tag;
      el.masteryKicker.textContent = "Step Shown · Confirm Rule";
      el.masteryStatusPill.textContent = "CHECK RULE";
      el.nextStepHintText.textContent = "Finish the remaining steps in your notebook, and try the Twin Question below to confirm this rule.";
      el.twinQuestionText.textContent = a.twin_question;
      el.masteryCard.classList.remove("hidden");
      el.btnDownloadCard.disabled = true;
      el.btnDownloadCard.classList.add("opacity-40", "cursor-not-allowed");
      el.btnDownloadCard.title = "Pass the Twin Question above first to unlock your Study Card";
    } catch (err) {
      el.btnRevealStep.disabled = false;
      el.btnRevealStep.textContent = "Show just this one step";
      showAlert(err.message);
    }
  }

  async function checkTwinAnswer() {
    const a = state.analysis;
    if (!a) return;
    const userAns = el.twinInput.value.trim();
    if (!userAns) return;

    state.twinAttempts += 1;
    el.btnCheckTwin.disabled = true;
    el.btnCheckTwin.textContent = "...";

    try {
      const res = await fetch("/api/verify-twin", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          twin_question: a.twin_question,
          expected_answer: a.twin_answer,
          student_answer: userAns,
          expected_concept: a.expected_concept,
          attempt_number: state.twinAttempts,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Could not check answer");

      el.twinFeedback.classList.remove("hidden", "text-emeraldink", "text-redink", "text-taupe");
      if (data.is_correct) {
        state.twinNeedsPractice = false;
        el.twinFeedback.classList.add("text-emeraldink");
        el.twinFeedback.textContent = data.feedback;
        el.btnDownloadCard.disabled = false;
        el.btnDownloadCard.classList.remove("opacity-40", "cursor-not-allowed");
        el.btnDownloadCard.title = "";
        if (state.stepRevealed) {
          state.isFixed = true;
          el.masteryKicker.textContent = "Rule Confirmed ✓ · Concept Mastered";
          el.masteryStatusPill.textContent = "SOLVED";
          positionErrorOval(a.error_bbox, true);
        }
      } else if (state.twinAttempts >= 2) {
        // Attempt 2+ wrong: show expected answer & unlock Study Card marked for review
        state.twinNeedsPractice = true;
        el.twinFeedback.classList.add("text-redink");
        el.twinFeedback.textContent = data.feedback;
        el.btnDownloadCard.disabled = false;
        el.btnDownloadCard.classList.remove("opacity-40", "cursor-not-allowed");
        el.btnDownloadCard.title = "";
      } else {
        // Attempt 1 wrong: nudge without spoiling twin_answer
        el.twinFeedback.classList.add("text-redink");
        el.twinFeedback.textContent = data.feedback;
      }
    } catch (err) {
      showAlert(err.message);
    } finally {
      el.btnCheckTwin.disabled = false;
      el.btnCheckTwin.textContent = "Verify";
    }
  }

  function downloadStudyCard() {
    const a = state.analysis;
    if (!a) return;

    const canvas = document.createElement("canvas");
    canvas.width = 920;
    canvas.height = 520;
    const ctx = canvas.getContext("2d");

    // Swiss Warm Beige background + White inner card
    ctx.fillStyle = "#F5F1E8";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(28, 28, canvas.width - 56, canvas.height - 56);
    ctx.strokeStyle = "#141414";
    ctx.lineWidth = 2;
    ctx.strokeRect(28, 28, canvas.width - 56, canvas.height - 56);

    // Header bar
    ctx.fillStyle = "#141414";
    ctx.font = "bold 24px Inter, sans-serif";
    ctx.fillText("RedInk Study Card", 56, 76);

    ctx.fillStyle = state.twinNeedsPractice ? "#B38B6D" : "#0F8A5F";
    ctx.font = "bold 14px monospace";
    const cardTag = state.twinNeedsPractice
      ? `REVIEWED (KEEP PRACTICING): ${a.misconception_tag.toUpperCase()}`
      : `FIXED: ${a.misconception_tag.toUpperCase()}`;
    ctx.fillText(cardTag, 56, 104);

    ctx.strokeStyle = "#D8D2C5";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(56, 122);
    ctx.lineTo(canvas.width - 56, 122);
    ctx.stroke();

    // Helper for wrapped text
    function drawWrapped(text, x, y, maxW, lineH, color, font) {
      ctx.fillStyle = color;
      ctx.font = font;
      const words = String(text || "").split(/\s+/);
      let line = "";
      let curY = y;
      for (const word of words) {
        const test = line ? `${line} ${word}` : word;
        if (ctx.measureText(test).width > maxW) {
          ctx.fillText(line, x, curY);
          line = word;
          curY += lineH;
        } else {
          line = test;
        }
      }
      if (line) ctx.fillText(line, x, curY);
      return curY;
    }

    ctx.fillStyle = "#737373";
    ctx.font = "bold 12px monospace";
    ctx.fillText("PROBLEM", 56, 152);
    let nextY = drawWrapped(a.problem_statement, 56, 176, 800, 24, "#141414", "17px Inter, sans-serif");

    // Broken step box
    nextY += 28;
    ctx.fillStyle = "rgba(200, 35, 44, 0.08)";
    ctx.fillRect(56, nextY, 390, 86);
    ctx.strokeStyle = "#C8232C";
    ctx.strokeRect(56, nextY, 390, 86);
    ctx.fillStyle = "#C8232C";
    ctx.font = "bold 12px monospace";
    ctx.fillText("WHERE IT BROKE", 72, nextY + 26);
    drawWrapped(a.broken_line_text || "—", 72, nextY + 54, 358, 22, "#C8232C", "bold 16px monospace");

    // Fixed step box
    ctx.fillStyle = "rgba(15, 138, 95, 0.08)";
    ctx.fillRect(474, nextY, 390, 86);
    ctx.strokeStyle = "#0F8A5F";
    ctx.strokeRect(474, nextY, 390, 86);
    ctx.fillStyle = "#0F8A5F";
    ctx.font = "bold 12px monospace";
    ctx.fillText("YOUR FIXED STEP", 490, nextY + 26);
    drawWrapped(state.fixedStepText || "Fixed", 490, nextY + 54, 358, 22, "#0F8A5F", "bold 16px monospace");

    // Key Rule / Twin Question Footer
    const footerY = nextY + 116;
    ctx.fillStyle = "#737373";
    ctx.font = "bold 12px monospace";
    ctx.fillText("KEY RULE TO REMEMBER", 56, footerY);
    drawWrapped(a.expected_concept, 56, footerY + 24, 800, 22, "#141414", "15px Inter, sans-serif");

    const link = document.createElement("a");
    link.download = "redink-study-card.png";
    link.href = canvas.toDataURL("image/png");
    link.click();
  }

  function setupSpeechRecognition() {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      el.btnMicFix.disabled = true;
      el.btnMicFix.classList.add("opacity-40", "cursor-not-allowed");
      el.btnMicFix.title = "Voice dictation is supported in Chrome / Edge";
      return;
    }

    const rec = new SpeechRec();
    rec.lang = "en-IN";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    state.recognition = rec;

    rec.onstart = () => {
      state.isListening = true;
      el.micStatus.textContent = "Listening... speak your math step";
      el.btnMicFix.classList.add("bg-redink/10", "border-redink");
    };

    rec.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      // Convert common spoken math phrases cleanly
      const cleaned = transcript
        .replace(/\bwhole\s+squared?\b/gi, ")^2")
        .replace(/\bsquared?\b/gi, "^2")
        .replace(/\bcubed\b/gi, "^3")
        .replace(/\bsquare root of\b|\broot\b/gi, "sqrt ")
        .replace(/\bequal to\b|\bequals\b|\bis\b/gi, "=")
        .replace(/\bplus\b/gi, "+")
        .replace(/\bminus\b/gi, "-")
        .replace(/\bmultiplied by\b|\btimes\b|\binto\b/gi, "*")
        .replace(/\bdivided by\b|\bover\b/gi, "/")
        .replace(/\bdegrees?\b/gi, "°")
        .replace(/\s+/g, " ")
        .trim();
      el.fixInput.value = cleaned;
      el.micStatus.textContent = `Heard: "${transcript}" — edit if needed, then click Check My Step`;
    };

    rec.onerror = (event) => {
      el.micStatus.textContent = `Mic error: ${event.error}`;
    };

    rec.onend = () => {
      state.isListening = false;
      el.btnMicFix.classList.remove("bg-redink/10", "border-redink");
    };

    el.btnMicFix.addEventListener("click", () => {
      if (state.isListening) {
        rec.stop();
      } else {
        rec.start();
      }
    });
  }

  function goBackToSamples() {
    stopSpeech();
    hideAlert();
    closeCameraModal();
    el.workspace.classList.add("hidden");
    el.loadingState.classList.add("hidden");
    el.btnBackSamples.classList.add("hidden");
    el.emptyState.classList.remove("hidden");
  }

  function closeCameraModal() {
    if (state.cameraStream) {
      state.cameraStream.getTracks().forEach((t) => t.stop());
      state.cameraStream = null;
    }
    el.cameraVideo.srcObject = null;
    el.cameraModal.classList.add("hidden");
  }

  async function openCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      el.cameraUpload.click();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      state.cameraStream = stream;
      el.cameraVideo.srcObject = stream;
      el.cameraModal.classList.remove("hidden");
    } catch {
      el.cameraUpload.click();
    }
  }

  function captureCameraPhoto() {
    const video = el.cameraVideo;
    if (!video.videoWidth || !video.videoHeight) return;

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    closeCameraModal();

    canvas.toBlob(
      (blob) => {
        if (blob) analyzeFile(blob, "camera-attempt.jpg");
      },
      "image/jpeg",
      0.9
    );
  }

  // Event Wiring
  el.btnHome.addEventListener("click", goBackToSamples);
  el.btnBackSamples.addEventListener("click", goBackToSamples);
  el.btnRotateImage.addEventListener("click", async () => {
    const a = state.analysis;
    if (!a || !state.imageObjectUrl) return;
    const oldUrl = state.imageObjectUrl;
    const rotatedUrl = await rotateImageUrlCw(oldUrl, 90);
    if (rotatedUrl !== oldUrl) {
      state.imageObjectUrl = rotatedUrl;
      el.notebookImg.src = rotatedUrl;
      URL.revokeObjectURL(oldUrl);
    }
    if (a.error_bbox) a.error_bbox = rotateBboxCw(a.error_bbox, 90);
    if (a.final_answer_bbox) a.final_answer_bbox = rotateBboxCw(a.final_answer_bbox, 90);
    const activeBox = a.has_error ? a.error_bbox : a.final_answer_bbox;
    if (activeBox) positionErrorOval(activeBox, state.isFixed || state.stepRevealed || a.has_error === false);
  });
  el.btnTryAnother.addEventListener("click", goBackToSamples);
  el.btnCamera.addEventListener("click", openCamera);
  el.btnRetakeCamera.addEventListener("click", openCamera);
  el.btnRetakeUpload.addEventListener("click", () => el.fileUpload.click());
  el.btnCloseCamera.addEventListener("click", closeCameraModal);
  el.btnCapturePhoto.addEventListener("click", captureCameraPhoto);
  el.btnCameraFallback.addEventListener("click", () => {
    closeCameraModal();
    el.cameraUpload.click();
  });
  el.cameraUpload.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) analyzeFile(file, file.name);
    e.target.value = "";
  });

  el.btnSampleTrig.addEventListener("click", () =>
    loadSample("/static/samples/sample1_trigonometry.png", "sample1_trigonometry.png")
  );
  el.btnSampleQuad.addEventListener("click", () =>
    loadSample("/static/samples/sample2_quadratics.png", "sample2_quadratics.png")
  );
  el.btnSampleAp.addEventListener("click", () =>
    loadSample("/static/samples/sample3_ap.png", "sample3_ap.png")
  );
  el.btnSampleCorrect.addEventListener("click", () =>
    loadSample("/static/samples/sample4_correct.png", "sample4_correct.png")
  );

  el.fileUpload.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) analyzeFile(file, file.name);
    e.target.value = "";
  });

  el.emptyDropzone.addEventListener("click", () => el.fileUpload.click());
  el.emptyDropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    el.emptyDropzone.classList.add("border-redink");
  });
  el.emptyDropzone.addEventListener("dragleave", () => {
    el.emptyDropzone.classList.remove("border-redink");
  });
  el.emptyDropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    el.emptyDropzone.classList.remove("border-redink");
    const file = e.dataTransfer?.files?.[0];
    if (file) analyzeFile(file, file.name);
  });

  el.btnDismissAlert.addEventListener("click", hideAlert);

  function setVisualOpen(open) {
    el.visualDrawerBody.classList.toggle("hidden", !open);
    el.visualChevron.classList.toggle("rotate-180", open);
    el.btnToggleVisualHeader.setAttribute("aria-expanded", String(open));
    el.btnToggleVisualLabel.textContent = open ? "Hide visual diagram" : "See why visually";
  }

  el.btnToggleTrace.addEventListener("click", () => {
    const isHidden = el.traceDrawerBody.classList.toggle("hidden");
    el.traceChevron.classList.toggle("rotate-180", !isHidden);
    el.btnToggleTrace.setAttribute("aria-expanded", String(!isHidden));
  });

  el.btnToggleVisual.addEventListener("click", () => {
    const willOpen = el.visualDrawerBody.classList.contains("hidden");
    setVisualOpen(willOpen);
  });

  el.btnToggleVisualHeader.addEventListener("click", () => {
    const willOpen = el.visualDrawerBody.classList.contains("hidden");
    setVisualOpen(willOpen);
  });

  el.btnEscalate.addEventListener("click", () => {
    if (state.nudgeLevel < 3) {
      state.nudgeLevel += 1;
      state.maxUnlockedLevel = Math.max(state.maxUnlockedLevel, state.nudgeLevel);
      state.justUnlockedTier = state.nudgeLevel;
      setVisualOpen(true);
      renderNudge();
      maybeShowUnblock();

      // Smoothly scroll & flash soft amber highlight around newly revealed hint
      el.nudgeBox.classList.remove("hint-amber-flash");
      void el.nudgeBox.offsetWidth;
      el.nudgeBox.classList.add("hint-amber-flash");
      el.nudgeBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  });

  // Allow clicking any already-unlocked hint tab
  [el.tierPill1, el.tierPill2, el.tierPill3].forEach((pill, index) => {
    pill.addEventListener("click", () => {
      const targetTier = index + 1;
      if (targetTier <= state.maxUnlockedLevel) {
        state.nudgeLevel = targetTier;
        renderNudge();
      }
    });
  });

  // Quick-Tap Math Symbol Pills insert at cursor position (supports both fix-input & twin-input)
  document.querySelectorAll(".math-sym-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sym = btn.getAttribute("data-symbol") || "";
      const targetId = btn.getAttribute("data-target") || "fix-input";
      const input = document.getElementById(targetId);
      if (!input || input.disabled) return;
      const start = input.selectionStart ?? input.value.length;
      const end = input.selectionEnd ?? input.value.length;
      input.value = input.value.slice(0, start) + sym + input.value.slice(end);
      input.focus();
      input.setSelectionRange(start + sym.length, start + sym.length);
    });
  });

  el.btnToggleDoubt.addEventListener("click", () => {
    const isHidden = el.doubtDrawer.classList.toggle("hidden");
    el.btnToggleDoubt.setAttribute("aria-expanded", String(!isHidden));
    el.btnToggleDoubtLabel.textContent = isHidden ? "Ask a doubt" : "Hide doubt chat";
    if (!isHidden) el.doubtInput.focus();
  });

  el.doubtForm.addEventListener("submit", handleDoubtSubmit);
  el.btnRevealStep.addEventListener("click", handleRevealStep);

  el.btnSpeakNudge.addEventListener("click", () => {
    speakText(el.nudgeText.textContent);
  });

  el.fixForm.addEventListener("submit", handleFixSubmit);
  el.btnCheckTwin.addEventListener("click", checkTwinAnswer);
  el.twinInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      checkTwinAnswer();
    }
  });
  el.btnDownloadCard.addEventListener("click", downloadStudyCard);

  setupSpeechRecognition();
})();
