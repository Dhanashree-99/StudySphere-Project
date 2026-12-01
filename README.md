# Study Sphere

A starter web application built with Python, Flask, SQLite, HTML and CSS. It maps to the four member modules in the project brief.

## Modules

1. **Student & Group Management** — sign up, login, profile editing, create groups and join groups.
2. **Study Material Sharing** — upload and download files, organize by subject and filter the material library.
3. **Study Planner & Progress** — create dated study targets, mark tasks complete and view completion progress.
4. **AI Study Helper & Rewards** — offline study-guidance demo, sample quiz generation, points and milestone badges.

## Run locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 in your browser and create an account.

## Notes before deployment

- Set a strong `SECRET_KEY` environment variable.
- Use HTTPS and production-grade hosting; do not run Flask's debug server in production.
- Add file-size limits, malware scanning, authorization/ownership rules and storage quotas before allowing public uploads.
- The AI helper is intentionally an offline placeholder. Connect a suitable AI provider securely on the server if live AI answers are required; never expose API keys in browser code.
- The streak field is reserved in the database, but consecutive-day streak calculation is not implemented in this starter.
- Add CSRF protection, email verification, password reset, rate limiting and a privacy policy before production use.
- SQLite database and uploaded files are created locally when the app runs. Back them up as needed.

## AI setup (Google Gemini)

1. Create a free key at https://aistudio.google.com/apikey
2. Put it in `.env`: `GEMINI_API_KEY=your_key`
3. Restart `python app.py`

Optional: set `GEMINI_MODEL` to another model your key can use. If it fails, the app tries other Gemini models automatically.
