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

The latest revisions add `user.avatar_filename`, `user.must_change_password`,
`user.location`, `user.birthday`, and `user.phone_number` (`9f1c4d2ba7e3`,
`3c7b9e10d5a2`, `c5f203f7b671`), rename the old `COG Dasma-Main` venue to
`COG Dasma` in every table (`d5e8a1f47c93`), add the `activity_log` table
behind the overview's admin-activity panel (`e2a64b8f1c07`), add
`schedule_event.slot_name` (`bbd1e9d0a1c2`) so a date can hold separate Main,
Mid, and other service rosters, and convert permanent member IDs to the
satellite-scoped format (`f4b9c72d1e35`). Run `db upgrade` after pulling to get
them.

The satellite-ID migration updates existing accounts using their current
satellite: IDs are now `YYYY-S-NNNN`, where `S` is Dasma `1`, Silang `2`, Jabez
`3`, or Trece `4`. For example, a COG Dasma account in the 2025 batch receives
`2025-1-0001`. The code reflects the satellite at the time the ID is issued;
changing a profile's current satellite does not change its permanent ID. Existing
users can keep signing in with their saved profile email as an alternative to
their newly issued Member ID.

## Demo data

To fill a fresh database with sample crew accounts, crew check-in data, checklist
items, equipment, and calendar schedules (useful for working on the dashboard),
run:

```powershell
flask --app run.py seed-demo
```

The command asks which calendar month should receive the debug schedule; enter
`YYYY-MM` (for example, `2026-11`). It adds a complete Sunday lighting board to
that month across Dasma, Silang, Trece, and Jabez, including a mix of saved draft
and published slots. For scripting, pass the month directly:

```powershell
flask --app run.py seed-demo --schedule-month 2026-11
```

The command refuses to run against a database that already has data unless you
pass `--force`, which only tops up missing demo rows. With `--force`, it never
duplicates service slots in the chosen month; select another month to add another
calendar board. It creates the demo accounts listed below; sign in with
`2025-1-0001` / `standby123`.

## Admin overview dashboard

The administrator overview is a task-led **production command dashboard**. A
profile-and-context panel with the full checked-in crew roster and a **View all
members** handoff, three live readiness lanes, an action queue, operational
statistics, recent activity, and a calendar agenda share the same full-canvas
layout used by the member view. The greeting retains the current
date, satellite, and supporting verse; the verse text and reference live in the
`VERSE` dictionary at the top of `app/routes/main.py`.

Every lane, task, statistic, and agenda entry is read from the database on each
request, and each one links to the page behind it:

| Card | Source | Goes to |
| --- | --- | --- |
| Crew Check-In | active crew check-in records over the `user` total | Members |
| Pending Checklists | locations with no `checklist_report` for today, over the number of locations | Checklist Status (admins) / Checklist (everyone else) |
| Gear Registry | summed `equipment.quantity` for `Checked Out`, plus items flagged `Maintenance` or `Missing` | Inventory |

The central action queue prioritizes pending satellite checklists, flagged gear,
and urgent open reports. Its adjacent statistics panel and right-side calendar
use the following live sources:

| Surface | Source |
| --- | --- |
| Action queue | pending checklist locations, flagged `equipment`, and the most urgent open `incident_report` rows |
| Calendar agenda | the next four `schedule_event` rows from today onwards (PHT), with time, venue, and confirmed/total crew |
| Operations log | the newest `activity_log` entries — publishing or updating service slots, swapping crew, adding members, resolving incidents, removing slots |

`activity_log` is written by the admin routes (`log_activity()` in
`app/models/activity.py`); it is an audit trail, separate from the per-member
`notification` table. Add a row from anywhere with
`log_activity(current_user, "action", "detail", link)` and commit.

Timestamps are stored as naive UTC and rendered through the `ph_time` /
`time_ago` Jinja filters. If a card shows `0/0`, its table is empty.

## Member overview dashboard

Crew land on **My Overview** (`/my-overview`) after a normal sign-in. It uses
the same command-dashboard composition as the administrator view—a personal
profile/context panel, three current-work lanes, a task queue, compact
statistics, recent updates, and a right-side personal calendar—while exposing
only that crew member's information:

- **Today's checklist** is explicitly *Completed* or *Pending* for the member's
  own satellite. A matching `checklist_report` for the current PHT date marks it
  complete for that satellite and shows the operator/time; otherwise the lane and
  task queue link to the checklist-photo upload.
