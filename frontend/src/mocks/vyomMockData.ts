import type {
  AgentReasoningEvent,
  KnowledgeGraphResponse,
  QuizQuestion,
  QuizSubmissionResponse,
  VaultNoteDocument,
} from "@/types/vyom";

/**
 * ISOLATED FRONTEND MOCK DATA (Member 3)
 * Used ONLY when backend APIs (/api/workspace/{id}/*) are unavailable.
 * Easy to swap out once Member 1, 2, and 4 backend routes are live.
 */

export const MOCK_WORKSPACE_ID = "demo-calculus-ml-01";

/**
 * Generates an inline SVG data URI simulating a realistic handwritten student notebook page
 * so the Vault image preview works cleanly offline with zero external image dependencies.
 */
function createHandwrittenNoteSvgDataUri(
  title: string,
  lines: string[],
  formula: string,
  pageLabel: string
): string {
  const escapedLines = lines
    .map(
      (line, idx) =>
        `<text x="58" y="${148 + idx * 36}" font-family="'Segoe Print', 'Comic Sans MS', cursive" font-size="17" fill="#1E2952">${line
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")}</text>`
    )
    .join("");

  const ruledLines = Array.from({ length: 14 }, (_, i) => {
    const y = 118 + i * 36;
    return `<line x1="24" y1="${y}" x2="576" y2="${y}" stroke="#DCE6F7" stroke-width="1"/>`;
  }).join("");

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="720" viewBox="0 0 600 720">
    <rect width="600" height="720" rx="14" fill="#FFFCF7"/>
    <line x1="48" y1="0" x2="48" y2="720" stroke="#F8B4B4" stroke-width="1.5"/>
    ${ruledLines}
    <text x="58" y="68" font-family="'Segoe Print', 'Comic Sans MS', cursive" font-size="22" font-weight="bold" fill="#5527C8">${title}</text>
    <text x="485" y="68" font-family="sans-serif" font-size="12" fill="#64748B">${pageLabel}</text>
    <path d="M58 80 Q 190 86 320 79" stroke="#FF781F" stroke-width="2.5" fill="none" stroke-linecap="round"/>
    ${escapedLines}
    <rect x="66" y="455" width="468" height="92" rx="10" fill="#F3EEFF" stroke="#813DE0" stroke-width="1.5" stroke-dasharray="6 4"/>
    <text x="86" y="492" font-family="'Segoe Print', 'Comic Sans MS', cursive" font-size="18" fill="#10152F">${formula
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")}</text>
    <text x="86" y="526" font-family="'Segoe Print', 'Comic Sans MS', cursive" font-size="14" fill="#EF5350">* Check sign of gradient step!</text>
    <path d="M405 602 C 445 570, 500 572, 526 615" stroke="#168BEA" stroke-width="2.2" fill="none"/>
    <circle cx="468" cy="586" r="4.5" fill="#FF781F"/>
    <text x="385" y="650" font-family="'Segoe Print', 'Comic Sans MS', cursive" font-size="13" fill="#168BEA">local min sketch</text>
  </svg>`;

  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export const MOCK_VAULT_NOTES: VaultNoteDocument[] = [
  {
    id: "note-gd-01",
    filename: "lecture4_gradient_descent_notes.jpg",
    title: "Gradient Descent & Chain Rule Notes",
    source_type: "handwritten_notes",
    page: 1,
    total_pages: 2,
    uploaded_at: "10 mins ago",
    image_url: createHandwrittenNoteSvgDataUri(
      "Lecture 4: Gradient Descent",
      [
        "Goal: Minimize loss L(theta) iteratively.",
        "Update rule moves along steepest ascent (?)",
        "theta_new = theta_old + alpha * grad L(theta)",
        "Chain rule links outer loss to inner weights:",
        "dL/dw = (dL/dy_hat) * (dy_hat/dz) * (dz/dw)",
        "If learning rate alpha is too large -> diverges!",
        "Convex functions have a single global min.",
      ],
      "theta_{t+1} = theta_t + alpha * nabla L(theta_t)",
      "Page 1 / 2"
    ),
    ocr_result: {
      raw_text:
        "Lecture 4: Gradient Descent\nGoal: Minimize loss L(theta) iteratively.\nUpdate rule moves along steepest ascent (?)\ntheta_new = theta_old + alpha * grad L(theta)\nChain rule links outer loss to inner weights:\ndL/dw = (dL/dy_hat) * (dy_hat/dz) * (dz/dw)\nIf learning rate alpha is too large -> diverges!",
      cleaned_text:
        "Lecture 4: Gradient Descent\n\nGoal: Minimize loss $L(\\theta)$ iteratively.\nUpdate rule noted: $\\theta_{t+1} = \\theta_t + \\alpha \\nabla L(\\theta_t)$.\n\nChain rule links outer loss to inner weights:\n$$\\frac{\\partial L}{\\partial w} = \\frac{\\partial L}{\\partial \\hat{y}} \\cdot \\frac{\\partial \\hat{y}}{\\partial z} \\cdot \\frac{\\partial z}{\\partial w}$$\n\nIf learning rate $\\alpha$ is too large, optimization diverges. Convex functions guarantee a single global minimum.",
      latex_expressions: [
        "\\theta_{t+1} = \\theta_t + \\alpha \\nabla L(\\theta_t)",
        "\\frac{\\partial L}{\\partial w} = \\frac{\\partial L}{\\partial \\hat{y}} \\cdot \\frac{\\partial \\hat{y}}{\\partial z} \\cdot \\frac{\\partial z}{\\partial w}",
      ],
      confidence_score: 88.4,
      engine_used: "hybrid",
      is_empty: false,
      warnings: [],
    },
    extracted_text:
      "Lecture 4: Gradient Descent\n\nGoal: Minimize loss $L(\\theta)$ iteratively.\nUpdate rule noted: $\\theta_{t+1} = \\theta_t + \\alpha \\nabla L(\\theta_t)$.\n\nChain rule links outer loss to inner weights:\n$$\\frac{\\partial L}{\\partial w} = \\frac{\\partial L}{\\partial \\hat{y}} \\cdot \\frac{\\partial \\hat{y}}{\\partial z} \\cdot \\frac{\\partial z}{\\partial w}$$\n\nIf learning rate $\\alpha$ is too large, optimization diverges. Convex functions guarantee a single global minimum.",
    audit_report: {
      workspace_id: MOCK_WORKSPACE_ID,
      summary:
        "Good grasp of the multivariable chain rule and learning rate divergence, but there is a sign contradiction in the gradient update step and missing coverage of vanishing gradients / Hessian curvature.",
      warnings: [],
      contradictions: [
        {
          concept: "Gradient Descent Update Sign",
          note_evidence:
            "theta_new = theta_old + alpha * grad L(theta) (moves along steepest ascent)",
          explanation:
            "To minimize loss L(theta), parameters must move in the opposite direction of the gradient (steepest descent), using subtraction: theta_{t+1} = theta_t - alpha * nabla L(theta_t).",
          severity: "high",
          textbook_citation: {
            source_type: "textbook",
            filename: "DeepLearning_Ch4_Optimization.pdf",
            page: 82,
            snippet:
              "Steepest descent updates parameters by subtracting alpha * grad L(theta), because the gradient points in the direction of greatest increase.",
          },
        },
      ],
      missing_concepts: [
        {
          concept: "Learning Rate Scheduling & Momentum",
          note_evidence: "Not mentioned in student handwritten notes.",
          severity: "medium",
          explanation:
            "Lecture slides also cover decaying learning rates and momentum terms to dampen oscillations in narrow ravines.",
          textbook_citation: {
            source_type: "slides",
            filename: "CS229_Week3_Optimization.pptx",
            page: 14,
            snippet:
              "Momentum accumulates an exponentially decaying moving average of past gradients to accelerate across flat regions.",
          },
        },
        {
          concept: "Saddle Points vs Local Minima",
          note_evidence: "Only convex global minimum is mentioned.",
          severity: "low",
          explanation:
            "In high-dimensional non-convex neural loss surfaces, zero-gradient points are much more likely to be saddle points than local minima.",
          textbook_citation: {
            source_type: "textbook",
            filename: "DeepLearning_Ch4_Optimization.pdf",
            page: 86,
            snippet:
              "In high dimensions, saddle points vastly outnumber true local minima where all Hessian eigenvalues are positive.",
          },
        },
      ],
      partially_covered_concepts: [
        {
          concept: "Convexity Conditions",
          note_evidence: "Convex functions have a single global min.",
          missing_details:
            "Missing formal second-order condition (positive semidefinite Hessian H >= 0).",
          explanation:
            "Add the Hessian criterion to distinguish strict convexity from general non-convex regions.",
          textbook_citation: {
            source_type: "textbook",
            filename: "DeepLearning_Ch4_Optimization.pdf",
            page: 84,
            snippet:
              "A twice-differentiable function is convex iff its Hessian matrix is positive semidefinite everywhere in its domain.",
          },
        },
      ],
      verified_concepts: [
        {
          concept: "Multivariable Chain Rule",
          note_evidence: "dL/dw = (dL/dy_hat) * (dy_hat/dz) * (dz/dw)",
          explanation:
            "Correctly decomposes composite loss gradients across computation graph layers.",
          textbook_citation: {
            source_type: "slides",
            filename: "CS229_Week3_Optimization.pptx",
            page: 9,
            snippet:
              "Backpropagation applies the chain rule recursively from output loss scalar back to each parameter tensor.",
          },
        },
        {
          concept: "Learning Rate Overshoot",
          note_evidence: "If learning rate alpha is too large -> diverges!",
          explanation:
            "Accurately captures step-size instability when alpha exceeds 2 / L_smooth.",
          textbook_citation: {
            source_type: "slides",
            filename: "CS229_Week3_Optimization.pptx",
            page: 11,
            snippet:
              "Step sizes larger than the curvature bound cause iterates to overshoot the valley and diverge.",
          },
        },
      ],
    },
    source_references: [
      {
        source_type: "textbook",
        filename: "DeepLearning_Ch4_Optimization.pdf",
        page: 82,
        snippet: "Gradient descent update rule and steepest descent derivation.",
      },
      {
        source_type: "slides",
        filename: "CS229_Week3_Optimization.pptx",
        page: 14,
        snippet: "Chain rule backpropagation, momentum, and learning-rate stability.",
      },
    ],
  },
  {
    id: "note-backprop-02",
    filename: "lecture5_backprop_jacobians.png",
    title: "Backpropagation & Vanishing Gradients",
    source_type: "handwritten_notes",
    page: 2,
    total_pages: 2,
    uploaded_at: "42 mins ago",
    image_url: createHandwrittenNoteSvgDataUri(
      "Lecture 5: Backprop & Activations",
      [
        "Forward pass caches activations z^(l), a^(l).",
        "Backward pass computes delta^(l) error signals.",
        "Sigmoid max derivative is 0.25 at z = 0.",
        "Multiplying many < 1 terms shrinks gradients!",
        "ReLU helps keep slope = 1 for z > 0.",
        "Bias gradient dL/db^(l) = delta^(l).",
      ],
      "delta^(l) = ((W^(l+1))^T * delta^(l+1)) * sigma'(z^(l))",
      "Page 2 / 2"
    ),
    ocr_result: {
      raw_text:
        "Lecture 5: Backprop & Activations\nForward pass caches activations z^(l), a^(l).\nBackward pass computes delta^(l) error signals.\nSigmoid max derivative is 0.25 at z = 0.\nMultiplying many < 1 terms shrinks gradients!\nReLU helps keep slope = 1 for z > 0.",
      cleaned_text:
        "Lecture 5: Backprop & Activations\n\nForward pass caches pre-activations $z^{(l)}$ and activations $a^{(l)}$.\nBackward pass propagates error signal:\n$$\\delta^{(l)} = \\left((W^{(l+1)})^T \\delta^{(l+1)}\\right) \\odot \\sigma'(z^{(l)})$$\n\nSigmoid maximum derivative is $0.25$ at $z = 0$, causing repeated products $< 1$ to shrink gradients across deep layers. ReLU preserves gradient slope $= 1$ for $z > 0$.",
      latex_expressions: [
        "\\delta^{(l)} = \\left((W^{(l+1)})^T \\delta^{(l+1)}\\right) \\odot \\sigma'(z^{(l)})",
      ],
      confidence_score: 93.1,
      engine_used: "hybrid",
      is_empty: false,
      warnings: [],
    },
    extracted_text:
      "Lecture 5: Backprop & Activations\n\nForward pass caches pre-activations $z^{(l)}$ and activations $a^{(l)}$.\nBackward pass propagates error signal:\n$$\\delta^{(l)} = \\left((W^{(l+1)})^T \\delta^{(l+1)}\\right) \\odot \\sigma'(z^{(l)})$$\n\nSigmoid maximum derivative is $0.25$ at $z = 0$, causing repeated products $< 1$ to shrink gradients across deep layers. ReLU preserves gradient slope $= 1$ for $z > 0$.",
    audit_report: {
      workspace_id: MOCK_WORKSPACE_ID,
      summary:
        "Strong conceptual summary of backpropagation error propagation and vanishing gradients; missing residual connections and dying ReLU edge case.",
      warnings: [],
      contradictions: [],
      missing_concepts: [
        {
          concept: "Dying ReLU & Residual Skip Connections",
          note_evidence: "Not mentioned in student handwritten notes.",
          severity: "medium",
          explanation:
            "Textbook highlights that large negative updates can trap ReLU units at 0 gradient, mitigated by LeakyReLU or ResNet skip connections.",
          textbook_citation: {
            source_type: "textbook",
            filename: "DeepLearning_Ch6_DeepFeedforward.pdf",
            page: 191,
            snippet:
              "Skip connections create an identity gradient highway that prevents vanishing gradients in very deep networks.",
          },
        },
      ],
      partially_covered_concepts: [],
      verified_concepts: [
        {
          concept: "Sigmoid Saturation Bound (0.25)",
          note_evidence: "Sigmoid max derivative is 0.25 at z = 0.",
          explanation:
            "Exact derivative peak verified against textbook calculus proof.",
          textbook_citation: {
            source_type: "textbook",
            filename: "DeepLearning_Ch6_DeepFeedforward.pdf",
            page: 185,
            snippet:
              "Since sigma'(z) = sigma(z)(1 - sigma(z)) <= 0.25, deep sigmoid stacks suffer exponential gradient attenuation.",
          },
        },
        {
          concept: "Layer Error Signal Recurrence",
          note_evidence: "delta^(l) = ((W^(l+1))^T * delta^(l+1)) * sigma'(z^(l))",
          explanation:
            "Matrix transpose and Hadamard product dimensions are accurately noted.",
          textbook_citation: {
            source_type: "slides",
            filename: "CS229_Week4_Backprop.pptx",
            page: 18,
            snippet:
              "Each layer multiplies the downstream error vector by W^T and gates it with local activation derivatives.",
          },
        },
      ],
    },
    source_references: [
      {
        source_type: "textbook",
        filename: "DeepLearning_Ch6_DeepFeedforward.pdf",
        page: 185,
        snippet: "Activation derivatives, gradient flow, and skip connections.",
      },
      {
        source_type: "slides",
        filename: "CS229_Week4_Backprop.pptx",
        page: 18,
        snippet: "Matrix backpropagation equations and activation caching.",
      },
    ],
  },
];

export const MOCK_KNOWLEDGE_GRAPH: KnowledgeGraphResponse = {
  workspace_id: MOCK_WORKSPACE_ID,
  nodes: [
    {
      id: "partial-derivatives",
      label: "Partial Derivatives",
      status: "mastered",
      mastery_score: 0.92,
      category: "Calculus Foundation",
      prerequisite_ids: [],
      learning_summary:
        "Measures the instantaneous rate of change of a scalar multivariable function with respect to one variable while holding others constant.",
      last_reviewed_at: "2026-12-03T18:20:00Z",
      source_references: [
        {
          source_type: "textbook",
          filename: "DeepLearning_Ch4_Optimization.pdf",
          page: 78,
          snippet:
            "Partial derivatives form the components of the gradient vector nabla f(x).",
        },
      ],
      position: { x: 80, y: 180 },
    },
    {
      id: "chain-rule",
      label: "Multivariable Chain Rule",
      status: "mastered",
      mastery_score: 0.86,
      category: "Calculus Foundation",
      prerequisite_ids: ["partial-derivatives"],
      learning_summary:
        "Computes derivatives of composite functions by multiplying Jacobians along every path in the computation graph.",
      last_reviewed_at: "2026-12-04T09:10:00Z",
      source_references: [
        {
          source_type: "slides",
          filename: "CS229_Week3_Optimization.pptx",
          page: 9,
          snippet:
            "Composite function differentiation allows modular layer-by-layer gradient propagation.",
        },
      ],
      position: { x: 350, y: 80 },
    },
    {
      id: "gradient-vector",
      label: "Gradient Vector & Direction",
      status: "developing",
      mastery_score: 0.58,
      category: "Optimization Core",
      prerequisite_ids: ["partial-derivatives"],
      learning_summary:
        "The gradient points in the direction of steepest ascent; therefore loss minimization requires stepping in the negative gradient direction (-nabla L).",
      last_reviewed_at: "2026-12-04T11:30:00Z",
      source_references: [
        {
          source_type: "textbook",
          filename: "DeepLearning_Ch4_Optimization.pdf",
          page: 81,
          snippet:
            "Directional derivative is maximized along nabla f and minimized along -nabla f.",
        },
      ],
      position: { x: 350, y: 270 },
    },
    {
      id: "gradient-descent",
      label: "Gradient Descent Update Rule",
      status: "gap",
      mastery_score: 0.31,
      category: "Optimization Core",
      prerequisite_ids: ["chain-rule", "gradient-vector"],
      learning_summary:
        "Flagged in Note Audit: handwritten notes used +alpha*grad(L) instead of -alpha*grad(L). Needs sign correction and step-size intuition.",
      last_reviewed_at: "2026-12-04T14:05:00Z",
      source_references: [
        {
          source_type: "textbook",
          filename: "DeepLearning_Ch4_Optimization.pdf",
          page: 82,
          snippet:
            "theta_{t+1} = theta_t - alpha * nabla L(theta_t) ensures monotonic descent for sufficiently small alpha.",
        },
      ],
      position: { x: 640, y: 180 },
    },
    {
      id: "backpropagation",
      label: "Backpropagation",
      status: "developing",
      mastery_score: 0.67,
      category: "Neural Networks",
      prerequisite_ids: ["chain-rule", "gradient-descent"],
      learning_summary:
        "Dynamic programming over computation graphs reusing upstream error signals delta^(l) to compute all parameter gradients in O(1) backward pass.",
      last_reviewed_at: "2026-12-04T12:00:00Z",
      source_references: [
        {
          source_type: "slides",
          filename: "CS229_Week4_Backprop.pptx",
          page: 18,
          snippet:
            "Caching forward activations enables linear-time gradient evaluation.",
        },
      ],
      position: { x: 930, y: 95 },
    },
    {
      id: "learning-rate-momentum",
      label: "Momentum & LR Scheduling",
      status: "gap",
      mastery_score: 0.24,
      category: "Optimization Core",
      prerequisite_ids: ["gradient-descent"],
      learning_summary:
        "Missing from uploaded lecture notes. Momentum smooths noisy stochastic updates and accelerates convergence across ill-conditioned valleys.",
      last_reviewed_at: null,
      source_references: [
        {
          source_type: "slides",
          filename: "CS229_Week3_Optimization.pptx",
          page: 14,
          snippet:
            "v_t = beta * v_{t-1} + (1 - beta) * nabla L(theta_t); theta_{t+1} = theta_t - alpha * v_t.",
        },
      ],
      position: { x: 930, y: 275 },
    },
  ],
  edges: [
    {
      id: "e-pd-cr",
      source: "partial-derivatives",
      target: "chain-rule",
      label: "enables",
    },
    {
      id: "e-pd-gv",
      source: "partial-derivatives",
      target: "gradient-vector",
      label: "forms",
    },
    {
      id: "e-cr-gd",
      source: "chain-rule",
      target: "gradient-descent",
      label: "computes",
    },
    {
      id: "e-gv-gd",
      source: "gradient-vector",
      target: "gradient-descent",
      label: "directs",
    },
    {
      id: "e-cr-bp",
      source: "chain-rule",
      target: "backpropagation",
      label: "scales",
    },
    {
      id: "e-gd-bp",
      source: "gradient-descent",
      target: "backpropagation",
      label: "updates",
    },
    {
      id: "e-gd-lr",
      source: "gradient-descent",
      target: "learning-rate-momentum",
      label: "stabilizes",
    },
  ],
};

export const MOCK_MCQ_QUESTIONS: QuizQuestion[] = [
  {
    question_id: "q-mcq-1",
    mode: "mcq",
    concept_id: "gradient-descent",
    concept_name: "Gradient Descent Update Rule",
    difficulty: "Medium",
    prompt:
      "You want to minimize a differentiable loss function L(θ). Given the current gradient ∇L(θ_t) and learning rate α > 0, which parameter update rule moves θ toward a minimum?",
    hint: "Recall which direction the gradient vector ∇L(θ) points on a surface.",
    options: [
      {
        id: "A",
        label: "A",
        text: "θ_{t+1} = θ_t + α · ∇L(θ_t)",
      },
      {
        id: "B",
        label: "B",
        text: "θ_{t+1} = θ_t − α · ∇L(θ_t)",
      },
      {
        id: "C",
        label: "C",
        text: "θ_{t+1} = θ_t − (1 / α) · ∇²L(θ_t)",
      },
      {
        id: "D",
        label: "D",
        text: "θ_{t+1} = α · θ_t − ∇L(θ_t)",
      },
    ],
    source_reference: {
      source_type: "textbook",
      filename: "DeepLearning_Ch4_Optimization.pdf",
      page: 82,
      snippet:
        "Gradient descent steps opposite to the gradient vector: θ_{t+1} = θ_t − α ∇L(θ_t).",
    },
  },
  {
    question_id: "q-mcq-2",
    mode: "mcq",
    concept_id: "backpropagation",
    concept_name: "Backpropagation",
    difficulty: "Hard",
    prompt:
      "In a deep sigmoid neural network, why do early layers often receive near-zero gradient updates during backpropagation?",
    hint: "Consider the maximum value of σ'(z) = σ(z)(1 − σ(z)).",
    options: [
      {
        id: "A",
        label: "A",
        text: "The sigmoid derivative is bounded above by 0.25, causing repeated chain-rule products to decay exponentially.",
      },
      {
        id: "B",
        label: "B",
        text: "Forward-pass activations are discarded before computing the output loss.",
      },
      {
        id: "C",
        label: "C",
        text: "ReLU units clamp negative weights to zero during matrix transpose.",
      },
      {
        id: "D",
        label: "D",
        text: "The learning rate α automatically halves at each hidden layer.",
      },
    ],
    source_reference: {
      source_type: "textbook",
      filename: "DeepLearning_Ch6_DeepFeedforward.pdf",
      page: 185,
      snippet:
        "Because σ'(z) ≤ 0.25 everywhere, multiplying gradients across L layers scales signals by ≤ (0.25)^L.",
    },
  },
];

export const MOCK_FEYNMAN_QUESTIONS: QuizQuestion[] = [
  {
    question_id: "q-feyn-1",
    mode: "feynman",
    concept_id: "gradient-descent",
    concept_name: "Gradient Descent & Directional Sign",
    difficulty: "Medium",
    prompt:
      "Explain in your own words (as if teaching a friend) why gradient descent subtracts α · ∇L(θ) instead of adding it, and what happens if α is chosen too large.",
    hint: "Include the geometric meaning of the gradient vector and step-size overshoot.",
    source_reference: {
      source_type: "textbook",
      filename: "DeepLearning_Ch4_Optimization.pdf",
      page: 82,
      snippet:
        "The gradient points uphill (steepest increase), so subtracting it steps downhill toward lower loss.",
    },
  },
  {
    question_id: "q-feyn-2",
    mode: "feynman",
    concept_id: "learning-rate-momentum",
    concept_name: "Momentum & LR Scheduling",
    difficulty: "Hard",
    prompt:
      "Teach the intuition behind adding Momentum to Gradient Descent when optimizing a narrow, elongated loss valley.",
    hint: "Think about oscillations across steep walls vs. steady progress along the valley floor.",
    source_reference: {
      source_type: "slides",
      filename: "CS229_Week3_Optimization.pptx",
      page: 14,
      snippet:
        "Momentum cancels high-frequency cross-valley oscillations while accumulating consistent downhill velocity.",
    },
  },
];

export const MOCK_INITIAL_TRACE: AgentReasoningEvent[] = [
  {
    id: "trace-init-1",
    step_number: 1,
    event_type: "missing_prerequisite_detected",
    title: "Prerequisite Gap Flagged",
    detail:
      "Vault Note Audit detected a sign contradiction in 'Gradient Descent Update Rule' (+α instead of −α).",
    status: "warning",
    timestamp: "17:28:10",
    concept_label: "Gradient Descent Update Rule",
  },
  {
    id: "trace-init-2",
    step_number: 2,
    event_type: "backtracking_initiated",
    title: "Backtracking Initiated",
    detail:
      "Diagnostic selector targeted 'Gradient Vector & Direction' and 'Gradient Descent Update Rule' at Medium difficulty.",
    status: "info",
    timestamp: "17:28:12",
    concept_label: "Gradient Vector & Direction",
  },
  {
    id: "trace-init-3",
    step_number: 3,
    event_type: "remediation_suggested",
    title: "Remediation Grounded",
    detail:
      "Linked DeepLearning_Ch4_Optimization.pdf (p. 82) for immediate post-attempt feedback.",
    status: "completed",
    timestamp: "17:28:14",
    concept_label: "DeepLearning_Ch4_Optimization.pdf",
  },
];

/**
 * Produces a realistic mock submission evaluation response strictly for offline UI demoing.
 * Does NOT perform real grading or AI diagnostics (which belong to Member 1).
 */
export function buildMockSubmissionResponse(
  question: QuizQuestion,
  answer: string
): QuizSubmissionResponse {
  const now = new Date().toTimeString().slice(0, 8);

  if (question.mode === "mcq") {
    const isCorrect =
      (question.question_id === "q-mcq-1" && answer === "B") ||
      (question.question_id === "q-mcq-2" && answer === "A");

    return {
      question_id: question.question_id,
      is_correct: isCorrect,
      score: isCorrect ? 100 : 25,
      feedback: isCorrect
        ? "Spot on! You identified the exact descent direction."
        : "Watch the sign of the gradient step — remember the audit note from Lecture 4.",
      explanation: isCorrect
        ? "Because ∇L(θ_t) points in the direction of steepest ascent, subtracting α·∇L(θ_t) moves parameters downhill to minimize L(θ)."
        : "Your selected option would either step uphill (+α·∇L) or alter the Hessian/scaling improperly. Minimizing L(θ) requires θ_{t+1} = θ_t − α·∇L(θ_t).",
      next_difficulty: isCorrect ? "Hard" : "Easy",
      updated_mastery_score: isCorrect ? 0.68 : 0.28,
      citation: question.source_reference ?? null,
      reasoning_trace: isCorrect
        ? [
            {
              id: `tr-${Date.now()}-1`,
              step_number: 1,
              event_type: "answer_evaluated",
              title: "Answer Evaluated",
              detail: `Option ${answer} matched verified ground truth for ${question.concept_name}.`,
              status: "success",
              timestamp: now,
              concept_label: question.concept_name,
            },
            {
              id: `tr-${Date.now()}-2`,
              step_number: 2,
              event_type: "difficulty_adjusted",
              title: "Difficulty Adjusted",
              detail:
                "Mastery confidence increased (+0.37). Promoted next diagnostic item to Hard.",
              status: "completed",
              timestamp: now,
              concept_label: "Hard",
            },
          ]
        : [
            {
              id: `tr-${Date.now()}-1`,
              step_number: 1,
              event_type: "answer_evaluated",
              title: "Answer Evaluated",
              detail: `Option ${answer} did not match optimal descent rule for ${question.concept_name}.`,
              status: "warning",
              timestamp: now,
              concept_label: question.concept_name,
            },
            {
              id: `tr-${Date.now()}-2`,
              step_number: 2,
              event_type: "mistake_classified",
              title: "Mistake Classified",
              detail:
                "Sign inversion / direction misconception consistent with handwritten note contradiction.",
              status: "warning",
              timestamp: now,
              concept_label: "Conceptual Sign Error",
            },
            {
              id: `tr-${Date.now()}-3`,
              step_number: 3,
              event_type: "missing_prerequisite_detected",
              title: "Missing Prerequisite Detected",
              detail:
                "Upstream node 'Gradient Vector & Direction' mastery is Developing (58%).",
              status: "warning",
              timestamp: now,
              concept_label: "Gradient Vector & Direction",
            },
            {
              id: `tr-${Date.now()}-4`,
              step_number: 4,
              event_type: "backtracking_initiated",
              title: "Backtracking Initiated",
              detail:
                "Graph router stepped back 1 hop to reinforce directional derivative intuition.",
              status: "info",
              timestamp: now,
              concept_label: "Backtrack: 1 hop",
            },
            {
              id: `tr-${Date.now()}-5`,
              step_number: 5,
              event_type: "remediation_suggested",
              title: "Remediation Suggested",
              detail:
                "Review DeepLearning_Ch4_Optimization.pdf (p. 81–82) & try Feynman teach-back.",
              status: "completed",
              timestamp: now,
              concept_label: "p. 81–82",
            },
            {
              id: `tr-${Date.now()}-6`,
              step_number: 6,
              event_type: "difficulty_adjusted",
              title: "Difficulty Adjusted",
              detail: "Stepped down to Easy scaffolded check for next turn.",
              status: "info",
              timestamp: now,
              concept_label: "Easy",
            },
          ],
    };
  }

  // Feynman mode mock feedback
  const trimmed = answer.trim();
  const hasDirection =
    /opposite|negative|downhill|subtract|minus|decrease/i.test(trimmed);
  const hasOvershoot = /overshoot|diverge|step|large|bounce|oscillat/i.test(
    trimmed
  );
  const score =
    trimmed.length < 20 ? 35 : hasDirection && hasOvershoot ? 92 : 68;

  return {
    question_id: question.question_id,
    is_correct: score >= 75,
    score,
    feedback:
      score >= 75
        ? "Clear Feynman explanation! You connected geometric intuition with step-size stability."
        : "Good start — tighten the explanation around why we subtract the gradient and how α controls stability.",
    explanation:
      "In a complete explanation, emphasize that ∇L(θ) points toward steepest increase (uphill), so stepping by −α∇L(θ) moves downhill, while an overly large α overshoots the valley floor and diverges.",
    next_difficulty: score >= 75 ? "Hard" : "Medium",
    updated_mastery_score: score >= 75 ? 0.84 : 0.52,
    citation: question.source_reference ?? null,
    feynman_strengths: [
      ...(hasDirection
        ? ["Clearly explained downhill / negative-gradient direction"]
        : []),
      ...(hasOvershoot
        ? ["Identified step-size divergence / overshoot risk"]
        : []),
      ...(trimmed.length >= 20
        ? ["Expressed mechanics in accessible, non-jargon language"]
        : []),
    ],
    feynman_gaps: [
      ...(!hasDirection
        ? ["Explicitly state that ∇L points uphill, so we subtract α·∇L"]
        : []),
      ...(!hasOvershoot
        ? ["Mention what happens when learning rate α exceeds valley curvature"]
        : []),
    ],
    reasoning_trace: [
      {
        id: `tr-${Date.now()}-1`,
        step_number: 1,
        event_type: "answer_evaluated",
        title: "Answer Evaluated",
        detail: `Feynman rubric scored explanation at ${score}/100 (${trimmed.split(/\s+/).length} words).`,
        status: score >= 75 ? "success" : "warning",
        timestamp: now,
        concept_label: question.concept_name,
      },
      {
        id: `tr-${Date.now()}-2`,
        step_number: 2,
        event_type:
          score >= 75 ? "remediation_suggested" : "mistake_classified",
        title:
          score >= 75 ? "Concept Reinforced" : "Missing Intuition Detected",
        detail:
          score >= 75
            ? "Student articulated gradient direction and step-size dynamics accurately."
            : "Detected partial explanation; missing explicit uphill/downhill or step-size link.",
        status: score >= 75 ? "completed" : "warning",
        timestamp: now,
        concept_label: question.concept_name,
      },
      {
        id: `tr-${Date.now()}-3`,
        step_number: 3,
        event_type: "difficulty_adjusted",
        title: "Difficulty Adjusted",
        detail:
          score >= 75
            ? "Concept promoted toward Mastered; next prompt set to Hard."
            : "Maintaining Medium difficulty with guided prompt.",
        status: "info",
        timestamp: now,
        concept_label: score >= 75 ? "Hard" : "Medium",
      },
    ],
  };
}
