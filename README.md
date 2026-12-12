# LC-track

LC-track is a community project for viewing railway level-crossing information, train timings, and map routes. It includes a FastAPI backend, a public website, and an admin dashboard backed by PostgreSQL and PostGIS.

## Project links

- Repository: [github.com/mahendra-1707/LC-track](https://github.com/mahendra-1707/LC-track)
- Live website: [lc-gate.vercel.app](https://lc-gate.vercel.app/)
- Feedback form: [About and feedback](https://lc-gate.vercel.app/Fontend/index.html#about)
- Admin and user sign-in: [LC-track sign-in](https://lc-gate.vercel.app/Fontend/admin/)
- Backend health: [lc-track.onrender.com/health](https://lc-track.onrender.com/health)

The website is hosted on Vercel, the API on Render, and application data in PostgreSQL with PostGIS. The free Render service may take time to wake up after inactivity.

## What the app does

- Shows crossing information and scheduled train information on the public website. Actual gate status is unknown: the app does not receive a verified gate sensor or operator feed.
- Lets visitors register and sign in with a user account. Admin credentials open the admin dashboard from the same sign-in page.
- Supports Google sign-in and email-based password recovery for regular users when the services are configured. Existing username accounts must sign in and verify a recovery email before they can reset their password. Google accounts remain separate from existing username accounts.
- Lets admins manage trains, stations, gates, and train timings. Changes are saved to the database; registered users are listed in the Users tab. The dashboard refreshes its data every 10 seconds while open and not editing.
- Visitors can submit feedback from the About section. Submissions are stored in PostgreSQL and are visible only to signed-in admins in the Feedback tab, which refreshes with the rest of the dashboard. A name and message are required; an email address is optional.
- Stores user passwords as hashes; the admin user list does not show passwords.

## Requirements

- Python 3.11 or a compatible version, with pip.
- PostgreSQL with the PostGIS extension installed and running.
- A PostgreSQL database and credentials. Initializing a new database requires permission to create the PostGIS extension.
- An internet connection for the map's externally hosted Leaflet resources.

## Run locally on Windows

Clone the repository and open its folder in PowerShell:

```powershell
git clone https://github.com/mahendra-1707/LC-track.git
cd LC-track
```

Create a virtual environment and install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Create a `.env` file in the project root using your own credentials:

```dotenv
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_HOST=localhost
DB_PORT=5432
DB_NAME=railway_gate_db
ADMIN_USERNAME=your_admin_username
ADMIN_PASSWORD=your_strong_password
```

Alternatively, set `DATABASE_URL`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` as environment variables. Keep real credentials private; `.env` is excluded from Git.

Create the named database in PostgreSQL first. For a **new database**, initialize the schema from the `backend` folder:

```powershell
cd backend
..\.venv\Scripts\python.exe initialize.py
cd ..
```

For an **existing project database**, apply migrations instead:

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
cd ..
```

An empty database has no train, station, gate, or schedule records until they are added or imported.

To copy an existing local railway database to an empty, already migrated hosted database, run `.\.venv\Scripts\python.exe scripts\import_database.py` from the project root and enter the hosted database's external URL at the hidden prompt. The import copies railway records and history in one transaction, refuses to overwrite non-empty destination tables, and leaves user accounts and sessions untouched. Treat the database URL as a secret.

From the project root, start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.admin_backend:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second PowerShell window, also from the project root, start the website:

```powershell
.\.venv\Scripts\python.exe scripts\serve_local.py
```

Keep both windows open. Visit [the public website](http://127.0.0.1:8765/) and select **Login**, or open [the sign-in page](http://127.0.0.1:8765/Fontend/admin/) directly. Sign in with the admin credentials from `.env` to manage data, or select **Create a user account** to register as a user. Check the database connection at [the database health endpoint](http://127.0.0.1:8000/health/db).

Use the provided local website server: running a generic file server from the project root can expose `.env` and other private files. See [the setup guide](docs/admin_setup.md) for more details.

Google sign-in and password recovery need Google OAuth and a Resend email service before they can be used. See [account provider setup](docs/account_providers.md). Admin credentials are managed through the hosting environment and are not reset through the user password-recovery form.

## Accounts and feedback

- **Admin:** Sign in using `ADMIN_USERNAME` and `ADMIN_PASSWORD`. Use the dashboard tabs to manage trains, station timings, stations, gates, and view registered users and feedback. Admin changes are stored in the database.
- **Regular user:** Create an account from the same sign-in page. A regular user is directed to the public dashboard and cannot use admin endpoints.
- **Google sign-in:** The live Google client is currently in testing mode. Only Google accounts added as test users can sign in until the Google consent screen is completed and the app is published. Google accounts are separate from existing username accounts.
- **Forgot password:** The form is implemented, but live email recovery is not enabled for general users. Resend requires a verified sending domain for general delivery. Once configured, username accounts need a verified recovery email; Google-only users recover access through Google. This does not reset admin credentials.
- **Feedback:** Visitors can send their name, an optional email, and a message from the About section. Admins can view submissions in the Feedback tab. The dashboard refreshes records every 10 seconds when open and not editing.

## Deploy your own copy

1. Create a PostgreSQL database with PostGIS available. Set `DATABASE_URL`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` as private environment variables in Render. Set `FRONTEND_ORIGINS` to your website origin when direct cross-origin access is needed. The included `render.yaml` sets `READ_ONLY=true` for public catalog writes; authenticated admin changes, account endpoints, and feedback submissions remain available through the admin backend.
2. Deploy the `backend` directory to Render. The build command is `pip install -r requirements.txt`; the start command is `python initialize.py && uvicorn app.admin_backend:app --host 0.0.0.0 --port $PORT`. Initialization enables PostGIS if needed and applies database migrations. Confirm that the database account has the required extension and migration permissions.
3. Deploy the repository to Vercel. Update the `/api/:path*` destination in `vercel.json` to your Render backend URL. The existing production site uses `https://lc-track.onrender.com`.
4. To enable Google or password recovery, configure the optional provider environment variables and authorized origins as described in [account provider setup](docs/account_providers.md). Keep credentials in hosting environment settings, never in the repository. Changes to environment variables require a restart or deployment to take effect.

The live site currently uses its Vercel-provided address; a custom website domain is optional. A verified sending domain is required for the existing Resend setup to deliver password-recovery emails to general users.

## Tests

With the local database configured and migrations applied, run:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
```

The tests use rollback-only database transactions. Account-provider tests mock Google and email delivery, so a real provider test is still needed after setup.

## Project structure

- `Fontend/` — public website and account interface. The existing directory is named `Fontend`; `Fontend/admin/` contains sign-in and admin pages.
- `backend/` — API, database models, migrations, and dependencies. `backend/app/admin_backend.py` includes the admin and user account routes.
- `maps-location/` — map and route resources.
- `scripts/` — local website server.
- `docs/` — setup guidance.
- `render.yaml` and `vercel.json` — existing hosting configuration.

## Current limitations

- Train times are schedule estimates, not live train positions or verified gate observations. Do not rely on the app to decide whether a crossing is safe; obey railway signals and gate staff.
- The live timetable is incomplete and contains sample records, including `TEST001`. On 12 December 2026, the Tumakuru and Kyatsandra times for trains 66570 and 66574 were checked against [Indian Railways NTES](https://enquiry.indianrail.gov.in/mntes/) and entered in the live database. Other entries still need verification, and the admin form does not record the source or verification status for these additions.
- The public page has hard-coded gate cards. Adding or deleting a gate in the database does not automatically add or remove its card.
- Records with dependent schedules, gate observations, or reports cannot be deleted until those dependencies are resolved.
- Feedback submission is available through the `app.admin_backend` entry point; it is separate from the public catalog's read-only setting. The form accepts up to 2,000 characters per message and applies a basic submission rate limit.
- Locally, the website connects to `http://127.0.0.1:8000`. On Vercel, `/api/` requests are forwarded to the Render backend configured in `vercel.json`; dashboard collection requests use paths without trailing slashes. Render must run `python initialize.py && uvicorn app.admin_backend:app --host 0.0.0.0 --port $PORT` and have the database and admin credentials configured before account and admin features work. Configure `FRONTEND_ORIGINS` for any direct cross-origin API clients and use HTTPS.
