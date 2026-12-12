# Local setup

Install Python, PostgreSQL and PostGIS. From the project root, create a virtual environment and install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Create a `.env` file in the project root with your database and admin credentials:

```dotenv
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=localhost
DB_PORT=5432
DB_NAME=railway_gate_db
ADMIN_USERNAME=your_admin_username
ADMIN_PASSWORD=your_strong_password
```

Alternatively, set `DATABASE_URL` and the admin credentials as environment variables. Never commit real credentials. For a new database, run `..\.venv\Scripts\python.exe initialize.py` from the `backend` directory. For an existing database, run `..\.venv\Scripts\python.exe -m alembic upgrade head` from the same directory.

From the project root, start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.admin_backend:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second terminal, start the local site:

```powershell
.\.venv\Scripts\python.exe scripts\serve_local.py
```

Open `http://127.0.0.1:8765/` and select Login. Admin credentials open the dashboard; visitors can register regular accounts on the same page. Registered users appear in the admin Users tab. Passwords are hashed and are not displayed to admins. The site server only exposes public files; do not replace it with `python -m http.server` from the project root because that would expose `.env`.

For local use, the login connects to `http://127.0.0.1:8000`. The Vercel configuration forwards `/api/` requests to the Render service at `https://lc-track.onrender.com`. Configure Render with `DATABASE_URL`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD`; its start command must be `python initialize.py && uvicorn app.admin_backend:app --host 0.0.0.0 --port $PORT`. Set `FRONTEND_ORIGINS` to the exact frontend origins for any direct cross-origin API clients. Use HTTPS.

Admin changes are saved to the database. Public gate cards are currently hard-coded, so adding or deleting gates does not automatically change those cards. Records with dependent schedules, gate observations, or reports cannot be deleted until those dependencies are resolved.
