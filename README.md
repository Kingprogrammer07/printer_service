# PDF Print Queue Service

FastAPI + SQLite asosida PDF fayllarni yuklab olib, Windows printeriga ketma-ket yuboruvchi servis.

## Ishga tushirish

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

API:

- `POST /api/v1/jobs`
- `GET /api/v1/jobs`
- `GET /api/v1/jobs/{id}`
- `POST /api/v1/jobs/{id}/retry`
- `POST /api/v1/jobs/{id}/cancel`
- `GET /api/v1/printer/status`
- `GET /api/v1/health`
- `GET /api/v1/stats`

Printer test:

```powershell
python scripts/test_xprinter_d481b.py --status
python scripts/test_xprinter_d481b.py --print
```

