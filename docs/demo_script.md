# Vyom AI — 3-Minute Live Demo Script

- **Total Duration:** 3:00 (strict timer — rehearse 4 times before judging)
- **Roles:**
  - **Driver:** Operates laptop/browser (`http://localhost:3000`), clicks tabs, uploads photo, triggers voice/text answer.
  - **Narrator:** Faces judges, tells the story, calls out what appears on screen without rushing.
- **Pre-Demo Safety Check (30 sec before judges arrive):**
  - Open **Vyom AI** dashboard on `Academic / STEM` mode.
  - Have `alex_handwritten_backprop_notes.jpg` ready on Desktop for drag-and-drop.
  - Verify backend is up; if Wi-Fi or LLM API latency spikes, click **Load Sample Workspace** (automatically falls back to local mocks cleanly).

---

## Segment 1 (0:00–0:30) — The Hook

| Role | Action / Script |
| :--- | :--- |
| **Driver** | Show the **Vyom AI** dashboard header with **Alex**'s workspace and the 3 tabs (`Vault`, `Graph`, `Quiz`). Keep cursor steady on the Vault upload panel. |
| **Narrator** | *"Students today study textbook PDFs, lecture slides, and handwritten notebooks in completely separate silos. When they miss an advanced question, generic AI chatbots just repeat the same slide—never noticing that the real problem is a missing prerequisite or a mistake inside their own handwritten notes. Meet **Vyom AI**: a prerequisite-aware, multi-agent diagnostic tutor built by Team AlgoAura."* |

---

## Segment 2 (0:30–1:15) — Live OCR + Handwritten Note Auditor

| Role | Action / Script |
| :--- | :--- |
| **Driver** | In the **Vault** tab, upload `alex_handwritten_backprop_notes.jpg` alongside the preloaded `deep_learning_ch4_backprop.pdf` and `lecture05_gradient_descent.pptx`. Open the **Split-Screen OCR & Note Auditor** view. |
| **Narrator** | *"Here is Alex's ML workspace. On the left is a real photo of Alex's handwritten Backpropagation notes; on the right is **Vyom AI**'s cleaned OCR extraction and **Note Gap Report**."* |
| **Driver** | Hover/highlight the red **Contradiction** badge and amber **Missing Concept** badge. |
| **Narrator** | *"In seconds, our RAG Note Auditor flags two things Alex would never catch alone: first, a **Contradiction**—Alex wrote `w + lr * dL/dw`, which is gradient ascent, directly contradicting Lecture Slide 12's negative update. Second, a **Missing Concept**—Alex's notes skip **Learning Rate Scheduling** from Textbook page 44."* |

---

## Segment 3 (1:15–2:25) — Prerequisite Graph + Adaptive Quiz + Live Agent Trace

| Role | Action / Script |
| :--- | :--- |
| **Driver** | Switch to the **Graph** tab (React Flow Red/Amber/Green DAG). Click the Red **Backpropagation** node to animate the upstream chain (`Derivatives -> Chain Rule -> Backpropagation`). |
| **Narrator** | *"Switching to our interactive **Knowledge Graph**, Red means a Gap, Amber means Developing, and Green means Mastered. Clicking **Backpropagation** lights up its upstream prerequisites—showing **Chain Rule** is already weak."* |
| **Driver** | Click **Quiz** tab (or "Test Me on Backpropagation"). Select the **wrong** option (`summed layer errors`) on the Hard Backpropagation MCQ and click **Submit**. Point to the **Agent Reasoning Trace** panel. |
| **Narrator** | *"Watch what happens when Alex gets a Hard Backpropagation question wrong. Look at the **Agent Reasoning Trace**: our Diagnostic Agent classifies the error as a `missing_prerequisite`, walks backward along the graph edge to **Chain Rule**, pulls grounded citations from Textbook p. 11, and drops difficulty to a **Medium Feynman** prompt."* |
| **Driver** | On the follow-up **Chain Rule** Feynman prompt (either type or click mic for Web Speech), enter/speak: *"We multiply local derivatives because each layer's change scales the next layer's sensitivity all the way to the loss."* Submit and watch the node score increase toward Green/Amber. |
| **Narrator** | *"Once Alex explains **Chain Rule** in his own words, **Vyom AI** updates mastery in SQLite in real time and scales him back up toward Backpropagation."* |

---

## Segment 4 (2:25–3:00) — Revision Radar + STEM / IELTS Mode Toggle

| Role | Action / Script |
| :--- | :--- |
| **Driver** | Open the **Revision Plan / Radar** panel showing the prioritized 15-minute rescue plan (`Chain Rule` -> `Learning Rate Scheduling` -> `Backpropagation`). Then click the top **STEM / IELTS Mode Toggle** to switch from **Academic / STEM** to **IELTS Prep** (and click **Load Sample Workspace** if needed to populate IELTS graph). |
| **Narrator** | *"Before Alex logs off, the **Forgetting-Curve Revision Radar** builds a prioritized 15-minute rescue guide. And because this hackathon is partnered with **IDP | IELTS**, **Vyom AI** includes a 1-click **Academic / STEM ↔ IELTS Prep** toggle."* |
| **Driver** | Briefly show the **IELTS Prep** graph nodes (`Coherence & Cohesion`, `Lexical Resource`, `Grammatical Range & Accuracy`, `Task Response`). |
| **Narrator** | *"Now the exact same diagnostic graph maps a student's handwritten IELTS essay directly to official **IDP | IELTS** band criteria—catching repetitive linkers under **Coherence & Cohesion** and missing concessions under **Task Response**. That is **Vyom AI**—diagnostic learning that finds the root cause. Thank you!"* |
