import math
import os
import secrets
import sqlite3
import uuid
from datetime import date
from pathlib import Path

import click
from flask import (Flask, abort, current_app, flash, g, redirect, render_template, request,
                   send_from_directory, url_for)
from flask_login import LoginManager, UserMixin, login_required, login_user, logout_user
from flask_wtf import CSRFProtect
from PIL import Image, ImageOps
from werkzeug.security import check_password_hash, generate_password_hash

PHOTO_KINDS = ("before", "after")
WEIGHT_FIELDS = ("plastic_weight", "paper_weight", "metal_weight", "other_weight")
WEATHER = ("Sunny", "Cloudy", "Rainy")
GROUND = ("Dry", "Wet")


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

    def whole_number(name, label, low, high):
        try:
            number = int(form.get(name, ""))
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
    whole_number("total_items", "Total items", 0, 1000000)
    whole_number("cleanliness_score", "Cleanliness score", 1, 10)

    for name in WEIGHT_FIELDS:
        label = name.replace("_", " ").capitalize()
        try:
            weight = float(form.get(name) or 0)
        except ValueError:
            weight = math.nan
        if not (math.isfinite(weight) and 0 <= weight <= 100000):
            errors.append(f"{label} must be a number from 0 to 100000.")
        values[name] = weight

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


def photos_for(record_id):
    rows = get_db().execute(
        "SELECT kind, filename FROM record_photo WHERE record_id = ?", (record_id,)
    ).fetchall()
    return {row["kind"]: row["filename"] for row in rows}


def delete_photo_files(filenames):
    for filename in filenames:
        (Path(current_app.config["UPLOAD_FOLDER"]) / filename).unlink(missing_ok=True)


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
        flash("Photos are too large. The two together must be under 20 MB.", "danger")
        return redirect(request.path)

    CSRFProtect(app)
    login_manager = LoginManager(app)
    login_manager.login_view = "login"
    app.teardown_appcontext(close_db)

    with app.app_context():
        schema = Path(app.root_path) / "schema.sql"
        get_db().executescript(schema.read_text(encoding="utf-8"))

    @login_manager.user_loader
    def load_user(user_id):
        row = get_db().execute("SELECT * FROM user WHERE user_id = ?", (user_id,)).fetchone()
        return User(row) if row else None

    @app.route("/")
    def dashboard():
        # All totals are calculated from the stored records.
        sessions = get_db().execute(
            """SELECT r.*, a.name AS area_name
               FROM cleanup_record r JOIN area a USING (area_id)
               ORDER BY r.cleanup_date, r.record_id"""
        ).fetchall()
        weights = [sum(s[field] for field in WEIGHT_FIELDS) for s in sessions]
        totals = {
            "sessions": len(sessions),
            "weight": sum(weights),
            "items": sum(s["total_items"] for s in sessions),
            "volunteers": sum(s["volunteers"] for s in sessions),
            "score": (
                sum(s["cleanliness_score"] for s in sessions) / len(sessions)
                if sessions else None
            ),
        }
        charts = {
            "labels": [[s["cleanup_date"], s["area_name"]] for s in sessions],
            "weights": [round(w, 2) for w in weights],
            "scores": [s["cleanliness_score"] for s in sessions],
            "categories": [field.split("_")[0].capitalize() for field in WEIGHT_FIELDS],
            "categoryWeights": [
                round(sum(s[field] for s in sessions), 2) for field in WEIGHT_FIELDS
            ],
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
        return render_template(
            "dashboard.html", totals=totals, charts=charts,
            gallery=list(gallery.values()), photo_kinds=PHOTO_KINDS,
        )

    @app.route("/guide")
    def guide():
        return render_template("guide.html")

    @app.route("/about")
    def about():
        activities = get_db().execute(
            """SELECT r.cleanup_date, a.name AS area_name
               FROM cleanup_record r JOIN area a USING (area_id)
               ORDER BY r.cleanup_date DESC, r.record_id DESC"""
        ).fetchall()
        return render_template("about.html", activities=activities)

    @app.route("/records")
    def records():
        rows = get_db().execute(
            """SELECT r.*, a.name AS area_name,
                      r.plastic_weight + r.paper_weight + r.metal_weight + r.other_weight
                          AS total_weight,
                      (SELECT COUNT(*) FROM record_photo p WHERE p.record_id = r.record_id)
                          AS photo_count
               FROM cleanup_record r JOIN area a USING (area_id)
               ORDER BY r.cleanup_date DESC, r.record_id DESC"""
        ).fetchall()
        return render_template("records.html", records=rows)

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
            weather=WEATHER, ground=GROUND, weight_fields=WEIGHT_FIELDS,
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
        if not name:
            flash("Enter an area name.", "danger")
        elif db.execute("SELECT 1 FROM area WHERE lower(name) = lower(?)", (name,)).fetchone():
            flash("That area already exists.", "danger")
        else:
            with db:
                db.execute("INSERT INTO area (name) VALUES (?)", (name,))
            flash("Area added.", "success")
        return redirect(url_for("add_record"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            row = get_db().execute(
                "SELECT * FROM user WHERE username = ?", (request.form.get("username", ""),)
            ).fetchone()
            if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
                login_user(User(row))
                return redirect(url_for("records"))
            flash("Wrong username or password.", "danger")
        return render_template("login.html")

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
        except sqlite3.IntegrityError:
            raise click.ClickException("That username already exists.")
        click.echo(f"Created user {username}.")

    return app
