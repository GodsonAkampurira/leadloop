# LeadLoop — Sales Follow-up Management

A lightweight sales tracker for service businesses. Built with Python, FastAPI, SQLAlchemy, PostgreSQL/SQLite and vanilla JavaScript.

## Features
- Lead capture, search, edit and delete.
- Sales stages: New, Contacted, Quotation Sent, Negotiation, Won and Lost.
- Follow-up dates, overdue/today/upcoming filters.
- UGX deal values and pipeline dashboard.
- WhatsApp click-through with a prefilled message.
- SQLite locally; PostgreSQL when hosted.

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.venv\\Scripts\\Activate.ps1
py -m pip install -r requirements.txt
py -m uvicorn main:app --reload
```

Open http://127.0.0.1:8000. API docs: http://127.0.0.1:8000/docs.

## Hosting
Use the Render Blueprint in render.yaml. Create a Neon PostgreSQL database, then provide its pooled SSL connection string as DATABASE_URL. Set APP_ACCESS_PASSWORD to a strong unique password in Render. The app's shared pilot username defaults to leadloop. Render's free web service may sleep after inactivity; Neon free tier has usage limits. Review current provider terms before relying on it for important business records.

## Security status
This is a learning pilot, not a production multi-tenant CRM. HTTP Basic Auth protects the pilot using one shared password. There are no individual accounts, business-level data isolation, role permissions, automated backups or audit trail. Use test data only until those controls are implemented. Never commit credentials or environment files.

## Tests
Run `python -m pytest -q`.