- **My service slots** shows the crew member's upcoming published assignments,
  confirmed count, and any `pending` confirmations.
- **Admin messages** is the four newest personal `notification` rows, including
  publish, swap, and roster-change notices, with an unread count and a link to
  the complete Notifications page.
- The personal calendar shows upcoming slot, time, venue, and role. A member
  cannot see other members' schedules or the admin operations digest from this
  page.

## Checklist status (admin only)

`/admin/checklist-status` answers "which locations still owe a checklist?" for a
given day (today by default, `?date=YYYY-MM-DD` to look back). Each location gets
a card showing *Submitted* with the operator, System Open/System Off times (when
recorded), timestamp, and photo link, or *Pending* with the last date it did
submit — or a note that it never has. The ten most recent submissions are listed
underneath.

A location counts as submitted when a `checklist_report` exists for it with a
matching `service_date`; if several were logged, the most recent wins. The same
calculation feeds the overview card, and both live in `app/services.py`
(`checklist_status()`).

The route is protected by `admin_required` (403 for signed-in non-admins, and a
login redirect for anonymous visitors). The production header's Checklist link
only renders for admins, and non-admin users see the Checklist form instead when
they click the overview card. Location names come from `LOCATIONS` in
`app/models/checklist.py`.

## Who can see what

Operations are administrator-only. Every signed-in page renders the same shared
production header (`templates/partials/sidebar.html`) and a role-aware mobile
dock; administrator-only destinations are omitted unless `current_user.is_admin`.
On JavaScript-enabled handsets, administrators retain their role-aware **More**
drawer for the expanded operations tree, while members use the fifth dock target
for **Account** instead of a repetitive navigation drawer.

| Area | Admin | Member |
| --- | --- | --- |
| Admin Overview, Members, Inventory | yes | no (403) |
| My Overview (personal checklist, slots, messages) | direct URL only | yes |
| Schedule (create service slots, assign crew) | yes | no (403) |
| Checklist Status, Incident Reports | yes | no (403) |
| My Schedule (confirm / decline) | yes | yes |
| Checklist (service window + photo) | yes | yes |
| Report an Incident | yes | yes |
| Your account, change password | yes | yes |

`/index` sends admins to the operations overview and members to My Overview.
Access is enforced server-side by `admin_required` in `app/auth.py` (403 for signed-in
non-admins, login redirect for visitors), not just by hiding links.

## Members, profiles, and sign-in

**Members page** (`/members`, admin only) is a crew directory using the same
restrained dark panel, cyan focus, and compact fact-row language as the rest of
the workspace. Each card has the member picture or initials, name, ID, role,
satellite, birthday (month/day only), email, and contact number as read-only
facts. Administrators retain a protected remove-member control for other
accounts. The search box finds a name, ID, satellite, birthday, or contact
number.

**Adding a member.** `/admin/users/new` (or the button on the members page) asks
for graduation year, name, email, **satellite**, administrator access, and
optional birthday/contact number. It issues the next permanent member ID from
the graduation year, satellite code, and that satellite's own sequence,
automatically, then creates the account with the shared default password
**`member12345`** and `must_change_password` set.
The first sign-in goes straight to a **New password** dialog; the rest of the
site stays shut until it is saved, and logging out is the only other option.

**Changing a password** is a dialog on your account page, not a page of its own — it is posted with
`fetch` and answers JSON, so the page never reloads. Without JavaScript, the
Account page exposes a normal **Change password** link that opens the same form
and posts it normally. There is no current-password field: the session already
proves who you are, and new accounts arrive with the default password. The default
password itself is refused as a new password. Errors come back as 422 with
field-level messages for the enhanced flow.

**Satellite.** Every member belongs to one of four sites — `COG Dasma`,
`COG Silang`, `COG Jabez`, `COG Trece` (`app/constants.py`). Admins pick it when
adding someone; members change it on their profile page, and it shows as a pill
on the members page.

**Profile pictures.** The picture on your account page is the button: hover it (a
*Change* overlay appears) and click to open the file picker — choosing a file
uploads it immediately. PNG or JPG, up to 5 MB, checked by extension *and* magic
bytes. Files live in `instance/uploads/avatars/` and are served through
`/members/<id>/avatar`, not from `/static`. Replacing a picture deletes the old
file; *Remove picture* falls back to initials. The picture shows in the
production header, on your account page, and on the members page. Without
JavaScript a `<noscript>` upload button covers the same ground.

