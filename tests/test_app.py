"""Smoke tests. Each test uses its own temporary database, never instance/park.db."""
import io
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app import create_app, get_db


def record_form(**changes):
    form = {
        "area_id": "1",
        "cleanup_date": "2026-01-15",
        "volunteers": "5",
        "cleanliness_score": "6",
        "plastic_items": "25",
        "paper_items": "10",
        "metal_items": "0",
        "other_items": "5",
    }
    form.update(changes)
    return form


class AppTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.uploads = Path(folder.name) / "uploads"
        self.app = create_app({
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "DATABASE": str(Path(folder.name) / "test.db"),
        })
        created = self.app.test_cli_runner().invoke(
            args=["create-user", "tester", "--password", "test-password"]
        )
        self.recovery_code = re.search(r"[A-Z2-9]{4}(?:-[A-Z2-9]{4}){3}", created.output).group(0)
        self.client = self.app.test_client()

    def login(self):
        self.client.post("/login", data={"username": "tester", "password": "test-password"})
        self.client.post("/areas/new", data={"name": "North lawn"})

    def count_records(self):
        with self.app.app_context():
            return get_db().execute("SELECT COUNT(*) FROM cleanup_record").fetchone()[0]

    def get_status(self, url):
        with self.client.get(url) as response:
            return response.status_code

    def get_text(self, url):
        with self.client.get(url) as response:
            return response.get_data(as_text=True)

    def test_public_pages_load(self):
        for url in ("/", "/records", "/guide", "/about", "/login",
                    "/static/site.css", "/static/site.js"):
            with self.subTest(url=url):
                self.assertEqual(self.get_status(url), 200)

    def test_login_and_logout_with_csrf_on(self):
        self.app.config["WTF_CSRF_ENABLED"] = True

        def token():
            page = self.client.get("/login").get_data(as_text=True)
            return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)

        for username, password in (("tester", "wrong-password"), ("nobody", "test-password")):
            with self.subTest(username=username):
                page = self.client.post("/login", data={
                    "csrf_token": token(), "username": username, "password": password,
                }).get_data(as_text=True)
                message = "Incorrect username or password. Please try again."
                self.assertEqual(page.count(message), 1)  # in the card only
                self.assertIn('class="login-error"', page)
                self.assertNotIn(password, page)

        response = self.client.post("/login", data={
            "csrf_token": token(), "username": "tester", "password": "test-password",
        })
        self.assertEqual(response.location, "/records")
        self.assertEqual(self.client.get("/records/new").status_code, 200)

        page = self.client.get("/records").get_data(as_text=True)
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        self.client.post("/logout", data={"csrf_token": csrf})
        self.assertEqual(self.client.get("/records/new").status_code, 302)

    def forgot(self, **changes):
        data = {"username": "tester", "recovery_code": self.recovery_code,
                "new_password": "brand-new-pass", "confirm_password": "brand-new-pass"}
        data.update(changes)
        return self.client.post("/forgot-password", data=data).get_data(as_text=True)

    def can_log_in(self, password):
        response = self.client.post("/login", data={"username": "tester", "password": password})
        return response.status_code == 302

    def test_forgot_password_with_recovery_code(self):
        self.assertEqual(self.get_status("/forgot-password"), 200)
        self.assertIn("Forgot password?", self.get_text("/login"))

        page = self.forgot(recovery_code=self.recovery_code.lower().replace("-", " "))
        self.assertIn("Password changed", page)
        new_code = re.search(r"[A-Z2-9]{4}(?:-[A-Z2-9]{4}){3}", page).group(0)
        self.assertNotEqual(new_code, self.recovery_code)
        self.assertTrue(self.can_log_in("brand-new-pass"))
        self.assertFalse(self.can_log_in("test-password"))

        # A code works once: the old one is dead, the new one is live.
        self.assertIn("do not match", self.forgot(new_password="another-pass1",
                                                  confirm_password="another-pass1"))
        self.assertIn("Password changed", self.forgot(recovery_code=new_code,
                                                      new_password="another-pass1",
                                                      confirm_password="another-pass1"))

    def test_forgot_password_rejects_bad_input_without_using_up_the_code(self):
        wrong = "ABCD-EFGH-JKMN-PQRS"
        for changes, message in (
            ({"recovery_code": wrong}, "do not match"),
            ({"username": "nobody"}, "do not match"),
            ({"recovery_code": ""}, "do not match"),
            ({"new_password": "short", "confirm_password": "short"}, "at least 8 characters"),
            ({"confirm_password": "different-pass"}, "not the same"),
        ):
            with self.subTest(changes=changes):
                page = self.forgot(**changes)
                self.assertIn(message, page)
                self.assertNotIn("Password changed", page)
        self.assertTrue(self.can_log_in("test-password"))
        self.assertIn("Password changed", self.forgot())  # the code was never consumed

    def test_admin_commands_reset_password_and_reissue_codes(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(args=["recovery-code", "tester"])
        code = re.search(r"[A-Z2-9]{4}(?:-[A-Z2-9]{4}){3}", result.output).group(0)
        self.assertIn("Password changed", self.forgot(recovery_code=code))

        result = runner.invoke(args=["reset-password", "tester", "--password", "admin-set-pass"])
        self.assertEqual(result.exit_code, 0)
        self.assertTrue(self.can_log_in("admin-set-pass"))
        self.assertNotEqual(runner.invoke(args=["recovery-code", "nobody"]).exit_code, 0)
        self.assertNotEqual(
            runner.invoke(args=["reset-password", "nobody", "--password", "long-enough-1"]).exit_code, 0)

    def test_create_users_makes_many_accounts_with_working_codes(self):
        names = Path(tempfile.mkdtemp()) / "names.txt"
        names.write_text("# members\nzi.jing\nqi.shen  # secretary\n\ntester\nzi.jing\n", encoding="utf-8")
        result = self.app.test_cli_runner().invoke(args=["create-users", str(names)])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Created 2 account(s)", result.output)
        self.assertIn("already exists", result.output)
        row = re.search(r"^zi\.jing\s+(\S+)\s+([A-Z2-9]{4}(?:-[A-Z2-9]{4}){3})$",
                        result.output, re.M)
        password, code = row.groups()
        self.assertTrue(self.can_log_in("test-password"))
        self.client.post("/logout")
        response = self.client.post("/login", data={"username": "zi.jing", "password": password})
        self.assertEqual(response.status_code, 302)
        page = self.client.post("/forgot-password", data={
            "username": "zi.jing", "recovery_code": code,
            "new_password": "my-own-password", "confirm_password": "my-own-password"}
        ).get_data(as_text=True)
        self.assertIn("Password changed", page)

        bad = Path(names.parent) / "bad.txt"
        bad.write_text("ok.name\nhas space\n", encoding="utf-8")
        result = self.app.test_cli_runner().invoke(args=["create-users", str(bad)])
        self.assertNotEqual(result.exit_code, 0)
        self.assertNotIn("ok.name", self.get_text("/login"))

    def test_database_without_recovery_column_is_upgraded(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "old.db"
        old = sqlite3.connect(path)
        old.execute("CREATE TABLE user (user_id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,"
                    " password_hash TEXT NOT NULL)")
        old.execute("INSERT INTO user (username, password_hash) VALUES ('old', 'x')")
        old.commit()
        old.close()
        app = create_app({"TESTING": True, "DATABASE": str(path)})
        with app.app_context():
            columns = [r["name"] for r in get_db().execute("PRAGMA table_info(user)")]
        self.assertIn("recovery_hash", columns)
        result = app.test_cli_runner().invoke(args=["recovery-code", "old"])
        self.assertEqual(result.exit_code, 0)

    def test_visitor_cannot_add_a_record(self):
        response = self.client.post("/records/new", data=record_form())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)
        self.assertEqual(self.count_records(), 0)

    def test_add_edit_and_delete_a_record(self):
        self.login()
        self.client.post("/records/new", data=record_form())
        self.assertEqual(self.count_records(), 1)
        for url in ("/", "/records", "/about", "/records/1/edit", "/records/1/photos"):
            with self.subTest(url=url):
                self.assertEqual(self.get_status(url), 200)

        # The guide shows the real total: 25 + 10 + 0 + 5 items.
        self.assertIn('data-total="40"', self.client.get("/guide").get_data(as_text=True))

        self.client.post("/records/1/edit", data=record_form(volunteers="9"))
        with self.app.app_context():
            row = get_db().execute("SELECT volunteers FROM cleanup_record").fetchone()
        self.assertEqual(row["volunteers"], 9)

        self.client.post("/records/1/delete")
        self.assertEqual(self.count_records(), 0)

    def test_search_and_filter_records(self):
        self.login()
        self.client.post("/areas/new", data={"name": "Lake side"})
        self.client.post("/records/new", data=record_form(
            cleanup_date="2026-01-10", notes="Many Bottles"))
        self.client.post("/records/new", data=record_form(
            area_id="2", cleanup_date="2026-02-20", notes="100% paper"))

        cases = (
            ("", {"2026-01-10", "2026-02-20"}),
            ("area_id=2", {"2026-02-20"}),
            ("from=2026-02-01", {"2026-02-20"}),
            ("to=2026-01-31", {"2026-01-10"}),
            ("from=2026-01-10&to=2026-01-10", {"2026-01-10"}),
            ("q=bottles", {"2026-01-10"}),
            ("q=lake", {"2026-02-20"}),
            ("q=%25", {"2026-02-20"}),
            ("q=bottles&area_id=2", set()),
            ("from=nonsense&area_id=abc", {"2026-01-10", "2026-02-20"}),
            ("area_id=99999999999999999999", {"2026-01-10", "2026-02-20"}),
        )
        for query, expected in cases:
            with self.subTest(query=query):
                response = self.client.get(f"/records?{query}")
                self.assertEqual(response.status_code, 200)
                page = response.get_data(as_text=True)
                shown = {day for day in ("2026-01-10", "2026-02-20")
                         if f'<td class="text-nowrap">{day}</td>' in page}
                self.assertEqual(shown, expected)

    def test_area_can_be_added_without_leaving_the_form(self):
        self.login()
        headers = {"Accept": "application/json"}
        response = self.client.post("/areas/new", data={"name": "Lake side"}, headers=headers)
        self.assertEqual(response.get_json(), {"id": 2, "name": "Lake side"})
        response = self.client.post("/areas/new", data={"name": "lake side"}, headers=headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json(), {"error": "That area already exists."})

    def test_bad_values_are_rejected(self):
        self.login()
        for changes in ({"cleanliness_score": "11"}, {"volunteers": "0"},
                        {"cleanup_date": "2999-01-01"}, {"plastic_items": "2.5"}, {"paper_items": "-1"}):
            with self.subTest(changes=changes):
                self.client.post("/records/new", data=record_form(**changes))
                self.assertEqual(self.count_records(), 0)

    def test_kg_database_is_moved_to_item_counts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "old.db")
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE area (area_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
                CREATE TABLE cleanup_record (
                    record_id INTEGER PRIMARY KEY,
                    area_id INTEGER NOT NULL REFERENCES area(area_id),
                    cleanup_date TEXT NOT NULL,
                    volunteers INTEGER NOT NULL CHECK (volunteers >= 1),
                    total_items INTEGER NOT NULL CHECK (total_items >= 0),
                    plastic_weight REAL NOT NULL DEFAULT 0 CHECK (plastic_weight >= 0), -- kg
                    paper_weight REAL NOT NULL DEFAULT 0 CHECK (paper_weight >= 0),
                    metal_weight REAL NOT NULL DEFAULT 0 CHECK (metal_weight >= 0),
                    other_weight REAL NOT NULL DEFAULT 0 CHECK (other_weight >= 0),
                    cleanliness_score INTEGER NOT NULL,
                    weather TEXT, ground_condition TEXT, notes TEXT);
                INSERT INTO area VALUES (1, 'North lawn');
                INSERT INTO cleanup_record VALUES
                    (1, 1, '2026-01-15', 5, 40, 2.5, 1, 0, 0.5, 6, NULL, NULL, 'kept');
            """)
            db.close()
            for _ in range(2):  # starting again must not change anything
                create_app({"TESTING": True, "DATABASE": path})
            db = sqlite3.connect(path)
            row = db.execute("SELECT plastic_items, other_items, notes FROM cleanup_record").fetchone()
            columns = {r[1] for r in db.execute("PRAGMA table_info(cleanup_record)")}
            db.close()
        self.assertEqual(row, (0, 40, "kept"))
        self.assertFalse(columns & {"total_items", "plastic_weight"})

    def test_photo_is_saved_and_removed_with_its_record(self):
        self.login()
        picture = io.BytesIO()
        Image.new("RGB", (20, 20), "green").save(picture, "PNG")
        picture.seek(0)
        self.client.post("/records/new", data=record_form(before_photo=(picture, "a.png")))
        files = list(self.uploads.iterdir())
        self.assertEqual(len(files), 1)
        self.assertEqual(self.get_status(f"/photos/{files[0].name}"), 200)

        self.client.post("/records/1/delete")
        self.assertEqual(list(self.uploads.iterdir()), [])

    # --- Map ---

    def png(self):
        picture = io.BytesIO()
        Image.new("RGB", (20, 20), "green").save(picture, "PNG")
        picture.seek(0)
        return picture

    def report(self, **changes):
        data = {"category": "litter", "description": "Bottles by the bench",
                "lat": "2.9283", "lng": "101.6419", "photo": (self.png(), "a.png")}
        data.update(changes)
        return self.client.post("/map/report", data=data)

    def issue_count(self):
        with self.app.app_context():
            return get_db().execute("SELECT COUNT(*) FROM issue").fetchone()[0]

    def test_map_pages_load_and_anyone_can_report(self):
        self.assertEqual(self.get_status("/map"), 200)
        self.assertEqual(self.get_status("/static/map.js"), 200)
        self.report()
        self.assertEqual(self.issue_count(), 1)
        pins = self.client.get("/map/issues.json").get_json()
        self.assertEqual(len(pins), 1)
        self.assertEqual(pins[0]["status"], "unsolved")
        self.assertIsNone(pins[0]["manage"])
        self.assertEqual(len(list(self.uploads.iterdir())), 1)

    def test_home_page_links_to_the_map_and_counts_open_issues(self):
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn('href="/map#report"', page)
        self.assertIn("See the map", page)
        self.report()
        self.assertIn("See 1 open issue<", self.client.get("/").get_data(as_text=True))

    def test_reports_accepted_across_peninsular_malaysia_only(self):
        self.report(lat="1.5535", lng="110.3593")             # Kuching (East Malaysia)
        self.assertEqual(self.issue_count(), 0)
        self.report(lat="5.4141", lng="100.3288")             # George Town, Penang
        self.assertEqual(self.issue_count(), 1)

    def test_every_page_links_to_instagram_and_about_lists_the_team(self):
        self.assertIn("https://www.instagram.com/maklum.my", self.get_text("/"))
        about = self.get_text("/about")
        self.assertIn("https://www.instagram.com/maklum.my", about)
        for name in ("Nur Balqish binti Ahmad Azrai", "Dino Tan Hung Li", "Jaclyn Chua Jie Yin"):
            self.assertIn(name, about)

    def test_bad_reports_are_rejected(self):
        self.report(lat="40", lng="-70")                      # outside Peninsular Malaysia
        self.report(lat="nan", lng="101.64")
        self.report(category="nonsense")
        self.report(description="x")
        self.report(photo=(io.BytesIO(b"not an image"), "a.png"))
        self.assertEqual(self.issue_count(), 0)
        self.assertEqual(list(self.uploads.iterdir()), [])

    def test_report_rate_limit(self):
        for _ in range(12):
            self.report()
        self.assertEqual(self.issue_count(), 10)

    def test_three_flags_hide_a_pin_and_team_can_review(self):
        self.report()
        with self.app.app_context():
            db = get_db()
            db.executemany("INSERT INTO issue_flag VALUES (1, 'spam', ?)", [("a",), ("b",)])
            db.commit()
        self.client.post("/map/issues/1/flag", data={"reason": "image"})
        self.assertEqual(self.client.get("/map/issues.json").get_json(), [])
        # Repeat flags from the same visitor do not count twice.
        self.client.post("/map/issues/1/flag", data={"reason": "image"})
        with self.app.app_context():
            count = get_db().execute("SELECT COUNT(*) FROM issue_flag").fetchone()[0]
        self.assertEqual(count, 3)
        self.assertEqual(self.client.post("/map/issues/1/flag", data={"reason": "bad"}).status_code, 400)

        self.assertEqual(self.get_status("/map/reports"), 302)  # login required
        self.login()
        self.assertEqual(self.get_status("/map/reports"), 200)
        self.client.post("/map/issues/1/dismiss")
        self.assertEqual(len(self.client.get("/map/issues.json").get_json()), 1)

    def test_only_team_can_edit_or_delete_and_solved_needs_after_photo(self):
        self.report()
        for url in ("/map/issues/1/edit", "/map/issues/1/delete", "/map/issues/1/dismiss"):
            self.assertIn(self.client.post(url, data={"status": "solved"}).status_code, (302, 401))
        self.assertEqual(self.get_status("/map/issues/1/edit"), 302)
        self.login()
        self.client.post("/map/issues/1/edit", data={"status": "solved"})
        self.assertEqual(self.client.get("/map/issues.json").get_json()[0]["status"], "unsolved")
        self.client.post("/map/issues/1/edit",
                         data={"status": "solved", "after_photo": (self.png(), "b.png")})
        pin = self.client.get("/map/issues.json").get_json()[0]
        self.assertEqual(pin["status"], "solved")
        self.assertIsNotNone(pin["after"])
        self.assertIsNotNone(pin["manage"])
        self.client.post("/map/issues/1/delete")
        self.assertEqual(self.issue_count(), 0)
        self.assertEqual(list(self.uploads.iterdir()), [])

    def test_pin_text_is_escaped_in_the_json_page_data(self):
        self.report(description="<script>alert(1)</script>")
        page = self.client.get("/map").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", page)


if __name__ == "__main__":
    unittest.main()
