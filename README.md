# Social Media Auto-Posting Tool

Flask app that lets customers connect Facebook/Instagram and publish queued images/videos from one dashboard.
Original stack: Flask + Google Sheets (DB) + Cloudinary + Facebook/Instagram Graph API + Gmail SMTP (app in `deploy/`).

## Run locally in mock mode (no real keys)
```
python -m venv .venv
.venv\Scripts\pip install -r deploy\requirements.txt
.venv\Scripts\python run_local.py
```
- Site: http://127.0.0.1:5000/  - Demo auto-login: /demo  - Admin: /admin (admin / admin123)
`run_local.py` fakes all external services in memory; `deploy/app.py` is unmodified.