The same page edits name, email, satellite, birthday, and contact number.

**Getting to your account.** The signed-in identity at the right of the
production header is the profile link. It shows your avatar or initials, name,
and role. On a JavaScript-enabled member phone, the fifth persistent dock target
is **Account**, which opens this same account page directly. Administrators keep
their mobile **More** drawer and can open Account from the profile shortcut.

**Logging out.** The header has an accessible icon-only *Log out* control, and
the Account page includes a labelled *Log out* action in its Session panel. Both
are POST forms with a CSRF token. JavaScript pauses either action in a
confirmation dialog; without JavaScript, the Account form remains a normal,
usable POST fallback that ends the session and returns to the login page.

## Time zone

Everything is in **Philippine time (PHT, UTC+8)**.

- `app/utils.py` holds the helpers: `utcnow()` (what gets stored — naive UTC),
  `now_pht()` / `today_pht()` (current local time and date, used for "today",
  the calendar highlight, checklist defaults, and upcoming-vs-past), and
  `format_pht()` (the Jinja filter `| ph_time`).
- Templates show timestamps as `Nov 04, 2026 08:30 AM PHT`; nothing prints UTC.
- `run.py` pins the process timezone to `Asia/Manila`, so even stray
  `date.today()` calls agree with the helpers.

Stored timestamps stay UTC so ordering and comparisons survive SQLite dropping
tzinfo — only the display and the "what day is it" logic are local.

## Scheduling

Admins schedule from a **month calendar** at `/admin/schedule`. On desktop it is
a full calendar workbench: a left context rail provides a real mini-calendar,
month navigation, live slot/published/draft totals, and Excel export, while the
main canvas shows the detailed roster grid and selected-day editor. A day can
contain more than one named **service slot** — for example, *Sunday Service ·
Main slot* and *Sunday Service · Mid slot*. Clicking a day selects it in place
without scrolling the workspace; **Add service slot** opens a focused floating
window for that selected date (or today until a date is selected). On phones,
that same planner is a bottom sheet so its service, time, and lighting-role
fields stay in reach. Each slot has its own service name, slot name, time,
satellite, notes, and exactly these
lighting roles (there is no worship-leader or preacher field):

| Role | Required |
| --- | --- |
| Light Director | yes |
| Light Assist | no |
| Observer | no |

One person cannot hold two roles **inside the same service slot**, while they
may serve in a different slot on the same date. The calendar displays every
slot as a compact roster (slot, time, service, and role initials); selecting its
date opens a full role-by-role roster. Draft slots are marked *Draft* and stay
invisible to members.

**The calendar fits its card.** The full seven-day month stays visible without
an inner scroll area; at narrow widths it becomes a compact, colour-led date grid
and the editor below keeps every roster detail one tap away.

**Excel roster export.** The calendar header's **Export Excel** button downloads
the visible month as an `.xlsx` schedule. It lays out every saved draft or
published service slot by satellite, date, and slot using the green grouped
header treatment from the ministry schedule board, then lists Service, Time,
Light Director, Light Assist, and Observer. It deliberately does not invent
preacher or worship-leader rows because StandBy only schedules lighting roles.

**No reloads.** Clicking a day, adding/saving a service slot, swapping a role,
publishing, and removing a slot all go through `app/static/js/schedule.js`,
which fetches JSON fragments from `/admin/schedule/day/<YYYY-MM-DD>` and the
action routes (sent with `X-StandBy-Ajax: 1`) and swaps them into the calendar,
context rail, month actions, selected-day editor, and add-slot window. Feedback
is a toast plus a dimmed grid, never a full-page spinner, and the URL keeps up
via `pushState`. Without JavaScript every route falls back to a normal POST +
redirect, and a rejected form keeps what was typed.

**Publishing is what notifies people.** Saving a draft slot notifies nobody;
pressing *Publish & notify crew* (or *Publish <month> slots* to release all
drafts in that month) sets `published_at`, flips every assignment in that slot
from `draft` to `pending`, and creates a notification for each assigned member.
Only published slots appear in My Schedule.

**My Schedule is a calendar.** `/my-schedule` is a member-only month view of the
signed-in user's published slots. A selected date opens a role-by-role lighting
roster (Light Director, Light Assist, Observer), highlights the signed-in member,
and keeps the confirmation/decline controls in that roster. The month grid and
detail card show service slot, time, venue, and answer state; member calendar
navigation uses the normal soft dashboard navigation.

