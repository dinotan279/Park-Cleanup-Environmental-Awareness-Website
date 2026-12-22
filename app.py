import hashlib
import math
import os
import re
import secrets
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import click
from flask import (Flask, abort, current_app, flash, g, jsonify, make_response, redirect,
                   render_template, request, send_from_directory, url_for)
from flask_login import (LoginManager, UserMixin, current_user, login_required, login_user,
                         logout_user)
from flask_wtf import CSRFProtect
from PIL import Image, ImageOps
from werkzeug.security import check_password_hash, generate_password_hash

PHOTO_KINDS = ("before", "after")
ITEM_FIELDS = ("plastic_items", "paper_items", "metal_items", "other_items")
WEATHER = ("Sunny", "Cloudy", "Rainy")
GROUND = ("Dry", "Wet")


CATEGORIES = {
    "litter": "Litter on the ground",
    "damage": "Damaged facilities",
    "bin": "Bin problem",
    "water": "Standing water or drainage",
}
STATUSES = {"unsolved": "Unsolved", "pending": "Pending", "solved": "Solved"}
FLAG_REASONS = {
    "image": "Inappropriate image",
    "spam": "Spam",
    "location": "Wrong location",
    "other": "Other",
}
# The map covers Peninsular (West) Malaysia; it opens centred on the MMU campus.
MAP_BOUNDS = {"south": 1.15, "north": 6.80, "west": 99.55, "east": 104.65}
MAP_CENTER = (2.9283, 101.6419)  # MMU Cyberjaya campus
FLAGS_TO_HIDE = 3
REPORTS_PER_HOUR = 10


class User(UserMixin):
    def __init__(self, row):
        self.id = str(row["user_id"])
        self.username = row["username"]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# Recovery codes: 16 characters, no look-alikes (no 0/O, 1/I/L), about 79 bits.
RECOVERY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
NO_RECOVERY_CODE = generate_password_hash("no-recovery-code")  # checked when the user is unknown


def new_recovery_code():
    """A fresh code such as K7Q2-M9XD-4TRB-HW3F. Shown once, stored only as a hash."""
    groups = ("".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(4)) for _ in range(4))
    return "-".join(groups)


def normalize_recovery_code(text):
    return "".join(ch for ch in text.upper() if ch.isalnum())


def set_recovery_code(db, username):
    """Give a user a new recovery code and return it. Caller commits."""
    code = new_recovery_code()
    db.execute("UPDATE user SET recovery_hash = ? WHERE username = ?",
               (generate_password_hash(normalize_recovery_code(code)), username))
    return code


def load_secret_key(instance_path):
    """Use the SECRET_KEY environment variable, or a key kept in instance/."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    key_file = Path(instance_path) / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
    return key_file.read_text()


def parse_record(form, area_ids):
    """Check the submitted form. Return (values, errors)."""
    values, errors = {}, []

    def whole_number(name, label, low, high, default=""):
        try:
            number = int(form.get(name) or default)
        except ValueError:
            number = None
        if number is None or not low <= number <= high:
            errors.append(f"{label} must be a whole number from {low} to {high}.")
        values[name] = number

    try:
        values["area_id"] = int(form.get("area_id", ""))
    except ValueError:
        values["area_id"] = None
    if values["area_id"] not in area_ids:
        errors.append("Choose an area.")

    try:
        day = date.fromisoformat(form.get("cleanup_date", ""))
        if day > date.today():
            errors.append("Cleanup date cannot be in the future.")
        values["cleanup_date"] = day.isoformat()
    except ValueError:
        errors.append("Enter a valid cleanup date.")

    whole_number("volunteers", "Volunteers", 1, 10000)
    whole_number("cleanliness_score", "Cleanliness score", 1, 10)

    for name in ITEM_FIELDS:
        whole_number(name, name.replace("_", " ").capitalize(), 0, 100000, default=0)

    for name, allowed in (("weather", WEATHER), ("ground_condition", GROUND)):
        choice = form.get(name) or None
        if choice is not None and choice not in allowed:
            errors.append(f"Invalid {name.replace('_', ' ')}.")
        values[name] = choice

    values["notes"] = form.get("notes", "").strip()[:1000] or None
    return values, errors


def read_photo(upload):
    """Return a resized copy of an uploaded image, or None if it cannot be used."""
    try:
        with Image.open(upload.stream, formats=("JPEG", "PNG", "WEBP")) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    image.thumbnail((1600, 1600))
    image.info = {}  # drop metadata such as GPS location
    return image


def save_issue_photo(image):
    """Shrink and save a map photo. Return the new file name."""
    image.thumbnail((1280, 1280))
    filename = f"{uuid.uuid4().hex}.jpg"
    image.save(Path(current_app.config["UPLOAD_FOLDER"]) / filename, "JPEG", quality=80)
    return filename


def reporter_id():
    """A salted hash of the visitor's network address. Used only for limits, never shown."""
    address = request.remote_addr or "unknown"
    salt = current_app.config["SECRET_KEY"]
    return hashlib.sha256(f"{salt}:{address}".encode()).hexdigest()[:32]


