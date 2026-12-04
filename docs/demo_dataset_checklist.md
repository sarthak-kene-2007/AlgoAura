# Vyom AI — Demo Dataset Curation Checklist

> **Demo Persona:** Alex (single demo student profile, no login required)  
> **Primary Subject (`stem`):** ML Backpropagation & Gradient Descent  
> **Secondary Preset (`ielts`):** IDP | IELTS Academic Writing Task 2

---

## 1. Authoritative Source Files (STEM)
- [ ] **Textbook PDF (`deep_learning_ch4_backprop.pdf`)** — 4–8 clean pages covering:
  - **p. 6:** Scalar Derivatives
  - **p. 11:** Chain Rule (`dL/dW1 = (dL/da1) * (da1/dz1) * (dz1/dW1)`)
  - **p. 12:** Backpropagation across hidden layers
  - **p. 14:** Partial Derivatives & Gradient Vector
  - **p. 18:** Gradient Descent update rule (`w_new = w_old - lr * dL/dw`)
  - **p. 31–38:** Vanishing Gradients & Xavier/He Weight Initialization
  - **p. 44:** Learning Rate Scheduling (step decay & cosine annealing)
- [ ] **Lecture Slides (`lecture05_gradient_descent.pptx`)** — 8–12 slides covering:
  - **Slide 3:** MSE & Cross-Entropy Loss Functions
  - **Slide 5:** Gradient Vector geometry
  - **Slide 12:** Explicit Gradient Descent equation (`theta_new = theta_old - eta * grad(L)`) highlighting why `+ eta * grad(L)` moves *uphill* (gradient ascent)
- [ ] **Typed Summary (`alex_typed_summary.txt`)** — short 1-paragraph summary of MSE & Cross-Entropy loss functions.

## 2. Two Real Handwritten Note Photos (STEM — Must Be Legible on Phone Camera)
Write on plain white unlined paper with a dark pen, photograph in bright even lighting (avoid shadows):

- [ ] **Photo 1 (`alex_handwritten_backprop_notes.jpg` — Intentional Error + Omission):**
  - Include a neat header: `Backpropagation & Gradient Descent — Alex`
  - Include a valid Chain Rule note: `Chain rule: multiply local derivatives dL/da * da/dz * dz/dw`
  - **Intentional Error #1 (Contradiction):** Clearly write `Update rule: w_new = w_old + lr * (dL/dw)` (wrong `+` sign instead of `-`).
  - **Intentional Omission #1 (Missing Concept):** Stop after Gradient Descent and **completely omit** *Learning Rate Scheduling* (even though it is covered on Textbook p. 44).
- [ ] **Photo 2 (`alex_handwritten_vanishing_grad.jpg` — Backup / Secondary Upload):**
  - Include brief notes on Sigmoid saturation and Vanishing Gradients, plus a partial diagram of a 2-layer network (`x -> z1 -> a1 -> L`).
  - Keep a clean copy on Desktop so the Driver can drag-and-drop on stage in 2 seconds.

## 3. Expected Handwritten Note Auditor Output (Verified Against `frontend/src/mocks/upload.json`)
When `alex_handwritten_backprop_notes.jpg` is uploaded to **Vyom AI**, confirm the Note Auditor produces:
- [ ] **Extracted Preview:** Accurately transcribes `w_new = w_old + lr * (dL/dw)` and the Chain Rule line.
- [ ] **1 Contradiction Flagged:**
  - Concept: `Gradient Descent` (`c-gradient-descent`)
  - Student Claim: `w_new = w_old + lr * (dL/dw)`
  - Authoritative Citation: `lecture05_gradient_descent.pptx — Slide 12; deep_learning_ch4_backprop.pdf — p. 18`
- [ ] **1 Missing Concept Flagged:**
  - Concept: `Learning Rate Scheduling` (`c-lr-scheduling`)
  - Authoritative Citation: `deep_learning_ch4_backprop.pdf — Textbook p. 44`

## 4. IELTS Prep Demo Dataset (`ielts` Preset)
- [ ] **IDP Descriptor PDF (`idp_ielts_band_descriptors.pdf`)** — official public IDP | IELTS Writing Task 2 Band Descriptors highlighting `Coherence & Cohesion`, `Lexical Resource`, `Grammatical Range & Accuracy`, and `Task Response`.
- [ ] **Essay Blueprint Slides (`ielts_task2_essay_blueprint.pptx`)** — Slide 3 (Thesis Clarity) and Slide 6 (Paragraph Topic Sentences).
- [ ] **Handwritten Essay Photo (`alex_handwritten_essay_draft.jpg`)**:
  - Intentionally start 2 consecutive sentences with `"Moreover,"` (triggers **Coherence & Cohesion** contradiction).
  - Intentionally omit a concession/counter-argument paragraph (triggers **Task Response** missing concept).

## 5. Pre-Stage Final Smoke Check
- [ ] Run `python -m backend.db.seed` and confirm SQLite seeds both `ws-alex-stem` (10 concepts) and `ws-alex-ielts` (9 concepts).
- [ ] Test **Load Sample Workspace** button with backend ON and with backend OFF (verifying seamless mock fallback).