Members answer in **My Schedule**:

| State | Colour | Meaning |
| --- | --- | --- |
| `draft` | — | admin only, not published |
| `pending` | amber | waiting for the member |
| `confirmed` | cyan | member can make it |
| `declined` | red | member can't, with a required reason |

**Swapping.** When someone declines (or the admin just needs cover), each service
slot roster has a *Swap / assign* control per role. Picking a replacement:

- removes the old assignment and creates a new `pending` one
- notifies the incoming member: "You have been swapped in as <role> … please confirm"
- notifies the outgoing member: "You have been swapped out of <role> …"
- refuses a member who already holds another role in that same service slot

Draft slots can be swapped silently; the notification only fires once the slot is
published.

## Notifications

Announcements are in-app only, stored in the `notification` table. The production
header's notification control shows a count badge for members, and
`/notifications` lists the most recent 50, marking them read on view. Each
notification links through to My Schedule (`/notifications/<id>`). Members only
ever see their own; another member's notification ID returns 404.

## Incident reports

Any member can file a report from **Report an Incident** with a title, priority
(`Low`, `Medium`, `High`, `Critical`), location, description, and an optional
PNG/JPG photo. Priority and location are clear keyboard-accessible radio-card
groups rather than dropdowns. The photo area can open the device camera, capture
a compressed JPEG, preview it, and attach it to the normal protected upload flow;
the native file picker remains the fallback. Members see their own submissions
and can only open their own photos.

Admins triage them at **Incident Reports** (`/admin/incidents`): most urgent
first, with per-priority filters, an open count in the header alert control, and
a resolve/reopen toggle. Resolved reports drop to the bottom and can be hidden
with the resolved filter.

Photos live in `instance/uploads/incidents/` and are served by
`/incidents/photo/<id>`, restricted to the reporter and admins.

## Inventory

`/inventory` (admin only) has summary chips for units tracked, checked out, in
storage, and items needing attention, plus the registry table with a status pill
per row. Admins can add gear inline (name, quantity, status) and change any
item's status from the row itself. A search box filters the table client-side by
name or status.

## Loading screen

`app/static/styles/loader.css` and `app/static/js/loader.js` provide three
distinct loading states:

| Situation | What the user sees |
| --- | --- |
| Hard page load, back/forward, non-dashboard links, form submits | Full-screen overlay with the wordmark and a cyan sweep (minimum 700ms) |
| Moving between dashboard pages (header/drawer links, browser back/forward) | A spinner inside `<main>` only; the production header stays put |
| Signing in | Full-screen overlay only after the credentials are accepted |

**Dashboard navigation is soft.** Internal links fetch the next page and replace
only `<main>`, so the page never reloads. The desktop header and mobile dock
highlight, `<title>`, and history entry update to match. If the session has
expired the response has no `<main>`, and the script falls back to a normal
navigation instead of swapping in a broken page.

**The login form posts through `fetch`** (`forms[data-ajax]`). Members can sign
in with either their permanent member ID or the email saved on their profile. A
rejected sign-in returns 200 with a flash message rather than a redirect, so the
script swaps the error toast in place: the page does not reload, the overlay
never appears, and the typed values stay in the fields. Only an accepted sign-in
(a redirect response) shows the overlay and navigates; it flags the next page so
the overlay does not flash twice.

Add `data-loader-message="..."` to any link or form to customise the overlay
label. A 15-second safety timeout hides the overlay if a navigation never
happens, and `prefers-reduced-motion` swaps the sweep for a static bar.

## Responsive layout

At desktop widths the signed-in product uses the full canvas as a production
workspace with one horizontal header for brand, role-aware destinations, alert
control, signed-in identity, and log-out. At phone and narrow tablet widths it
uses a compact product bar plus a five-item lower dock. Administrators keep Home,
Schedule, Checklist, alerts, and **More**; More opens their role-aware operations
drawer. Members use Home, Schedule, Checklist, alerts, and **Account** instead.
Account opens the shared account page, where members can update their picture,
details, and password or confirm a sign-out. Without JavaScript, the ordinary
server-rendered sidebar remains visible as a complete usable fallback, including
its profile card and labelled sign-out form.