def parse_issue(form):
    """Check a submitted map report. Return (values, errors)."""
    values, errors = {}, []
    category = form.get("category", "")
    if category not in CATEGORIES:
        errors.append("Choose what kind of problem it is.")
    values["category"] = category

    description = " ".join(form.get("description", "").split())
    if not 3 <= len(description) <= 500:
        errors.append("Describe the problem in 3 to 500 characters.")
    values["description"] = description[:500]

    try:
        lat, lng = float(form.get("lat", "")), float(form.get("lng", ""))
    except ValueError:
        lat = lng = math.nan
    if not (math.isfinite(lat) and math.isfinite(lng)):
        errors.append("Choose the location on the map.")
    elif not (MAP_BOUNDS["south"] <= lat <= MAP_BOUNDS["north"]
              and MAP_BOUNDS["west"] <= lng <= MAP_BOUNDS["east"]):
        errors.append("The location must be inside the map area (Peninsular Malaysia).")
    values["lat"], values["lng"] = lat, lng
    return values, errors


def photos_for(record_id):
    rows = get_db().execute(
        "SELECT kind, filename FROM record_photo WHERE record_id = ?", (record_id,)
    ).fetchall()
    return {row["kind"]: row["filename"] for row in rows}


def delete_photo_files(filenames):
    for filename in filenames:
        (Path(current_app.config["UPLOAD_FOLDER"]) / filename).unlink(missing_ok=True)


def all_sessions():
    """Every cleanup record with its area name, oldest first."""
    return get_db().execute(
        """SELECT r.*, a.name AS area_name
           FROM cleanup_record r JOIN area a USING (area_id)
           ORDER BY r.cleanup_date, r.record_id"""
    ).fetchall()


def session_items(sessions):
    """Total number of items collected in each session."""
    return [sum(s[field] for field in ITEM_FIELDS) for s in sessions]


