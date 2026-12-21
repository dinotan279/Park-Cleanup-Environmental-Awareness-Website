"""Smoke tests. Each test uses its own temporary database, never instance/park.db."""
import io
import re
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
        "total_items": "40",
        "cleanliness_score": "6",
        "plastic_weight": "2.5",
        "paper_weight": "1",
        "metal_weight": "0",
        "other_weight": "0.5",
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
        self.app.test_cli_runner().invoke(
            args=["create-user", "tester", "--password", "test-password"]
        )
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

        # The guide shows the real total: 2.5 + 1 + 0 + 0.5 kg.
        self.assertIn('data-kg="4"', self.client.get("/guide").get_data(as_text=True))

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
                        {"cleanup_date": "2999-01-01"}, {"plastic_weight": "nan"}):
            with self.subTest(changes=changes):
                self.client.post("/records/new", data=record_form(**changes))
                self.assertEqual(self.count_records(), 0)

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
