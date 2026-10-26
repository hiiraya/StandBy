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

`app/static/styles/loader.css` and `app/static/js/loader.js` provide three
distinct loading states:

| Situation | What the user sees |
| --- | --- |
| Hard page load, back/forward, non-dashboard links, form submits | Full-screen overlay with the wordmark and a cyan sweep (minimum 700ms) |
| Moving between dashboard pages (sidebar links, browser back/forward) | A spinner inside `<main>` only; the sidebar stays put |
| Signing in | Full-screen overlay only after the credentials are accepted |

**Dashboard navigation is soft.** Internal links fetch the next page and replace
only `<main>`, so the page never reloads. The sidebar highlight, `<title>`, and
history entry update to match. If the session has expired the response has no
`<main>`, and the script falls back to a normal navigation instead of swapping in
a broken page.

**The login form posts through `fetch`** (`forms[data-ajax]`). A rejected
sign-in returns 200 with a flash message rather than a redirect, so the script
swaps the error toast in place: the page does not reload, the overlay never
appears, and the typed values stay in the fields. Only an accepted sign-in (a
redirect response) shows the overlay and navigates; it flags the next page so the
overlay does not flash twice.

Add `data-loader-message="..."` to any link or form to customise the overlay
label. A 15-second safety timeout hides the overlay if a navigation never
happens, and `prefers-reduced-motion` swaps the sweep for a static bar.

## Checklist

`/checklist` is a working sign-off sheet, not a static page. Each submission
records:

| Field | Notes |
| --- | --- |
| Operator | Free text, pre-filled with the signed-in member's name |
| Date | Native date picker, defaults to today |
| Location | `Sanctuary` or `Satellite` |
| Photo | Optional PNG/JPG, max 5 MB |
| Items | Every ticked checklist row |

Submitting creates a `checklist_report` row, links the ticked items through
`checklist_report_item`, and resets each item's state to match the submission —
so the overview's "Pre-Show Checklist" card always reflects the latest sign-off.
The page also lists the eight most recent submissions with a link to the photo.

Uploads are stored in `instance/uploads/checklist/` under a random name and are
served through the login-protected route `/checklist/photo/<report_id>`, never
straight from `/static`. Validation runs on both sides:

- the browser checks the MIME type and 5 MB limit as soon as a file is picked
- the server rejects anything whose extension or magic bytes aren't PNG/JPEG
  (a text file renamed to `.png` is refused), enforces the 5 MB cap, and stores
  the file under a `uuid4` name with `secure_filename` kept only for the
  download name

`MAX_CONTENT_LENGTH` (8 MB) caps the whole request; `MAX_UPLOAD_BYTES` (5 MB)
caps the photo itself. Both live in `config.py`.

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
