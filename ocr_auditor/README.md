# Member 2 – OCR & Handwritten Note Auditor (`ocr_auditor`)

Isolated Python 3.12 package implementing **Member 2's** responsibilities for the **VYOM AI** project on branch `feature/member-2-ocr-auditor`:

- Unified file ingestion (`PDF`, `PPTX`, `TXT`, `Markdown`, and images)
- Handwritten image preprocessing & quality diagnostics (`Pillow` + `OpenCV`)
- 2-stage handwritten OCR (`Tesseract` + optional `Gemini Vision` fallback)
- Handwritten Note Auditor (missing concepts, contradictions, partially covered concepts with page citations)
- Forgetting-Curve Revision Radar & framework-agnostic adapters for `POST /api/workspace/{id}/upload` and `GET /api/workspace/{id}/revision-plan`

> **Team Boundary Note:** This package intentionally contains **zero** FastAPI app setup, ChromaDB, NetworkX, LangGraph, or SQLite code. Connections to Member 1 and Member 4 happen strictly through the `Protocol` interfaces in `interfaces.py`.

---

## 1. Module Structure

```text
ocr_auditor/
├── __init__.py                 # Public package exports
├── .env.example                # Optional GEMINI_API_KEY & GEMINI_MODEL template
├── schemas.py                  # Pydantic models for OCR, chunks, audits, and revision plans
├── interfaces.py               # Abstract Protocols for Member 1 & Member 4 integration
├── image_preprocess.py         # Pillow + OpenCV preprocessing and quality checks
├── ocr.py                      # Tesseract OCR + confidence scoring + Gemini Vision fallback
├── ingestion.py                # Unified PDF/PPTX/TXT/MD/Image ingestion & chunking
├── auditor.py                  # Handwritten Note Auditor with citation grounding
├── revision_radar.py           # Time-decay + prerequisite priority revision plan builder
├── workspace_service.py        # Orchestration handlers ready for FastAPI routes
├── README.md                   # This documentation
└── tests/
    ├── test_image_preprocess.py
    ├── test_ocr.py
    ├── test_ingestion.py
    ├── test_auditor.py
    └── test_revision_radar.py
```

---

## 2. How Each Pipeline Works

### A. Image Preprocessing (`image_preprocess.py`)
1. Decodes image bytes with `Pillow` and applies EXIF orientation correction (`ImageOps.exif_transpose`).
2. Caps oversized images (`max_dimension=2200`) and warns if resolution is very low (`< 400px`).
3. Converts to grayscale and computes **Laplacian blur score** (`is_blurry`) and **blankness** (`is_blank`) *before* thresholding.
4. Denoises (`fastNlMeansDenoising`), enhances contrast (`CLAHE`), deskews small tilt angles (`0.5°–15°`), and applies adaptive Gaussian thresholding.
5. Never silently drops blurry or blank images—always returns `PreprocessResult` with explanatory `warnings`.

### B. 2-Stage Handwritten OCR (`ocr.py`)
1. **Stage 1 (Local Tesseract):** Runs `pytesseract.image_to_data` + `image_to_string` on the preprocessed PNG to compute raw text and word-level mean confidence (`0–100`).
2. **Cleanup & Math Preservation:** Normalizes whitespace/artifacts and extracts inline/block LaTeX expressions (`$...$`, `$$...$$`).
3. **Stage 2 (Optional Gemini Vision Fallback):** If Stage 1 confidence is low (`< 65`), text is too short/noisy, or the image is blurry, `GeminiVisionOCRClient` (when `GEMINI_API_KEY` is set) transcribes handwriting and preserves formulas cautiously without inventing illegible words.
4. **Graceful Degradation:** When `GEMINI_API_KEY` is absent or an API error occurs, it falls back cleanly to Stage 1 Tesseract output with warnings. Blank images return `is_empty=True` with no fabricated text.

### C. Unified Ingestion (`ingestion.py`)
- **PDF (`.pdf`)** via `PyMuPDF`: extracts text page-by-page (`1`-based `page`). If a page has minimal selectable text (`< 25` chars), it renders the page as a PNG and routes it through the OCR pipeline.
- **PPTX (`.pptx`)** via `python-pptx`: extracts slide text, table text, and speaker notes slide-by-slide.
- **TXT / Markdown (`.txt`, `.md`)**: decodes safely (UTF-8 with `latin-1` fallback) and rejects binary payloads.
- **Images (`.jpg`, `.jpeg`, `.png`, `.webp`)**: routes through `preprocess_handwritten_image` + `run_handwritten_ocr`.
- **Chunking & Validation:** Splits page text into overlapping boundary-aware `IngestedChunk` objects preserving `workspace_id`, `source_type`, `filename`, `page`, and `chunk_index`. Raises descriptive `IngestionError` for empty, oversized (`> 25 MB`), unsupported, or corrupt files.

