# Park Cleanup & Environmental Awareness Website

A university assignment project that uses technology to record park
cleanup activities, monitor environmental cleanliness, visualize
progress, and promote environmental awareness.

**Core workflow:** Cleanup → Record → Store → Analyze → Visualize → Educate

> **Project status:** The Phase 1 MVP is built and works locally.
> Hosting, the cleanliness scoring method and team member details are
> still to be confirmed (see [Open Items](#8-open-items)).

## 1. What the Website Does

| Page | What it shows | Who can use it |
|---|---|---|
| **Dashboard** (`/`) | Five key statistics and three charts, all calculated from the stored records | Everyone |
| **Records** (`/records`) | A table of every cleanup session, including each session's total weight, with search and filters by park area and date | Everyone can view; team members can edit and delete |
| **Add / Edit Record** (`/records/new`) | A form for entering a cleanup session, and for adding a new park area | Team members only |
| **Map** (`/map`) | A map of Peninsular (West) Malaysia, centred on the MMU campus, with pins for problems found in the area (litter, damaged facilities, bin problems, standing water). Solved pins show before and after photos | Everyone can view, report a problem with a photo, and flag a pin; team members manage pins |
| **Waste Guide** (`/guide`) | Waste separation by category, Malaysian recycling bin colours, why litter matters, everyday tips and cleanup safety | Everyone |
| **About Us** (`/about`) | Project background, objectives, team roles, and a list of completed cleanups taken from the records | Everyone |
| **Team Login** (`/login`) | Sign-in for team members | Team members |
| **Reports** (`/map/reports`) | Pins that visitors flagged, with the reasons. Team members keep or delete them | Team members only |

### Dashboard statistics

Calculated from the stored records each time the page loads, so they
are never entered by hand:

- Total cleanup sessions
- Total waste collected (kg)
- Total items collected
- Total volunteers (summed across all sessions)
- Average cleanliness score (out of 10)

### Charts

1. **Waste collected per session (kg)**: bar chart
2. **Waste by category, all sessions (kg)**: plastic, paper, metal and other
3. **Cleanliness score before each cleanup (1–10)**: line chart

The dashboard also reminds readers that less rubbish collected does not
by itself prove an area is cleaner: volunteer numbers, duration,
weather, location and area size also affect the results.

### Map

- Anyone can report a problem with a photo and a location, without an
  account. Reports appear on the map straight away.
- A report needs a photo, a type (litter, damaged facilities, bin problem,
  standing water or drainage), a short description, and a location inside
  the map area (Peninsular Malaysia, set by `MAP_BOUNDS` in
  `app.py`). On a phone, the photo field opens the camera and the location
  fills in automatically; otherwise tap the map to place the pin.
- Status is **Unsolved**, **Pending** (the team cannot solve it, or someone
  else must) or **Solved**. A pin cannot be marked Solved without an
  after photo.
- Anyone can flag a pin with a reason. A pin with 3 flags is hidden until a
  team member reviews it on the Reports page. Each visitor can flag a pin
  once.
- Limits: 10 reports per hour for each network address. Photos are shrunk
  and their location data (EXIF) is removed on upload.
- Map tiles come from OpenStreetMap through Leaflet, which is free and
  needs no account or API key.

### Security

- Visitors can read everything without logging in. Only team members
  can add, edit or delete records and areas.
- There is no public sign-up. Team accounts are created from the
  command line (see [Setup](#3-setup-and-running-locally)).
- Passwords are stored only as hashes (`werkzeug.security`).
- Every form is protected against cross-site request forgery
  (Flask-WTF `CSRFProtect`).
- All database queries use parameters, and form input is validated on
  the server (for example, dates cannot be in the future and scores must
  be 1–10).
- The `SECRET_KEY` comes from an environment variable, or is generated
  once and kept in `instance/`, which is not committed to Git.

## 2. Technology Stack

| Part | Choice | Reason |
|---|---|---|
| Backend | Python + Flask | Simple and beginner-friendly |
| Database | SQLite | A single file, no database server to install |
| Frontend | HTML + Jinja templates + Bootstrap 5 | No separate JavaScript framework, works on phones |
| Charts | Chart.js | Easy bar and line charts |
| Map | Leaflet + OpenStreetMap | Free, no API key |
| Login | Flask-Login + Flask-WTF | Session login and CSRF protection |

Bootstrap and Chart.js are loaded from a CDN, so the pages need an
internet connection to look right.

## 3. Setup and Running Locally

You need **Python 3.10 or newer**.

### 3.1 Install

```bash
git clone https://github.com/dinotan279/Park-Cleanup-Environmental-Awareness-Website.git
cd Park-Cleanup-Environmental-Awareness-Website

python -m venv .venv
# macOS / Linux:
source .venv/bin/activate
# Windows (PowerShell):
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 3.2 Create a team account

```bash
flask --app app create-user <username>
```

You will be asked to type a password twice. It must be at least 8
characters. Repeat this for each team member.

The command also prints a **recovery code** (like `K7Q2-M9XD-4TRB-HW3F`).
Give it to that team member. It is shown only once and stored only as a
hash. If they forget their password they use **Forgot password?** on the
login page: username + recovery code + a new password. That code then
stops working and a new one is shown, so they must save the new one.

To create many accounts at once, put one username per line in a text
file (`#` starts a comment) and run:

```bash
flask --app app create-users members.txt
```

Each new account gets a random temporary password and a recovery code,
printed once. Share each line privately. Members should first use
**Forgot password?** with their recovery code to choose their own
password. Do not commit the file or the printed list.

If someone loses both password and code, an admin (anyone with console
access to the server) can fix it:

```bash
flask --app app reset-password <username>   # sets a new password and prints a new code
flask --app app recovery-code <username>    # only issues a new code (also for accounts made before this feature)
```

The database (`instance/park.db`) and its tables are created
automatically the first time any `flask --app app` command runs.

### 3.3 Run the website

```bash
flask --app app run
```

Open <http://127.0.0.1:5000> in your browser. Log in with **Team
login**, then use **Add record**. Add a park area first with the
**New area** box at the top of the form.

To run the tests (they use a temporary database, not your records):

```bash
python -m unittest discover -s tests -v
```

### 3.4 Before putting the site online

- Set a `SECRET_KEY` environment variable on the server instead of
  relying on the generated file.
- Do not run with debug mode on, and do not use `flask run` in
  production. Use a production server such as Gunicorn or Waitress.
- Serve the site over HTTPS.
- Choose a host with persistent storage, otherwise the SQLite file may be
  lost when the server restarts.

## 4. Project Structure

```
app.py              Flask application: routes, validation, login, statistics
schema.sql          Database tables (run automatically on startup)
requirements.txt    Python packages
DESIGN.md           Tech stack, ERD and schema design notes (in Chinese)
templates/
  base.html         Shared layout and navigation bar
  dashboard.html    Statistics and charts
  records.html      Records table with edit and delete buttons
  record_form.html  Add / edit record form, and add-area form
  guide.html        Waste separation guide and environmental tips
  about.html        About Us
  login.html        Team login
  map.html          Map of reported problems
  issue_edit.html   Change a pin's status and photos (team members)
  reports.html      Flagged pins to review (team members)
static/map.js       Map behaviour: pins, filters, popups, report form
instance/           Created at runtime: park.db and secret_key (not in Git)
```

## 5. Database

Five tables. The full design and ERD are in [DESIGN.md](DESIGN.md).

| Table | Purpose |
|---|---|
| `user` | Team member accounts: `user_id`, `username`, `password_hash` |
| `area` | Park areas: `area_id`, `name` (unique) |
| `cleanup_record` | One row per cleanup session, linked to an `area` |
| `record_photo` | Before and after photos of a cleanup session |
| `issue` | A problem reported on the map: type, status, description, latitude, longitude, photos, hidden flag |
| `issue_flag` | A visitor's flag on a pin, with the reason (one per visitor per pin) |

**`cleanup_record` fields:**

| Field | Description | Required |
|---|---|---|
| `area_id` | Area that was cleaned (foreign key to `area`) | Yes |
| `cleanup_date` | Date, `YYYY-MM-DD`, not in the future | Yes |
| `volunteers` | Number of participants, at least 1 | Yes |
| `total_items` | Number of rubbish items collected | Yes |
| `plastic_weight`, `paper_weight`, `metal_weight`, `other_weight` | Weight of each waste type in kg, default 0 | Yes |
| `cleanliness_score` | Rated 1–10 **before** cleaning starts | Yes |
| `weather` | Sunny / Cloudy / Rainy | No |
| `ground_condition` | Dry / Wet | No |
| `notes` | Extra observations, up to 1000 characters | No |

**Design decisions:**

- Total weight is not stored. It is always the sum of the four category
  weights, so the numbers can never disagree.
- Areas have their own table so the same place cannot be entered with
  different spellings.
- Educational content is written directly in the pages, so there is no
  `EnvironmentalContent` table.

## 6. Feature Progress

### Phase 1: Minimum Viable Product

- [x] Dashboard / Homepage
- [x] Add cleanup records
- [x] View cleanup records
- [x] Edit cleanup records
- [x] Delete cleanup records
- [x] Store cleanup data in a database (SQLite)
- [x] Automatically calculate dashboard statistics
- [x] Display at least 2–3 useful charts (three charts)
- [x] Environmental information and waste separation guide
- [x] About Us page
- [x] Team login, so only team members can change data (moved here from
      Phase 3 because the site will be public)

### Phase 2: Additional Features

- [x] Search cleanup records (area name and notes)
- [x] Filter records by date
- [x] Filter records by park area
- [x] Waste category statistics (category chart on the dashboard)
- [ ] Cleanliness comparison between areas
- [x] Upload cleanup photos
- [ ] Responsive layout improvements (Bootstrap gives a basic mobile
      layout already)
- [ ] Rename or delete park areas
- [ ] Admin dashboard or content management

### Phase 3: Optional / Advanced Features

- [x] Interactive park map (reported problems, photos, flagging)
- [ ] User roles (all team members currently have the same access, and all count as admins)
- [ ] Volunteer registration
- [x] Public feedback (visitors can report problems and flag pins)
- [ ] Environmental article management
- [x] Before-and-after photo comparison

## 7. Team Workstreams

| Workstream | Main responsibilities |
|---|---|
| Central Planning / Project Information | Assignment requirements, feature decisions, scope, progress tracking, coordination |
| Frontend Development | UI/UX, page layouts, navigation, responsive design, chart presentation |
| Backend Development | Application logic, CRUD operations, validation, statistics, database integration |
| Database Design | Tables, fields, data types, keys, relationships, ERD, normalization |

## 8. Open Items

- [ ] Check the build against the assignment requirements and marking
      rubric
- [ ] Final website name
- [ ] Check on the hosted site that each visitor has a different network address (the report limit and one-flag-per-visitor rule depend on it)
- [ ] Check the map boundary and centre against the real area (`MAP_BOUNDS`, `MAP_CENTER` in `app.py`)
- [ ] Target park and the areas to record
- [ ] Confirm the cleanliness scoring method (a proposed 1–10 scale is
      in [DESIGN.md](DESIGN.md#清洁度评分建议未确认))
- [ ] Agree a consistent waste weighing and counting method
- [x] Add team member names to the About Us page
      (`templates/about.html`), with each member's permission
- [x] Choose a hosting platform with persistent storage: PythonAnywhere
      free tier (keeps files, HTTPS included, no cost)
- [x] Automated tests (`tests/test_app.py`)
- [x] Final colour palette and visual design (see
      [DESIGN-SPEC.md](DESIGN-SPEC.md))

## 9. Interpreting the Data

A decrease in rubbish collected does not automatically prove that an
area has become cleaner. Results are also affected by cleanup duration,
volunteer numbers, weather, location and the size of the area covered.
The team should record sessions in a consistent way, for example by
scoring cleanliness before cleaning starts and weighing each waste
category the same way every time.

## 10. Project Summary

> We use technology to collect environmental data, visualize cleanup
> progress, and promote environmental awareness.