def count_waste_by_item(db):
    """Move a database made when waste was weighed in kg over to item counts.

    Kilograms cannot be turned into items, so the old item total is kept under "other".
    """
    columns = {r["name"] for r in db.execute("PRAGMA table_info(cleanup_record)")}
    if "plastic_weight" not in columns:
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        for field in ITEM_FIELDS:
            db.execute(f"ALTER TABLE cleanup_record ADD COLUMN {field} "
                       f"INTEGER NOT NULL DEFAULT 0 CHECK ({field} >= 0)")
        db.execute("UPDATE cleanup_record SET other_items = total_items")
        for old in ("total_items", "plastic_weight", "paper_weight", "metal_weight",
                    "other_weight"):
            db.execute(f"ALTER TABLE cleanup_record DROP COLUMN {old}")


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    Path(app.instance_path).mkdir(exist_ok=True)
    app.config["DATABASE"] = str(Path(app.instance_path) / "park.db")
    app.config["SECRET_KEY"] = load_secret_key(app.instance_path)
    if test_config:
        app.config.update(test_config)
    # Photos are kept next to the database, outside Git.
    app.config.setdefault("UPLOAD_FOLDER", str(Path(app.config["DATABASE"]).parent / "uploads"))
    Path(app.config["UPLOAD_FOLDER"]).mkdir(exist_ok=True)
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

    @app.errorhandler(413)
    def upload_too_large(_error):
        if request.path.startswith("/map/"):
            flash("The photo is too large. Photos must be under 20 MB.", "danger")
            return redirect(url_for("issue_map"))
        flash("Photos are too large. The two together must be under 20 MB.", "danger")
        return redirect(request.path)

    CSRFProtect(app)
    login_manager = LoginManager(app)
    login_manager.login_view = "login"
    app.teardown_appcontext(close_db)

    with app.app_context():
        schema = Path(app.root_path) / "schema.sql"
        db = get_db()
        db.executescript(schema.read_text(encoding="utf-8"))
        # Databases made before Forgot password existed lack this column.
        if "recovery_hash" not in {r["name"] for r in db.execute("PRAGMA table_info(user)")}:
            db.execute("ALTER TABLE user ADD COLUMN recovery_hash TEXT")
            db.commit()
        count_waste_by_item(db)

    @login_manager.user_loader
    def load_user(user_id):
        row = get_db().execute("SELECT * FROM user WHERE user_id = ?", (user_id,)).fetchone()
        return User(row) if row else None

    @app.route("/")
    def dashboard():
        # All totals are calculated from the stored records.
        sessions = all_sessions()
        items = session_items(sessions)
        totals = {
            "sessions": len(sessions),
            "items": sum(items),
            "volunteers": sum(s["volunteers"] for s in sessions),
            "score": (
                sum(s["cleanliness_score"] for s in sessions) / len(sessions)
                if sessions else None
            ),
        }
        charts = {
            "labels": [
                [(lambda d: f"{d.day} {d:%b %Y}")(date.fromisoformat(s["cleanup_date"])),
                 s["area_name"]]
                for s in sessions
            ],
            "items": items,
            "scores": [s["cleanliness_score"] for s in sessions],
            "categories": [field.split("_")[0].capitalize() for field in ITEM_FIELDS],
            "categoryItems": [sum(s[field] for s in sessions) for field in ITEM_FIELDS],
        }
        # Photos of the 10 most recent cleanups that have any.
        photo_rows = get_db().execute(
            """SELECT r.record_id, r.cleanup_date, a.name AS area_name, p.kind, p.filename
               FROM record_photo p
               JOIN cleanup_record r USING (record_id)
               JOIN area a USING (area_id)
               WHERE r.record_id IN (
                   SELECT record_id FROM cleanup_record
                   WHERE record_id IN (SELECT record_id FROM record_photo)
                   ORDER BY cleanup_date DESC, record_id DESC
                   LIMIT 10)
               ORDER BY r.cleanup_date DESC, r.record_id DESC"""
        ).fetchall()
        gallery = {}
        for row in photo_rows:
            day = date.fromisoformat(row["cleanup_date"])
            cleanup = gallery.setdefault(row["record_id"], {
                "record_id": row["record_id"], "date": f"{day.day} {day:%b %Y}",
                "area": row["area_name"], "photos": {},
            })
            cleanup["photos"][row["kind"]] = row["filename"]
        open_issues = get_db().execute(
            "SELECT COUNT(*) FROM issue WHERE hidden = 0 AND status != 'solved'"
        ).fetchone()[0]
        return render_template(
            "dashboard.html", center=MAP_CENTER, open_issues=open_issues, totals=totals, charts=charts,
            gallery=list(gallery.values()), photo_kinds=PHOTO_KINDS,
        )

    @app.route("/guide")
    def guide():
        total_items = sum(session_items(all_sessions()))
        return render_template("guide.html", total_items=total_items)

    @app.route("/about")
    def about():
        return render_template("about.html")

    @app.route("/records")
    def records():
        db = get_db()
        areas = db.execute("SELECT * FROM area ORDER BY name").fetchall()
        filters, conditions, params = {}, [], []

        text = request.args.get("q", "").strip()[:100]
        if text:
            filters["q"] = text
            # instr, not LIKE, so that % and _ are searched for as ordinary characters.
            conditions.append(
                "(instr(lower(a.name), lower(?)) OR instr(lower(coalesce(r.notes, '')), lower(?)))"
            )
            params += [text, text]

        area_id = request.args.get("area_id", type=int)
        if area_id in {a["area_id"] for a in areas}:
            filters["area_id"] = area_id
            conditions.append("r.area_id = ?")
            params.append(area_id)

        for name, comparison, label in (("from", ">=", "From"), ("to", "<=", "To")):
            value = request.args.get(name, "")
            if not value:
                continue
            try:
                day = date.fromisoformat(value).isoformat()
            except ValueError:
                flash(f"{label} date is not a valid date, so it was ignored.", "danger")
                continue
            filters[name] = day
            conditions.append(f"r.cleanup_date {comparison} ?")
            params.append(day)

        if "from" in filters and "to" in filters and filters["from"] > filters["to"]:
            flash("The From date is after the To date.", "danger")

        where = "WHERE " + " AND ".join(conditions) if conditions else ""
        rows = db.execute(
            f"""SELECT r.*, a.name AS area_name,
                       r.plastic_items + r.paper_items + r.metal_items + r.other_items
                           AS total_items,
                       (SELECT COUNT(*) FROM record_photo p WHERE p.record_id = r.record_id)
                           AS photo_count
                FROM cleanup_record r JOIN area a USING (area_id)
                {where}
                ORDER BY r.cleanup_date DESC, r.record_id DESC""",
            params,
        ).fetchall()
        total = db.execute("SELECT COUNT(*) FROM cleanup_record").fetchone()[0]
        return render_template(
            "records.html", records=rows, areas=areas, filters=filters, total=total
        )

    def find_record(record_id):
        row = get_db().execute(
            "SELECT * FROM cleanup_record WHERE record_id = ?", (record_id,)
        ).fetchone()
        if row is None:
            abort(404)
        return row

    def record_form(record_id=None):
        """Show and save the form. record_id is None when adding a new record."""
        db = get_db()
        saved = {}
        if record_id is not None:
            row = find_record(record_id)
            saved = {key: row[key] for key in row.keys() if row[key] is not None}
        areas = db.execute("SELECT * FROM area ORDER BY name").fetchall()

        if request.method == "POST":
            values, errors = parse_record(request.form, {a["area_id"] for a in areas})
            images = {}
            for kind in PHOTO_KINDS:
                upload = request.files.get(f"{kind}_photo")
                if upload and upload.filename:
                    images[kind] = read_photo(upload)
                    if images[kind] is None:
                        errors.append(f"{kind.capitalize()} photo must be a JPG, PNG or WEBP image.")
            if not errors:
                old_photos = photos_for(record_id) if record_id is not None else {}
                unused = []
                with db:
                    if record_id is None:
                        columns = ", ".join(values)
                        marks = ", ".join("?" for _ in values)
                        saved_id = db.execute(
                            f"INSERT INTO cleanup_record ({columns}) VALUES ({marks})",
                            list(values.values()),
                        ).lastrowid
                    else:
                        saved_id = record_id
                        changes = ", ".join(f"{column} = ?" for column in values)
                        db.execute(
                            f"UPDATE cleanup_record SET {changes} WHERE record_id = ?",
                            [*values.values(), record_id],
                        )
                    for kind in PHOTO_KINDS:
                        if kind in images:
                            filename = f"{uuid.uuid4().hex}.jpg"
                            images[kind].save(
                                Path(app.config["UPLOAD_FOLDER"]) / filename, "JPEG", quality=85
                            )
                            db.execute(
                                "INSERT OR REPLACE INTO record_photo VALUES (?, ?, ?)",
                                (saved_id, kind, filename),
                            )
                        elif request.form.get(f"remove_{kind}"):
                            db.execute(
                                "DELETE FROM record_photo WHERE record_id = ? AND kind = ?",
                                (saved_id, kind),
                            )
                        else:
                            continue
                        if kind in old_photos:
                            unused.append(old_photos[kind])
                delete_photo_files(unused)
                flash("Record added." if record_id is None else "Record updated.", "success")
                return redirect(url_for("records"))
            for error in errors:
                flash(error, "danger")

        return render_template(
            "record_form.html", record_id=record_id, areas=areas,
            values=request.form if request.method == "POST" else saved,
            weather=WEATHER, ground=GROUND, item_fields=ITEM_FIELDS,
            today=date.today().isoformat(), photo_kinds=PHOTO_KINDS,
            photos=photos_for(record_id) if record_id is not None else {},
        )

    @app.route("/records/<int:record_id>/photos")
    def record_photos(record_id):
        record = get_db().execute(
            """SELECT r.record_id, r.cleanup_date, a.name AS area_name
               FROM cleanup_record r JOIN area a USING (area_id)
               WHERE r.record_id = ?""",
            (record_id,),
        ).fetchone()
        if record is None:
            abort(404)
        return render_template(
            "photos.html", record=record, photos=photos_for(record_id), photo_kinds=PHOTO_KINDS
        )

    @app.route("/photos/<filename>")
    def photo(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.route("/records/new", methods=["GET", "POST"])
    @login_required
    def add_record():
        return record_form()

    @app.route("/records/<int:record_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_record(record_id):
        return record_form(record_id)

    @app.route("/records/<int:record_id>/delete", methods=["POST"])
    @login_required
    def delete_record(record_id):
        find_record(record_id)
        filenames = photos_for(record_id).values()
        db = get_db()
        with db:
            db.execute("DELETE FROM cleanup_record WHERE record_id = ?", (record_id,))
        delete_photo_files(filenames)
        flash("Record deleted.", "success")
        return redirect(url_for("records"))

    @app.route("/areas/new", methods=["POST"])
    @login_required
    def add_area():
        name = " ".join(request.form.get("name", "").split())[:100]
        db = get_db()
        error = area_id = None
        if not name:
            error = "Enter an area name."
        elif db.execute("SELECT 1 FROM area WHERE lower(name) = lower(?)", (name,)).fetchone():
            error = "That area already exists."
        else:
            with db:
                area_id = db.execute("INSERT INTO area (name) VALUES (?)", (name,)).lastrowid
        # The record form adds areas in the background, so what has been typed stays on the page.
        if request.accept_mimetypes.best == "application/json":
            if error:
                return jsonify(error=error), 400
            return jsonify(id=area_id, name=name)
        flash(error or "Area added.", "danger" if error else "success")
        return redirect(url_for("add_record"))

    @app.route("/intro")
    def intro():
        # The opening is part of the home page now; old links still work.
        return redirect(url_for("dashboard"))

    @app.route("/map")
    def issue_map():
        counts = {status: 0 for status in STATUSES}
        for row in get_db().execute(
            "SELECT status, COUNT(*) AS n FROM issue WHERE hidden = 0 GROUP BY status"
        ):
            counts[row["status"]] = row["n"]
        return render_template(
            "map.html", counts=counts, categories=CATEGORIES, statuses=STATUSES,
            bounds=MAP_BOUNDS, center=MAP_CENTER,
        )

    @app.route("/map/issues.json")
    def issues_json():
        rows = get_db().execute(
            "SELECT * FROM issue WHERE hidden = 0 ORDER BY issue_id"
        ).fetchall()
        return jsonify([{
            "id": row["issue_id"],
            "category": row["category"],
            "categoryLabel": CATEGORIES[row["category"]],
            "status": row["status"],
            "statusLabel": STATUSES[row["status"]],
            "description": row["description"],
            "lat": row["lat"],
            "lng": row["lng"],
            "date": f"{date.fromisoformat(row['reported_on']):%d %b %Y}".lstrip("0"),
            "before": url_for("photo", filename=row["before_photo"]),
            "after": url_for("photo", filename=row["after_photo"]) if row["after_photo"] else None,
            "manage": url_for("edit_issue", issue_id=row["issue_id"])
                      if current_user.is_authenticated else None,
        } for row in rows])

    @app.route("/map/report", methods=["POST"])
    def report_issue():
        db = get_db()
        values, errors = parse_issue(request.form)
        reporter = reporter_id()
        since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="seconds")
        recent = db.execute(
            "SELECT COUNT(*) FROM issue WHERE reporter = ? AND created_at >= ?",
            (reporter, since),
        ).fetchone()[0]
        if recent >= REPORTS_PER_HOUR:
            errors.append("Too many reports from this connection. Please try again in an hour.")
        upload = request.files.get("photo")
        image = read_photo(upload) if upload and upload.filename else None
        if image is None:
            errors.append("Add a JPG, PNG or WEBP photo of the problem.")
        if errors:
            for error in errors:
                flash(error, "danger")
            return redirect(url_for("issue_map") + "#report")
        now = datetime.now(timezone.utc)
        with db:
            db.execute(
                """INSERT INTO issue (category, description, lat, lng, reported_on, created_at,
                                      before_photo, reporter)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (values["category"], values["description"], values["lat"], values["lng"],
                 date.today().isoformat(), now.isoformat(timespec="seconds"),
                 save_issue_photo(image), reporter),
            )
        flash("Thank you. Your report is now on the map.", "success")
        return redirect(url_for("issue_map"))

    @app.route("/map/issues/<int:issue_id>/flag", methods=["POST"])
    def flag_issue(issue_id):
        db = get_db()
        reason = request.form.get("reason", "")
        issue = db.execute("SELECT 1 FROM issue WHERE issue_id = ?", (issue_id,)).fetchone()
        if issue is None:
            abort(404)
        if reason not in FLAG_REASONS:
            return jsonify(error="Choose a reason."), 400
        with db:
            db.execute(
                "INSERT OR IGNORE INTO issue_flag VALUES (?, ?, ?)",
                (issue_id, reason, reporter_id()),
            )
            flags = db.execute(
                "SELECT COUNT(*) FROM issue_flag WHERE issue_id = ?", (issue_id,)
            ).fetchone()[0]
            hidden = flags >= FLAGS_TO_HIDE
            if hidden:
                db.execute("UPDATE issue SET hidden = 1 WHERE issue_id = ?", (issue_id,))
        return jsonify(ok=True, hidden=hidden)

    @app.route("/map/reports")
    @login_required
    def issue_reports():
        rows = get_db().execute(
            """SELECT i.*, COUNT(f.reporter) AS flags,
                      group_concat(DISTINCT f.reason) AS reasons
               FROM issue i JOIN issue_flag f USING (issue_id)
               GROUP BY i.issue_id
               ORDER BY i.hidden DESC, flags DESC, i.issue_id DESC"""
        ).fetchall()
        return render_template(
            "reports.html", issues=rows, categories=CATEGORIES, flag_reasons=FLAG_REASONS,
        )

    def find_issue(issue_id):
        row = get_db().execute("SELECT * FROM issue WHERE issue_id = ?", (issue_id,)).fetchone()
        if row is None:
            abort(404)
        return row

    @app.route("/map/issues/<int:issue_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_issue(issue_id):
        issue = find_issue(issue_id)
        if request.method == "POST":
            status = request.form.get("status", "")
            errors = []
            if status not in STATUSES:
                errors.append("Choose a status.")
            upload = request.files.get("after_photo")
            image = None
            if upload and upload.filename:
                image = read_photo(upload)
                if image is None:
                    errors.append("The after photo must be a JPG, PNG or WEBP image.")
            if status == "solved" and image is None and not issue["after_photo"]:
                errors.append("Add an after photo before marking this problem as solved.")
            if errors:
                for error in errors:
                    flash(error, "danger")
            else:
                after = save_issue_photo(image) if image else issue["after_photo"]
                with get_db() as db:
                    db.execute(
                        "UPDATE issue SET status = ?, after_photo = ? WHERE issue_id = ?",
                        (status, after, issue_id),
                    )
                if image and issue["after_photo"]:
                    delete_photo_files([issue["after_photo"]])
                flash("Issue updated.", "success")
                return redirect(url_for("issue_map"))
        return render_template(
            "issue_edit.html", issue=issue, categories=CATEGORIES, statuses=STATUSES,
        )

    @app.route("/map/issues/<int:issue_id>/delete", methods=["POST"])
    @login_required
    def delete_issue(issue_id):
        issue = find_issue(issue_id)
        with get_db() as db:
            db.execute("DELETE FROM issue WHERE issue_id = ?", (issue_id,))
        delete_photo_files([name for name in (issue["before_photo"], issue["after_photo"]) if name])
        flash("Issue deleted.", "success")
        return redirect(request.form.get("next") == "reports"
                        and url_for("issue_reports") or url_for("issue_map"))

    @app.route("/map/issues/<int:issue_id>/dismiss", methods=["POST"])
    @login_required
    def dismiss_flags(issue_id):
        find_issue(issue_id)
        with get_db() as db:
            db.execute("DELETE FROM issue_flag WHERE issue_id = ?", (issue_id,))
            db.execute("UPDATE issue SET hidden = 0 WHERE issue_id = ?", (issue_id,))
        flash("Reports dismissed. The pin is visible again.", "success")
        return redirect(url_for("issue_reports"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            row = get_db().execute(
                "SELECT * FROM user WHERE username = ?", (request.form.get("username", ""),)
            ).fetchone()
            if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
                login_user(User(row))
                return redirect(url_for("records"))
            flash("Incorrect username or password. Please try again.", "danger")
        return render_template("login.html")

    @app.route("/forgot-password", methods=["GET", "POST"])
    def forgot_password():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            code = normalize_recovery_code(request.form.get("recovery_code", ""))
            new_password = request.form.get("new_password", "")
            db = get_db()
            row = db.execute("SELECT * FROM user WHERE username = ?", (username,)).fetchone()
            stored = (row["recovery_hash"] if row else None) or NO_RECOVERY_CODE
            matches = check_password_hash(stored, code)  # always checked, so timing does not reveal users
            if not (row and row["recovery_hash"] and matches):
                flash("That username and recovery code do not match.", "danger")
            elif len(new_password) < 8:
                flash("The new password must be at least 8 characters.", "danger")
            elif new_password != request.form.get("confirm_password", ""):
                flash("The two passwords are not the same.", "danger")
            else:
                with db:
                    db.execute("UPDATE user SET password_hash = ? WHERE username = ?",
                               (generate_password_hash(new_password), username))
                    fresh = set_recovery_code(db, username)  # a code works only once
                response = make_response(render_template("recovery_done.html", code=fresh))
                response.headers["Cache-Control"] = "no-store"
                return response
        return render_template("forgot_password.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        logout_user()
        return redirect(url_for("records"))

    @app.cli.command("create-user")
    @click.argument("username")
    @click.password_option()
    def create_user(username, password):
        """Create a team member account."""
        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")
        db = get_db()
        try:
            with db:
                db.execute(
                    "INSERT INTO user (username, password_hash) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
                code = set_recovery_code(db, username)
        except sqlite3.IntegrityError:
            raise click.ClickException("That username already exists.")
        click.echo(f"Created user {username}.")
        click.echo(f"Recovery code (give it to {username}, it is shown only once): {code}")

    @app.cli.command("create-users")
    @click.argument("names_file", type=click.File("r", encoding="utf-8"))
    def create_users(names_file):
        """Create accounts for many team members. One username per line; # starts a comment.

        Each new account gets a random password and a recovery code, printed once.
        Tell members to use "Forgot password?" first, so they choose their own password."""
        usernames = []
        for line in names_file:
            name = line.split("#", 1)[0].strip()
            if name and name not in usernames:
                usernames.append(name)
        if not usernames:
            raise click.ClickException("No usernames found in that file.")
        bad = [n for n in usernames if not re.fullmatch(r"[A-Za-z0-9._-]{3,30}", n)]
        if bad:
            raise click.ClickException(
                "Usernames must be 3-30 letters, digits, dots, dashes or underscores: "
                + ", ".join(bad))
        db = get_db()
        click.echo(f"{'username':<20}{'temporary password':<22}recovery code")
        made = 0
        for name in usernames:
            if db.execute("SELECT 1 FROM user WHERE username = ?", (name,)).fetchone():
                click.echo(f"{name:<20}(already exists, skipped)")
                continue
            password = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(12))
            with db:
                db.execute("INSERT INTO user (username, password_hash) VALUES (?, ?)",
                           (name, generate_password_hash(password)))
                code = set_recovery_code(db, name)
            click.echo(f"{name:<20}{password:<22}{code}")
            made += 1
        click.echo(f"\nCreated {made} account(s). This list is shown only once; "
                   "copy it now and share each line privately.")

    @app.cli.command("reset-password")
    @click.argument("username")
    @click.password_option()
    def reset_password(username, password):
        """Set a new password for a team member who is locked out."""
        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")
        db = get_db()
        with db:
            cursor = db.execute("UPDATE user SET password_hash = ? WHERE username = ?",
                                (generate_password_hash(password), username))
            if not cursor.rowcount:
                raise click.ClickException("No such user.")
            code = set_recovery_code(db, username)
        click.echo(f"Password changed for {username}.")
        click.echo(f"New recovery code (shown only once): {code}")

    @app.cli.command("recovery-code")
    @click.argument("username")
    def recovery_code(username):
        """Issue a new recovery code (for older accounts, or when one is lost)."""
        db = get_db()
        with db:
            if not db.execute("SELECT 1 FROM user WHERE username = ?", (username,)).fetchone():
                raise click.ClickException("No such user.")
            code = set_recovery_code(db, username)
        click.echo(f"New recovery code for {username} (shown only once): {code}")

    return app
