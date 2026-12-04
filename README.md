# AlgoAura — VYOM AI

**VYOM AI** (*Think. Create. Achieve.*) is an adaptive AI learning assistant featuring a Split-Screen OCR Handwritten Note Vault, Interactive Prerequisite Knowledge Graph, Adaptive Quiz & Feynman Arena, and Forgetting-Curve Revision Radar.

## Quick Start (Run Whole Website)

### 1. Environment Setup
```powershell
Copy-Item .env.example .env
Copy-Item .env.example frontend\.env.local
```
Optional: add `GEMINI_API_KEY=...` to `.env` to enable Gemini LLM quiz/graph/OCR Vision features (everything runs deterministically offline when unset).

### 2. Backend Setup (Python + FastAPI + SQLite)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-member1.txt -r requirements-member2.txt
python -m backend.db.database
python -m backend.db.seed
uvicorn ai_engine.main:app --reload --port 8000
```
> **Note:** For local handwritten image OCR without `GEMINI_API_KEY`, install [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) (Windows) or `brew install tesseract` (macOS).

### 3. Frontend Setup (Next.js)
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:3000** in your browser. Use **Continue with Demo Mode** (or register/sign in) and click **Load Sample Workspace** in the header.

---

## Member 4 setup (Vyom AI)

Everything below is owned by **Member 4 (Integration, Data & Pitch)** for **Vyom AI** (demo student: **Alex**).

### 1. Environment Variables
Copy `.env.example` to `.env` (and/or `frontend/.env.local` for Next.js):

**PowerShell:**
```powershell
Copy-Item .env.example .env
```

**Command Prompt (`cmd.exe`):**
```bat
copy .env.example .env
```

Key variables:
- `VYOM_DB_PATH` — Optional path to the SQLite database file (defaults to `backend/db/vyom_ai.db`).
- `VYOM_CHROMA_DIR` — Set to `./chroma_data` to persist ChromaDB vectors across restarts (defaults to in-memory when unset).
- `VYOM_AUTH_SECRET` — Secret used for consistent JWT/HMAC auth tokens across restarts.
- `NEXT_PUBLIC_API_BASE_URL` / `NEXT_PUBLIC_API_URL` — FastAPI backend URL (defaults to `http://localhost:8000`).
- `NEXT_PUBLIC_USE_MOCKS` — Set to `true` to serve mock JSON from `frontend/src/mocks/*.json` without calling the backend (requests also auto-fallback to mocks if the backend is offline).

### 2. Initialize & Seed SQLite (Windows)
From the repository root (`AlgoAura`), using Python's built-in `sqlite3` (no extra dependencies required):

**PowerShell / Command Prompt:**
```powershell
python -m backend.db.database
python -m backend.db.seed
```

This creates `backend/db/vyom_ai.db` (ignored by Git) and seeds:
- Demo user `Alex` (`alex@vyom.ai`, `usr_alex_demo`)
- `ws-alex-stem` (`stem` mode — ML Backpropagation & Gradient Descent, 10-node DAG)
- `ws-alex-ielts` (`ielts` mode — IDP | IELTS Academic Writing Task 2, 9-node DAG)

### 3. Shared FastAPI Integration (`ai_engine/`)
`ai_engine/main.py` registers `sample_router` (`POST /api/workspace/sample/load`, `GET/PUT /api/workspace/{id}/mode`), `ai_engine/auth.py` persists users in SQLite `users`, and `ai_engine/concept_graph.py` persists concept DAGs and mastery state in SQLite `concepts`, `concept_details`, and `concept_edges`.

### 4. Frontend Integration (`frontend/src/`)
1. `frontend/src/app/layout.tsx` wraps the app in `<WorkspaceProvider>` (`frontend/src/context/WorkspaceContext.tsx`).
2. `frontend/src/lib/brand.ts` exports `APP_NAME = "Vyom AI"`, `APP_TAGLINE`, and `DEMO_STUDENT_NAME`.
3. `frontend/src/lib/api.ts` exports the typed `vyomApi` client for all 5 locked endpoints + sample workspace controls (with `workspaceClient.ts` and `types/vyom.ts` preserved for Member 3's existing flows).
4. `frontend/src/components/shell/AppShell.tsx` and `frontend/src/app/page.tsx` wire `<ModeToggle />`, `<WorkspaceSwitcher />`, and `<LoadSampleButton />` into the header.
