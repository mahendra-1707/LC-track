# Admin page setup

The admin files live in this folder because the existing `Fontend` and `backend` subfolders were not writable in the current environment. The original public frontend and backend files are unchanged. The separate backend entry point wraps the existing backend and adds the authenticated admin API.

1. Install the packages from `backend/requirements.txt` in your Python environment. Configure the same PostgreSQL/PostGIS connection as the existing backend. For a local setup, put the database settings and your chosen credentials in `new/.env`:

   ```dotenv
   DB_USER=your_database_user
   DB_PASSWORD=your_database_password
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=railway_gate_db
   ADMIN_USERNAME=your_admin_username
   ADMIN_PASSWORD=your_strong_password
   ```

   Alternatively set `DATABASE_URL` and the admin credentials as environment variables. Never commit real credentials.

2. From the `new` folder, start the backend using `python -m uvicorn admin_backend:app --host 127.0.0.1 --port 8000`. This entry point is required for the admin page; the old `app.main:app` entry point does not include the admin routes. The existing `READ_ONLY` setting still applies to public write requests; authenticated admin routes work when it is enabled.
3. In a second terminal, from the `new` folder, run `python serve_local.py` and open `http://localhost:8765/admin.html`. Sign in with your admin credentials. The login page connects to the local backend at `http://127.0.0.1:8000`. The dashboard link returns to the existing public page. Use this server rather than `python -m http.server`: it prevents access to the local `.env` file and backend code.

The same sign-in page lets visitors create a regular user account. Registered users appear in the admin dashboard's Users tab, which refreshes while open. Passwords are stored as hashes and are not shown to admins. After updating an existing database, run `python -m alembic upgrade head` from the `backend` folder before starting the backend.

For a deployed frontend, configure `FRONTEND_ORIGINS` with its exact origin, and run the deployment from the `new` folder with `uvicorn admin_backend:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` in the hosting environment. Use HTTPS for the frontend and API. The existing Render configuration still starts the old backend and must be updated in hosting settings for the admin API to be available.

Changes are saved to the database and displayed in the admin page. The current public page contains hard-coded gate cards, so adding or deleting gates in the database does not add or remove those cards. Records with dependent schedules, gate observations, or reports cannot be deleted until those dependencies are resolved.
