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

## Running Functional Tests (All 15 Mandatory Cases)
```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests/test_mandatory_cases.py -v
```
