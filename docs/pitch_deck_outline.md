# Vyom AI — 6-Slide Pitch Deck Outline

> **Event:** NXTFRONTIER AI Buildathon (CSI PCE x IDP | IELTS)  
> **Team:** AlgoAura (4-Member Team)  
> **Project Name:** Vyom AI

---

## Slide 1: Vyom AI

**Subtitle:** Prerequisite-Aware, Multi-Agent RAG & Multimodal OCR Adaptive Learning Assistant

### Bullets
- **The Silo Problem:** Students study from textbook PDFs, lecture slides, and messy handwritten notebooks in disconnected silos.
- **Hidden Root Gaps:** Generic AI study tools treat notes as flat text—they never detect when a student fails *Backpropagation* because their *Chain Rule* foundation is weak.
- **Silent Note Errors:** Students revise from handwritten notes containing formula sign errors or omitted syllabus topics without realizing it until exam day.
- **Demo Persona:** Meet **Alex**, preparing for both university ML exams and **IDP | IELTS** Writing Task 2.

### Speaker Notes
"Every student here has revised from handwritten notes the night before an exam—confident, until a single missing prerequisite derails the entire problem. Generic 'Upload PDF and Chat' AI wrappers only repeat the same slide when you get an answer wrong. That is why we built **Vyom AI**: a prerequisite-aware diagnostic tutor that reads your textbooks, slides, and real handwritten notes together, finds what you missed or wrote wrong, and traces every mistake back to its root cause."

---

## Slide 2: Solution & Positioning — Diagnostic Engine, Not a PDF Wrapper

### Bullets
- **Handwritten Note Auditor:** Diffs uploaded handwritten note photos against authoritative textbook PDFs and lecture slides via RAG, surfacing **Missing Concepts** and **Contradictions** with exact page/slide citations.
- **Root-Cause Prerequisite Backtracking:** Builds a Directed Acyclic Graph (DAG) of concepts; when a student fails a dependent concept, **Vyom AI** walks upstream to test and repair the blocking prerequisite.
- **Feynman "Teach-the-AI" Mode:** Supports voice (`SpeechRecognition`) and text explanations so students prove conceptual understanding—not lucky MCQ guessing.
- **Zero-Ops Reliability:** Embedded SQLite + NetworkX + local ChromaDB with a 1-click **Load Sample Workspace** safety net.

### Speaker Notes
"Most hackathon study assistants stop at vector search plus an MCQ generator. **Vyom AI** is a **Concept-Graph-Driven Multi-Agent Diagnostic Engine**. First, our Handwritten Note Auditor cross-checks your handwritten equations against your professor's slides. Second, instead of drilling you harder on a topic you cannot grasp yet, our Diagnostic Agent walks backward along the prerequisite graph to fix the real blocker."

---

## Slide 3: System Architecture (Multimodal OCR + RAG + LangGraph)

### Bullets
- **1. Multimodal Ingestion & 2-Stage OCR:** `PyMuPDF` (PDF textbooks), `python-pptx` (slides), and Pillow/OpenCV + Gemini Vision cleanup (handwritten notes & equations) tagged with `source_type`, `page`, and `concept_id`.
- **2. Dual Knowledge Store:** **ChromaDB** for grounded citation retrieval + **NetworkX** DAG + **SQLite** (`workspaces`, `materials`, `concepts`, `concept_edges`, `attempts`) for persistent mastery tracking.
- **3. LangGraph 4-Agent Loop:** Graph Builder → Adaptive Quiz Agent (Easy/Med/Hard, MCQ + Feynman) → Diagnostic Agent (Mistake Taxonomy: *Missing Prerequisite*, *Conceptual Misconception*, *Careless Slip*) → Remediation Tutor.
- **4. Interactive Next.js Dashboard:** Split-screen OCR & Note Auditor, React Flow Red/Amber/Green heatmap, Feynman voice arena, and live **Agent Reasoning Trace**.

### Speaker Notes
"Under the hood, **Vyom AI** runs a clean 4-layer pipeline. Layer 1 ingests PDFs, PowerPoints, and messy handwritten photos into structured chunks. Layer 2 pairs ChromaDB semantic retrieval with a NetworkX prerequisite DAG persisted in SQLite. Layer 3 orchestrates four specialized LangGraph agents that classify *why* a student missed a question and decide whether to backtrack, give a counter-example, or advance difficulty. Layer 4 streams that reasoning live into our Next.js + React Flow dashboard."

