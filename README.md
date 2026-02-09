# PPC Cloud MVP (FastAPI) — Excavator Bucket + Any Job/Product

Multi-user Production Planning & Control (PPC) MVP built from your requirements:
- PO format: `PO-00000001-Cont#001-DD-MM-YYYY`
- 8 hours/shift, Mon–Sat working
- Multi-shift (default 2 shifts)
- Planning uses both machine & manpower: `effective = min(machine_cap, manpower_cap)`
- Excel BOM import (minutes in orange columns)
- Separate Bending and Rolling from combined "ROLL / BENDING" (keyword split else 70/30)

## Local run (Docker)
```bash
docker compose up --build
```
Open: http://localhost:8000  
API docs: http://localhost:8000/docs

Default admin:
- user: admin
- pass: admin123

## Deploy to Render (temporary URL)
Create:
- Render Web Service (Docker) from `backend/Dockerfile`
- Render PostgreSQL

Set env vars:
- `DATABASE_URL` (Render gives)
- `JWT_SECRET` (random long)
- `APP_BASE_URL` (your Render URL)

Optional S3:
- `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`
