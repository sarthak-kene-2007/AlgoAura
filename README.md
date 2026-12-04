# AlgoAura


## Member 4 setup (Vyom AI)

Everything below is owned by **Member 4 (Integration, Data & Pitch)** for **Vyom AI** (demo student: **Alex**).

### 1. Environment Variables
Copy `.env.example` to `.env` (or `.env.local` for Next.js):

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
- `NEXT_PUBLIC_API_URL` — FastAPI backend URL (defaults to `http://localhost:8000`).
- `NEXT_PUBLIC_USE_MOCKS` — Set to `true` to serve mock JSON from `frontend/mocks/*.json` without calling the backend (requests also auto-fallback to mocks if the backend is offline).

### 2. Initialize & Seed SQLite (Windows)
From the repository root (`AlgoAura`), using Python's built-in `sqlite3` (no extra dependencies required):

**PowerShell / Command Prompt:**
```powershell
python -m backend.db.database
python -m backend.db.seed
```

This creates `backend/db/vyom_ai.db` (ignored by Git) and seeds two sample workspaces for **Alex**:
- `ws-alex-stem` (`stem` mode — ML Backpropagation & Gradient Descent, 10-node DAG)
- `ws-alex-ielts` (`ielts` mode — IDP | IELTS Academic Writing Task 2, 9-node DAG)

### 3. Register the Sample Workspace Router (Backend Teammates)
In your FastAPI app entrypoint (e.g. `backend/main.py`), register Member 4's sample workspace route (`POST /api/workspace/sample/load`):

```python
from backend.db.sample_routes import router as sample_router

app.include_router(sample_router)
```

### 4. Frontend Integration (Next.js App Router)
1. Wrap your root layout (`frontend/app/layout.tsx`) with `<WorkspaceProvider>` from `frontend/context/WorkspaceContext.tsx`.
2. Reuse shared branding from `frontend/lib/brand.ts` (`APP_NAME = "Vyom AI"`, `APP_TAGLINE`, `DEMO_STUDENT_NAME`).
3. Call any of the 5 locked endpoints via `vyomApi` in `frontend/lib/api.ts`.
4. Drop `<ModeToggle />` and `<LoadSampleButton />` from `frontend/components/member4` into your header/toolbar.
