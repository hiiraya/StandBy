# StandBy Ministry Website

Flask application scaffold for the StandBy ministry website.

## Requirements

- Python 3.10 or newer
- PowerShell on Windows (the commands below use PowerShell syntax)

## Local setup

From the project folder, create and activate a virtual environment, then install the project dependencies:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and replace `SECRET_KEY` with a private random value. Keep `.env` out of version control; `.env.example` is the shareable template.

## Run locally

```powershell
flask --app run.py --debug run
```

The development server is available at `http://127.0.0.1:5000`. The default database is SQLite at `instance/standby.db`. Set `DATABASE_URL` in `.env` to use a different SQLAlchemy-supported database.

## Database migrations

Flask-Migrate is configured. Apply the migrations included in the project with:

```powershell
flask --app run.py db upgrade
```

For future model changes, generate and apply a migration with `flask --app run.py db migrate -m "Describe the change"` and `flask --app run.py db upgrade`. Keep the `migrations/` directory in version control.

## Accounts

There is no public registration page. After applying the database migration, create the first administrator from a terminal; the password is entered as a hidden prompt:

```powershell
flask --app run.py create-admin
```

Administrators can create accounts at `/admin/users/new` after signing in. Passwords are stored as hashes.
