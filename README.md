# University Timetable Management & Automated Scheduling Portal

Full-stack web application for automated academic timetable generation, resource management, workload balancing, Excel/Google Sheets integration, and prescribed university template export across the **Department of Computer Applications** and **Department of Computer Science**.

## Architecture
- **Backend**: Python FastAPI + SQLAlchemy (PostgreSQL & SQLite) + Google OR-Tools CP-SAT + OpenPyXL + Pandas + ReportLab + Google Sheets API (OAuth2)
- **Frontend**: React + TypeScript + Tailwind CSS + Recharts + Lucide Icons

## Quick Start (Local Development)

### 1. Backend
```powershell
cd backend
.venv\Scripts\uvicorn app.main:app --reload --port 8010
```

### 2. Frontend
```powershell
cd frontend
npm run dev
```

Open `http://127.0.0.1:5175`.

## Default Role Accounts
- **Super Administrator**: `admin` / `admin123`
- **HOD (Computer Applications)**: `hod_ca` / `hod123`
- **HOD (Computer Science)**: `hod_cs` / `hod123`
- **Timetable Coordinator**: `coordinator` / `coord123`
- **Faculty**: `aarav` / `faculty123`

## Running Functional Tests (All Mandatory Cases)
```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/test_mandatory_cases.py -v
```

## Cloud Deployment (Vercel Frontend + Render Backend)
> Note: The FastAPI backend uses `ortools`, `pandas`, `numpy`, and `google-api-python-client` (>330 MB uncompressed), which exceeds Vercel's 250 MB Python serverless function limit, so deploy the **frontend on Vercel** and the **backend + PostgreSQL on Render** (or Railway/Docker).

1. **Deploy Backend on Render** using [`render.yaml`](render.yaml) (connect `devanshipatel22/Uni-TT` → Blueprint → deploy `uni-tt-backend` + `uni-tt-db`).
2. **Deploy Frontend on Vercel**:
   - Import `https://github.com/devanshipatel22/Uni-TT.git` in Vercel.
   - Set **Root Directory** to `frontend` (Framework Preset: `Vite`, Build Command: `npm run build`, Output Directory: `dist`).
   - Add Environment Variable: `VITE_API_URL = https://<your-render-backend>.onrender.com/api`.
   - Deploy!
