# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
- **General public / park visitors:** read everything, and (once the map exists) report issues with photos and flag inappropriate pins, all without an account. They come to see the real litter problems the area faces and what the team has done about them.
- **Team members (university group):** log cleanup sessions, edit and delete records, add park areas, upload before/after photos. Sign-in only; no public sign-up.
- **Markers (teachers):** assess the assignment. A strong first impression matters, but the site is built for the public and the team, not as a marking aid.

## Product Purpose
A park cleanup and environmental awareness website. It records cleanup sessions, stores them, computes statistics, visualizes progress, and educates visitors. Core workflow: Cleanup → Record → Store → Analyze → Visualize → Educate.

Success: visitors see the actual problems parks face and the team's contribution, and the data stays credible. The project is a university assignment first, intended to move to real public use afterwards.

## Positioning
Every number is computed from the team's own recorded cleanups, with real before/after photos, not generic environmental claims. The site is honest that less rubbish collected does not by itself prove an area is cleaner.

## Operating Context
- Cleanliness is scored 1–10 before cleaning starts; waste is counted in items by category (plastic, paper, metal, other).
- Flask + Jinja + SQLite + Bootstrap 5 + Chart.js. Branch `ui-redesign` is a UI redesign in progress (see DESIGN-SPEC.md).
- Malaysian context: the waste guide uses Malaysian recycling bin colours.

## Capabilities and Constraints
- Pages: Dashboard (4 stats, 3 charts, photo strip), Records (search/filter), Add/Edit Record, Waste Guide, About Us, Team Login.
- Public reads everything; only team members write. Total items is never stored, always summed from categories.
- Hosting, final site name, target park and areas, cleanliness scoring method, and team member names are undecided.
- Planned, not yet built: a `/map` page of reported problems. Decided by the team:
  - Pin types: litter on the ground, damaged facilities, bin problems, standing water/drainage. Statuses: Unsolved, Pending (cannot be solved or waiting on someone else), Solved (Solved pins carry before/after photos).
  - Anyone can report an issue with a photo, no account needed. Reports go live immediately; there is no pre-moderation.
  - Any visitor can flag a pin ("Report this", with a reason). Flags are handled afterwards by logged-in team members, who count as admins; there is no separate admin role. A pin is auto-hidden after 3 flags until a team member reviews it (confirmed).
  - Team members (3–5 people) can edit status, add after photos, and delete.
  - Map area: centred on MMU Cyberjaya campus, covering roughly all of Cyberjaya and Putrajaya. Reports outside that area are rejected. Exact bounds are to be set at build time.
  - Internet is always required to use the site, so no offline mode.
  - Abuse controls stay free: submission rate limits, photo size limits, EXIF stripping, a "no faces or number plates" notice. Moderation queue is in-site, no email.
  - Not in scope: comments, routing, public accounts.
- Budget: zero. The team will not spend money on the site, so every part must use a free option.
- Hosting decision: PythonAnywhere free tier (persistent files, automatic HTTPS, `<username>.pythonanywhere.com` address). Supersedes the open hosting item in the README.
- Map decision, if built: Leaflet + OpenStreetMap tiles (free, no API key, keep the "© OpenStreetMap" attribution). No Google Maps.
- Field entry for map issues, if built: photo from the phone camera or gallery (no `capture` attribute, which skips the gallery and fails without camera permission) plus browser Geolocation to fill coordinates, with manual pin placement as fallback when permission is denied. Do not rely on photo EXIF for location.
- Existing `DESIGN.md` is the Chinese-language tech/ERD design note, not a visual design file.

## Evidence on Hand
- Real cleanup records and uploaded photos live in `instance/` (not committed). No testimonials, partner organizations, or external statistics exist; do not invent them.

## Product Principles
1. Show real data, never fabricated impact.
2. Be honest about what the numbers do and do not prove.
3. Public reading and reporting are frictionless; changing or deleting records is for the logged-in team only.
4. Make the problem visible first, then the team's contribution.

## Accessibility & Inclusion
English only. WCAG AA: contrast, keyboard operation, and readable on phones.