---

## Slide 4: Live Demo Highlights (The 4 "Wow" Moments)

### Bullets
- **1. Split-Screen Note Auditor:** Upload Alex's handwritten Backpropagation photo → **Vyom AI** instantly highlights `+ lr * dL/dw` contradicting Slide 12 (`- lr * dL/dw`) and flags omitted *Learning Rate Scheduling* (Textbook p. 44).
- **2. Interactive Red/Amber/Green Knowledge Graph:** Clicking the Red *Backpropagation* node animates the upstream chain through *Chain Rule* and *Derivatives* with side-by-side citations.
- **3. Live Agent Backtracking + Feynman Voice:** Answering *Backpropagation* incorrectly triggers the **Agent Reasoning Trace**: `missing_prerequisite -> backtracking to Chain Rule -> Medium Feynman probe`.
- **4. Forgetting-Curve Revision Radar:** Generates a prioritized 15-minute daily rescue plan ordered by mastery decay and unlocked downstream topics.

### Speaker Notes
"In our live demo, you will watch four moments happen end-to-end. First, we upload a real photo of handwritten notes—Vyom AI catches an intentional sign error and a missing section in seconds. Next, we fail a hard Backpropagation question on purpose and watch the live Agent Trace step back to Chain Rule, remediate with exact textbook citations, and flip the node toward Green once repaired."

---

## Slide 5: Impact & IDP | IELTS Sponsor Alignment

### Bullets
- **Dual-Mode Architecture (`Academic / STEM` ↔ `IELTS Prep`):** A single preset toggle on the workspace switches the entire diagnostic graph, Note Auditor, and Revision Radar from university STEM to **IDP | IELTS** preparation.
- **Official IELTS Band Criteria Mapping:** Maps writing and speaking gaps directly to **Coherence & Cohesion**, **Lexical Resource**, **Grammatical Range & Accuracy**, and **Task Response**.
- **Handwritten Essay Auditing:** Flags mechanical overuse of linkers (*"Moreover..."*) and missing concession paragraphs directly from photographed handwritten IELTS practice essays.
- **Measurable Learner Impact:** Replaces passive re-reading with targeted 15-minute prerequisite rescue sessions usable offline-first on low-bandwidth campus Wi-Fi.

### Speaker Notes
"Because we are building alongside **IDP | IELTS**, we designed **Vyom AI** with a native **Academic/STEM ↔ IELTS Prep** toggle. With one click, the exact same prerequisite engine maps a student's handwritten IELTS Writing Task 2 draft against IDP Band Descriptors—pinpointing whether a Band 5.5 essay is blocked by repetitive cohesive devices, missing topic sentences, or Task Response gaps."

---

## Slide 6: Roadmap & Team AlgoAura

### Bullets
- **Built in 24 Hours by 4 Specialists:**
  - *Member 1:* FastAPI, ChromaDB, NetworkX DAG, LangGraph 3-Agent adaptive loop.
  - *Member 2:* Multimodal PDF/PPTX/Image ingestion, 2-stage handwritten OCR, Note Auditor.
  - *Member 3:* Next.js 3-tab dashboard, React Flow heatmap, Feynman voice UI, Agent Trace drawer.
  - *Member 4:* SQLite persistence, typed API client + mock safety net, STEM/IELTS toggle, Demo & Pitch.
- **Next 30 Days:** Institutional LMS/Canvas PDF sync, spaced-repetition push reminders, and spoken IELTS Speaking Part 2 fluency scoring via Whisper/Web Speech.
- **Vision:** Every learner gets a diagnostic co-pilot that knows not just *what* they got wrong, but *which earlier idea* caused it.

### Speaker Notes
"Our 4-person AlgoAura team shipped the full **Vyom AI** stack—from multimodal OCR and LangGraph backtracking to SQLite persistence and our dual STEM/IELTS mode—inside 24 hours. Next, we will extend voice Feynman grading to live IELTS Speaking mock interviews and LMS course exports. Thank you—we are ready for your questions and live demo!"
