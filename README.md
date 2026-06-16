# BuildNFix Ops — Today's Prototype

A working prototype of the core BuildNFix workflow: capture an inquiry,
draft a quotation (with AI), schedule and run a job, verify and invoice it,
and record payment — with login and 4 role-based user types, on a
mobile-responsive UI.

## What's in this slice

- Login + 4 roles: Admin/Owner, Coordinator, Supervisor, Technician
- Inquiry capture (client, scope, site address, GPS pin, site photos)
- Quotation builder with an **AI "Draft with AI" button** that proposes
  material/labour/outsourcing line items from the scope text, auto-VAT (5%)
- Quotation send (WhatsApp/email deep links) and approve/reject
- Job scheduling (date, supervisor, technician, vehicle, equipment,
  pre-execution checklist)
- Job execution: start job, update % complete, upload before/during/after
  photos
- Verification step: quality checklist, **AI "Draft report with AI" button**
  for the completion report, touch/mouse e-signature pad
- VAT invoice generation from the verified job, send links, payment
  recording with outstanding balance tracking
- Owner dashboard with sales/ops/finance KPIs, CRM follow-up alerts, and an
  outstanding-payments report; a simpler "my jobs" view for field staff

Both AI features call OpenRouter if you set `OPENROUTER_API_KEY` in `.env`,
and fall back to a built-in rule-based generator if there's no key — so the
app works end-to-end even without internet/billing set up.

## Run it

```bash
python3 -m venv venv
source venv/bin/activate          # venv\Scripts\activate on Windows
pip install -r requirements.txt

cp .env.example .env              # optional: add OPENROUTER_API_KEY here

python seed.py                    # creates the database + demo data
python run.py                     # starts the app at http://localhost:5000
```

Open `http://localhost:5000` (or your machine's IP on port 5000 to test
from a phone on the same network).

### Demo logins

| Username     | Password   | Role        |
|--------------|------------|-------------|
| admin        | admin123   | Admin/Owner |
| coordinator  | coord123   | Coordinator |
| supervisor   | super123   | Supervisor  |
| technician   | tech123    | Technician  |

The seed script also creates 4 sample inquiries already sitting at
different pipeline stages (new, quoted, in-progress job, fully invoiced
& partially paid) so you can see the whole pipeline immediately without
re-entering data.

To reset the database, delete `buildnfix.db` and run `python seed.py` again.

## Project structure

```
app/
  __init__.py        Flask app factory, db/login setup, blueprint registration
  models.py           Database tables (User, Client, Inquiry, Quotation, Job, Invoice, Payment...)
  ai.py                AI integration (OpenRouter call + offline rule-based fallback)
  utils.py             role_required decorator, file upload helpers
  auth.py              Login/logout
  dashboard.py         KPI dashboard, per-role views
  inquiries.py         Lead capture
  quotations.py        Quotation builder + AI draft endpoint
  jobs.py               Scheduling, execution tracking, verification, AI report endpoint
  invoices.py           VAT invoice generation, payments
  templates/, static/   Jinja templates (Bootstrap 5, mobile-responsive), custom CSS, uploads
config.py              App configuration (reads from environment / .env)
seed.py                 Database + demo data seeder
run.py                   Entry point
smoke_test.py            Automated end-to-end test of the whole pipeline (optional, run with `python smoke_test.py`)
```

## Tech choices (why)

Flask + SQLite + server-rendered Jinja templates with Bootstrap, instead of
a separate React frontend, because it's the fastest path to a fully working,
testable, mobile-responsive slice in the time available — there's no API
layer to build and version in parallel with the UI. SQLite means zero setup
for whoever runs this; a real deployment would move to SQL Server/Postgres
without changing the model layer (SQLAlchemy abstracts that).

See the separate approach note for what's intentionally out of scope today
(staff visa/attendance tracking, marketing automation, native apps) and how
the full system would be completed.