### D. Handwritten Note Auditor (`auditor.py`)
1. Queries Member 1's `ReferenceChunkRetriever` for `textbook`, `slides`, and `typed_notes` chunks matching the student's handwritten notes.
2. Reads optional workspace concepts (`ConceptListProvider`) and mode (`WorkspaceContextProvider`: `stem` vs. `ielts`).
3. If no reference material exists or notes are empty, **skips auditing and emits a clear warning** (never invents findings).
4. Otherwise runs `AuditLLMClient` (or `GeminiAuditLLMClient`) and grounds every `missing_concepts`, `contradictions`, and `partially_covered_concepts` entry against retrieved chunks so every citation has a verified `filename` and `page`.

### E. Revision Radar (`revision_radar.py`)
- Uses `MasteryStateProvider` (Member 1/4) and `ReferenceChunkRetriever` (Member 1).
- Applies exponential forgetting-curve decay ($R = M \cdot e^{-\lambda t}$, default 7-day half-life), detects weak/gap upstream prerequisites, ranks concepts by urgency, and builds citation-backed study guides (`StudyGuideLLMClient` or deterministic extractive summary when offline).

---

## 3. Connecting to Other Members' Services

Implement the lightweight `Protocol` classes from `ocr_auditor/interfaces.py` in the shared backend once Member 1 and Member 4 push their modules:

| Interface (`ocr_auditor/interfaces.py`) | Owner | Target Store / Service |
| :--- | :--- | :--- |
| `ChunkIndexWriter` | Member 1 | ChromaDB collection `.add()` / `.upsert()` |
| `ReferenceChunkRetriever` | Member 1 | ChromaDB collection `.query()` filtered by `workspace_id` & `source_type` |
| `ConceptGraphUpdater` | Member 1 | NetworkX Concept & Prerequisite Graph Extractor |
| `ConceptListProvider` | Member 1 / 4 | NetworkX graph nodes or SQLite `concepts` table |
| `MasteryStateProvider` | Member 1 / 4 | SQLite `concepts` + `attempts` + NetworkX `prerequisite_ids` |
| `WorkspaceContextProvider` | Member 4 | SQLite `workspaces` (`stem` vs. `ielts` mode) |
| `MaterialPersistenceProvider` | Member 4 | SQLite `materials` table |

### FastAPI Route Wiring Example (for Member 1's FastAPI App)

Once Member 1 sets up FastAPI, Member 2's router can call `handle_workspace_upload` and `handle_revision_plan` from `ocr_auditor/workspace_service.py`:

```python
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from ocr_auditor import IngestionError, SourceType, handle_revision_plan, handle_workspace_upload

router = APIRouter(prefix="/api/workspace", tags=["member2-ocr-auditor"])

@router.post("/{workspace_id}/upload")
async def upload_material(
    workspace_id: str,
    file: UploadFile = File(...),
    source_type: SourceType | None = Form(default=None),
):
    raw_bytes = await file.read()
    try:
        return handle_workspace_upload(
            workspace_id=workspace_id,
            file_bytes=raw_bytes,
            filename=file.filename or "upload",
            source_type=source_type,
            chunk_writer=member1_chroma_writer,
            graph_updater=member1_graph_updater,
            retriever=member1_chroma_retriever,
            concept_provider=member1_concept_provider,
            workspace_provider=member4_workspace_provider,
            material_persistence=member4_material_persistence,
        )
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

@router.get("/{workspace_id}/revision-plan")
def get_revision_plan(workspace_id: str):
    return handle_revision_plan(
        workspace_id=workspace_id,
        mastery_provider=member1_4_mastery_provider,
        retriever=member1_chroma_retriever,
        workspace_provider=member4_workspace_provider,
    )
```

---

## 4. Installation, Configuration & Test Commands

### System & Virtual Environment Setup
```bash
# 1. Install Python 3.12 and Tesseract OCR (macOS Homebrew)
brew install python@3.12 tesseract

# 2. Create and activate Python 3.12 virtual environment
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv
source .venv/bin/activate

# 3. Install Member 2 dependencies
pip install --upgrade pip
pip install -r requirements-member2.txt
```

### Optional Gemini Credentials
Copy `ocr_auditor/.env.example` to `.env` (git-ignored) and set `GEMINI_API_KEY`:
```bash
cp ocr_auditor/.env.example .env
```

### Run Unit Tests
```bash
.venv/bin/pytest ocr_auditor/tests -v
```

### Remaining Integration Dependencies
1. **Member 1:** Shared FastAPI app, ChromaDB `ChunkIndexWriter` / `ReferenceChunkRetriever`, and NetworkX `ConceptGraphUpdater` / `ConceptListProvider` adapters.
2. **Member 4:** SQLite persistence adapters for `MaterialPersistenceProvider`, `WorkspaceContextProvider`, and `MasteryStateProvider`.
3. **API Router Registration:** Wire `POST /api/workspace/{id}/upload` and `GET /api/workspace/{id}/revision-plan` into Member 1's FastAPI app once created.
