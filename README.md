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

## Demo data

To fill a fresh database with sample crew accounts, attendance, checklist items,
equipment, and schedule cues (useful for working on the dashboard), run:

```powershell
flask --app run.py seed-demo
```

The command refuses to run against a database that already has data unless you
pass `--force`, which only tops up tables that are still empty. It creates the
demo accounts listed below; sign in with `SB-001` / `standby123`.

## Overview dashboard

The overview page opens with a full-width welcome banner that greets the signed-in
member by first name and shows a Bible verse. The verse text and reference live in
the `VERSE` dictionary at the top of `app/routes/main.py`.

Below that, every card is read from the database on each request:

| Card | Source |
| --- | --- |
| Crew Check-In | `attendance` rows without a `checked_out_at`, over the `user` total |
| Pre-Show Checklist | `checklist_item` rows marked done, over the item total |
| Gear Registry | summed `equipment.quantity` for `Checked Out`, plus items flagged `Maintenance` or `Missing` |

Timestamps are stored as naive UTC. If a card shows `0/0`, its table is empty.

## Loading screen

Every page renders a full-screen overlay (`.page-loader` in
`app/static/styles/loader.css`) as the first element inside `<body>`, so it covers
the page from the first paint. `app/static/js/loader.js` fades it out once the
`load` event fires, holding it for at least 700ms so fast pages don't flash.

The same overlay reappears during page transitions:

- clicking an internal link shows it with the default "Loading workspace" label
- submitting a form shows it with the form's `data-loader-message`, e.g. the login
  form says "Signing you in…"

Add `data-loader-message="..."` to any link or form to customise the text. A
15-second safety timeout hides the overlay if a navigation never happens, and
`prefers-reduced-motion` swaps the sweep animation for a static bar.

## Design tokens

Colours and surfaces come from `app/static/styles/palette.css`, which every
template loads before its page stylesheet. Reference the tokens rather than
literal hex values when adding styles.

| Token | Value | Used for |
| --- | --- | --- |
| `--primary` | `#00E5FF` | active nav item, progress bars, focus rings, login button |
| `--secondary` | `#FF3366` | flagged gear, error toasts |
| `--tertiary` | `#FF9900` | warning toasts |
| `--neutral` | `#0B0D14` | page background |
| `--bg-sidebar` | `#07080F` | sidebar (a shade below neutral) |
| `--bg-card` | `white 4%` | cards and banner |
| `--ink` / `--ink-muted` | `#E9ECF5` / `#8A90A6` | body and secondary text |

Surface tints are derived with `rgba()` over the neutral base, so cards and
dividers read correctly on any dark backdrop. Typography is Plus Jakarta Sans
throughout.

## Accounts

There is no public registration page. After applying the database migration, create the first administrator from a terminal; the password is entered as a hidden prompt:

```powershell
flask --app run.py create-admin
```

Administrators can create accounts at `/admin/users/new` after signing in. Passwords are stored as hashes.