Dashboard content uses touch-sized, compact cards and preserves a useful two-up
status rhythm on phones before stacking only at the smallest widths. Data tables
retain a horizontal scroll container, while the admin and member month calendars
compact their seven-day grids to fit their cards with no nested scroll area.
Saturday is marked in amber and Sunday in rose, with compact coloured service-
slot chips on the month view. `mobile-nav.js` owns the administrator drawer while
`loader.js` enables the compact shell and replaces only `<main>`, preserving
member Account and administrator More soft-navigation state along with in-place
calendar updates.

## Checklist

`/checklist` submits a photo of a completed checklist. The form has six fields:

| Field | Notes |
| --- | --- |
| Operator | Free text, pre-filled with the signed-in member's name |
| Date | Native date picker, defaults to today |
| Location | `COG Dasma`, `COG Silang`, `COG Jabez`, or `COG Trece` |
| System Open | Optional local/PHT time the system was opened |
| System Off | Optional local/PHT time the system was switched off; when both are entered it must be later than System Open |
| Checklist photo | **Required**, PNG/JPG, max 5 MB; use the device camera or choose a file |

Submitting creates a `checklist_report` row; the page then lists the twelve most
recent submissions with a venue pill, System Open/System Off values, and a link
to the photo. No checklist items or tick boxes are recorded — the photo is the
record. The camera button uses browser permission and captures a JPEG into the
same file input the server validates; the native `capture="environment"` picker
is a no-JavaScript/device fallback.

Uploads are stored in `instance/uploads/checklist/` under a random name and are
served through the login-protected route `/checklist/photo/<report_id>`, never
straight from `/static`. Validation runs on both sides:

- the browser checks the MIME type and 5 MB limit as soon as a file is picked
- the server requires a file, rejects anything whose extension or magic bytes
  aren't PNG/JPEG (a text file renamed to `.png` is refused), enforces the 5 MB
  cap, and stores it under a `uuid4` name with `secure_filename` kept only for
  the download name

`MAX_CONTENT_LENGTH` (8 MB) caps the whole request; `MAX_UPLOAD_BYTES` (5 MB)
caps the photo itself. Both live in `config.py`. Location values live in
`LOCATIONS` in `app/forms.py` and `ChecklistReport.VENUES` in the model.

## Interface feedback and motion

StandBy keeps motion tied to an outcome rather than decoration:

- the shared loader gives hard navigations a labelled progress state;
- soft navigation displays a labelled in-main loader while it fetches the next
  page;
- schedule saves, publishes, swaps, and day changes set an `aria-busy` state and
  use the existing toast feedback; and
- `app/static/js/animations.js` gives only newly swapped content and password
  dialogs a short transition. Initial page content does not stagger or animate
  into view.

The signed-in canvas uses two low-contrast, CSS-only blurred light fields to add
depth behind the work surface; they do not add markup, JavaScript animation, or
pointer interaction. Cyan remains the primary action/focus colour, while amber
and red still communicate warning/error states in controls and status. The light
fields become static, and all transitions and JavaScript motion are disabled,
when `prefers-reduced-motion: reduce` is set.

The shared load order lives in `app/templates/partials/scripts.html`: anime.js,
`animations.js`, `toast.js`, globally delegated `schedule.js`, globally
delegated `checklist.js` (shared photo/camera capture), `members.js` (directory
search), `profile.js` (soft-navigation-safe account controls), `logout.js`,
`mobile-nav.js` (administrator More drawer), `stage-scene.js`, any remaining
page scripts (`page_scripts`), and `loader.js` last. `loader.js` marks the
compact shell as JavaScript-ready and synchronizes the member Account link or
administrator More state after soft navigation. The delegated/global scripts are
loaded up front because soft navigation swaps content into `<main>` without
executing fetched document script tags.

## Workspace UI system

Every signed-in page and the sign-in flow load
`app/static/styles/refinement.css` and then
`app/static/styles/workspace.css` after their existing feature styles. The final
workspace layer gives the product its full-canvas production workspace, compact
horizontal desktop header, shared dark surfaces, controls, tables, responsive
layouts, focus treatment, loading feedback, and reduced-motion behavior.

The interface follows a small set of rules:

- each page starts with one specific title and a short supporting sentence;
- the overview is a practical production board: a linked four-metric strip,
  next service, incident queue, live crew attendance, readiness metrics, and
  satellite checklist status;
- desktop panels use a compact 10px radius and nested controls use 6px so the
  hierarchy remains clear without excessive rounding;
- the primary cyan accent identifies active navigation, focus, and the main
  call to action, while amber/red are reserved for actual state;
- tabs, metric cards, forms, and tables use meaningful labels and tabular
  numerals where values are compared; and
- decorative serial codes, redundant kickers, fake counters, and italic-only
  labels are intentionally omitted; the only atmospheric treatment is the
  low-contrast CSS light field behind signed-in work surfaces.

Photography remains only where it supports orientation and identity in the
sign-in flow; signed-in operational pages prioritize the current work and data.

## Design tokens

Colours and surfaces come from `app/static/styles/palette.css`, which every
template loads before its page stylesheet. Reference the tokens rather than
literal hex values when adding styles. The complete responsive, WCAG contrast,
and dark-mode token contract is in [`docs/design-system.md`](docs/design-system.md).

| Token | Value | Used for |
| --- | --- | --- |
| `--primary` | `#00E5FF` | active nav item, progress bars, focus rings, login button |
| `--secondary` | `#FF3366` | flagged gear, error toasts |
| `--tertiary` | `#FF9900` | warning toasts |
| `--neutral` | `#0B0D14` | page background |
| `--bg-sidebar` | `#07080F` | mobile navigation drawer and fallback sidebar |
| `--bg-card` | `#11141D` | solid equipment-bay cards and banner |
| `--bg-inner` | `#181D28` | inputs, table headings, and nested controls |
| `--ink` / `--ink-muted` | `#E9ECF5` / `#B7BECE` | body and AAA-capable secondary text |

Accent tints are derived from the established primary, secondary, and tertiary
colours for status only; primary surfaces are opaque rather than glass. Typography
uses Plus Jakarta Sans throughout; figures use tabular numerals when comparison
matters, without decorative monospace labels.

## Starting over with clean data

Wipe every row and every uploaded photo (schema and migrations stay put):

```powershell
flask --app run.py reset-db            # asks before deleting anything
flask --app run.py reset-db --yes      # skip the prompt, for scripting
```

It prints what it is about to delete first, per table plus a photo count, and
does nothing if you answer no or the database is already empty. Uploaded
checklist and incident photos are removed too — pass `--keep-uploads` to leave
them on disk. Primary keys restart at 1, so a fresh database looks exactly like
a first install.

`reset-db` does not touch the schema. To rebuild the database file itself:

```powershell
Remove-Item instance\standby.db
flask --app run.py db upgrade
```


## Accounts

There is no public registration page. Accounts come from the CLI, one at a time:

```powershell
flask --app run.py create-user --admin    # administrator
flask --app run.py create-user            # member
```

Each command prompts for graduation year, first name, last name, email,
**satellite**, and a password. Press **Enter** at the password prompt to use the
temporary `member12345` password without a repeat prompt; type a custom password
(at least 8 characters) and StandBy asks you to confirm it. After an account is
created, the CLI prints a clear credential receipt with its member ID, name,
satellite, and password.

StandBy issues permanent IDs as `YYYY-S-NNNN`: graduation year, satellite code,
and that satellite's next four-digit number for the year. The codes are Dasma
`1`, Silang `2`, Jabez `3`, and Trece `4`. Each graduation year and satellite
has its own sequence shared by members and administrators; for example, the
first 2025 Dasma account is `2025-1-0001`, while the first 2025 Silang account
is `2025-2-0001`. `0000` is reserved and cannot be issued; issued numbers are
not recycled after an account is removed. To skip the prompts — handy for scripts
or a throwaway test pair — pass the values as flags:

```powershell
flask --app run.py create-user --admin `
  --graduation-year 2025 --first-name Joshua --last-name Cruz `
  --email joshua@example.com --location "COG Dasma" --password admin12345

flask --app run.py create-user `
  --graduation-year 2025 --first-name Test --last-name Member `
  --email member@example.com --location "COG Silang" --password member12345
```

Invalid graduation years, duplicate emails, exhausted ID sequences, and passwords under 8 characters are rejected.
Accounts created with `create-user` are flagged like the admin page's: the member
is asked to choose their own password on first sign-in. Pass `--no-force-change`
to keep the password exactly as given. `create-admin` preserves a custom password
as the bootstrap password; pressing Enter to use `member12345` marks that default
as temporary and requires a change on first sign-in.

Sign in at `/` with the member ID and password. Admins land on the ops overview;
members land on My Overview, with My Schedule one click away in the Personal nav.
