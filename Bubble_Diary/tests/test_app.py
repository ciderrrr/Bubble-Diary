"""Application integration tests. Run against the local MySQL demo schema."""

from concurrent.futures import ThreadPoolExecutor
from html import unescape
import re
import socket
from threading import Barrier
import unittest
from unittest.mock import patch
from uuid import uuid4

from mysql.connector import DatabaseError

from app import create_app, db
from app.auth import hasher


PASSWORD = "ValidBubble8"


def hidden(response, name):
    match = re.search(rf'name="{name}" value="([^"]+)"', response.get_data(as_text=True))
    if not match:
        raise AssertionError(f"Form field {name} missing (HTTP {response.status_code})")
    return unescape(match.group(1))


class AppTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SECRET_KEY": "local-test-session-key", "ADMIN_USERNAME": ""})
        self.names = []
        self.theme_colors = []
        self.addCleanup(self.cleanup_fixtures)

    def cleanup_fixtures(self):
        with self.app.app_context():
            for name in self.names:
                db.execute("DELETE FROM Users WHERE username = %s", (name,))
            for color in self.theme_colors:
                db.execute("DELETE FROM Theme_Presets WHERE hex_color = %s", (color,))

    def read(self, sql, params=()):
        with self.app.app_context():
            return db.one(sql, params)

    def fixture_name(self):
        name = "test_" + uuid4().hex[:16]
        self.names.append(name)
        return name

    def registration(self, client, name, **overrides):
        values = {
            "username": name,
            "nickname": "Test 🌱",
            "email": f"{name}@example.com",
            "password": PASSWORD,
            "confirmation": PASSWORD,
            "csrf_token": hidden(client.get("/register"), "csrf_token"),
        }
        return client.post("/register", data=values | overrides)

    def register(self):
        client = self.app.test_client()
        name = self.fixture_name()
        response = self.registration(client, name)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/dashboard"))
        user = self.read("SELECT user_id FROM Users WHERE username = %s", (name,))
        return client, user["user_id"], name

    def post(self, client, path, values, form_path="/account"):
        return client.post(path, data={"csrf_token": hidden(client.get(form_path), "csrf_token")} | values)

    def new_bubble(self, client, owner, **overrides):
        form = client.get("/bubbles/new")
        title = overrides.get("title", "Test bubble " + uuid4().hex)
        response = client.post("/bubbles/new", data={
            "csrf_token": hidden(form, "csrf_token"),
            "create_ticket": hidden(form, "create_ticket"),
            "title": title,
            "content": "A small note 🌱",
            "color": "#F4C2C2",
        } | overrides)
        self.assertEqual(response.status_code, 302)
        return self.read(
            "SELECT bubble_id FROM Bubbles WHERE user_id = %s AND title = %s", (owner, title)
        )["bubble_id"]

    def tag(self, owner, name="Love"):
        return self.read("SELECT tag_id FROM Tags WHERE user_id = %s AND tag_name = %s", (owner, name))["tag_id"]

    def test_bubble_size_uses_full_entry_length_on_create_and_edit(self):
        client, owner, _ = self.register()
        bubble = self.new_bubble(client, owner, title="A measured entry", content="A short note.")
        self.assertEqual(self.read(
            "SELECT size FROM Bubbles WHERE bubble_id = %s", (bubble,)
        )["size"], "Small")

        endpoint = f"/bubbles/{bubble}"
        form = client.get(endpoint)
        self.assertNotIn(b'name="size"', form.data)
        response = client.post(endpoint, data={
            "csrf_token": hidden(form, "csrf_token"),
            "version": hidden(form, "version"),
            "title": "A measured entry",
            "content": "🌱" * 300,
            "color": "#F4C2C2",
        })
        self.assertEqual(response.location, "/dashboard")
        self.assertEqual(self.read(
            "SELECT size FROM Bubbles WHERE bubble_id = %s", (bubble,)
        )["size"], "Large")
        self.assertIn(b'data-content-length="300"', client.get("/dashboard").data)

    def test_registration_dashboard_and_preferences(self):
        client, owner, name = self.register()
        self.assertEqual(client.get("/").location, "/dashboard")
        self.assertEqual(self.read(
            "SELECT COUNT(*) AS tags FROM Tags WHERE user_id = %s", (owner,)
        )["tags"], 6)
        self.assertEqual(self.read(
            "SELECT default_view FROM User_Settings WHERE user_id = %s", (owner,)
        )["default_view"], "Bubble")
        stored = self.read("SELECT password_hash FROM Users WHERE user_id = %s", (owner,))["password_hash"]
        self.assertTrue(stored.startswith("$argon2id$"))
        self.assertTrue(hasher.verify(stored, PASSWORD))
        self.assertEqual(self.post(client, "/settings", {
            "color": "#a3b2cd", "view": "List", "sort": "title",
        }, "/settings").status_code, 302)
        self.assertEqual(self.read(
            "SELECT theme_color FROM User_Settings WHERE user_id = %s", (owner,)
        )["theme_color"], "#A3B2CD")
        self.assertEqual(self.post(client, "/logout", {}).location, "/login")
        login = self.post(client, "/login", {"identifier": name.upper(), "password": PASSWORD}, "/login")
        self.assertEqual(login.location, "/dashboard")
        self.assertIsNotNone(self.read(
            "SELECT last_login_at FROM Users WHERE user_id = %s", (owner,)
        )["last_login_at"])

    def test_t08_invalid_email_and_t09_weak_password(self):
        client = self.app.test_client()
        name = self.fixture_name()
        cases = (
            ("blank username", {"username": ""}, b"Username must contain"),
            ("short username", {"username": "ab"}, b"Username must contain"),
            ("invalid username", {"username": name + "-"}, b"Username must contain"),
            ("overlong username", {"username": name + "a" * 46}, b"Username must contain"),
            ("blank nickname", {"nickname": "  "}, b"Nickname must contain"),
            ("overlong nickname", {"nickname": "a" * 46}, b"Nickname must contain"),
            ("blank email", {"email": ""}, b"Enter a valid email address."),
            ("invalid email", {"email": "bad-address"}, b"Enter a valid email address."),
            ("short password", {"password": "Short8"}, b"Use 8 to 45 characters"),
            ("overlong password", {"password": "Valid8" + "a" * 46}, b"Use 8 to 45 characters"),
            ("missing uppercase", {"password": "weakpass8"}, b"Use 8 to 45 characters"),
            ("missing lowercase", {"password": "WEAKPASS8"}, b"Use 8 to 45 characters"),
            ("missing digit", {"password": "Weakpass"}, b"Use 8 to 45 characters"),
            ("different confirmation", {"confirmation": "Different9"}, b"The passwords do not match."),
        )
        for case, values, message in cases:
            with self.subTest(case=case):
                response = self.registration(client, name, **values)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.data)
        self.assertIsNone(self.read("SELECT user_id FROM Users WHERE email = %s", (f"{name}@example.com",)))

    def test_login_and_profile_exceptions(self):
        client, owner, name = self.register()
        _, _, other_name = self.register()
        anon = self.app.test_client()
        for identity, password in (("", PASSWORD), (name, ""), (name, "WrongPass9"), (name + "_missing", PASSWORD)):
            with self.subTest(identity=identity, password_length=len(password)):
                response = self.post(anon, "/login", {"identifier": identity, "password": password}, "/login")
                self.assertEqual(response.status_code, 401)
                self.assertIn(b"Username, email or password is incorrect.", response.data)
        self.assertIsNone(self.read("SELECT last_login_at FROM Users WHERE user_id = %s", (owner,))["last_login_at"])

        before = self.read("SELECT nickname, email FROM Users WHERE user_id = %s", (owner,))
        for changes, code, message in (
            ({"nickname": ""}, 400, b"Nickname must contain"),
            ({"email": "bad-address"}, 400, b"Enter a valid email address."),
            ({"email": f"{other_name}@example.com"}, 409, b"That email is already registered."),
        ):
            with self.subTest(fields=tuple(changes), http_status=code):
                response = self.post(client, "/account", before | changes)
                self.assertEqual(response.status_code, code)
                self.assertIn(message, response.data)
        self.assertEqual(self.read("SELECT nickname, email FROM Users WHERE user_id = %s", (owner,)), before)

    def test_t45_search_binds_literal_quotes_and_wildcards(self):
        client, owner, _ = self.register()
        self.new_bubble(client, owner, title="O'Connor 100%_ complete")
        self.new_bubble(client, owner, title="Other entry ABC")
        response = client.get("/dashboard", query_string={"q": "O'Connor 100%_"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("O&#39;Connor 100%_ complete", response.get_data(as_text=True))
        self.assertNotIn("Other entry ABC", response.get_data(as_text=True))
        self.assertNotIn("Other entry ABC", client.get("/dashboard", query_string={"q": "%_"}).get_data(as_text=True))

    def test_t46_t47_t48_auth_ownership_and_csrf(self):
        owner_client, owner, _ = self.register()
        outsider, _, _ = self.register()
        bubble = self.new_bubble(owner_client, owner)
        tag = self.tag(owner)
        self.assertEqual(self.app.test_client().get("/dashboard").location, "/login")
        self.assertEqual(outsider.get(f"/bubbles/{bubble}").status_code, 404)
        self.assertEqual(self.post(outsider, f"/bubbles/{bubble}/delete", {}).status_code, 404)
        self.assertEqual(self.post(outsider, f"/tags/{tag}", {
            "name": "Changed", "color": "#ABCDEF",
        }).status_code, 404)
        self.assertEqual(outsider.get("/demo/users").status_code, 403)
        self.assertEqual(owner_client.post(f"/bubbles/{bubble}/delete").status_code, 400)
        self.assertIsNotNone(self.read("SELECT bubble_id FROM Bubbles WHERE bubble_id = %s", (bubble,)))
        self.assertEqual(self.read("SELECT tag_name FROM Tags WHERE tag_id = %s", (tag,))["tag_name"], "Love")

    def test_t49_concurrent_registration(self):
        name = self.fixture_name()
        barrier = Barrier(2, timeout=5)

        def submit(username, suffix):
            client = self.app.test_client()
            csrf = hidden(client.get("/register"), "csrf_token")
            barrier.wait()
            return client.post("/register", data={
                "csrf_token": csrf,
                "username": username,
                "nickname": "Concurrent test",
                "email": f"{name}.{suffix}@example.com",
                "password": PASSWORD,
                "confirmation": PASSWORD,
            }).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(submit, name, 1)
            second = pool.submit(submit, name.upper(), 2)
            self.assertEqual(sorted((first.result(), second.result())), [302, 409])
        self.assertEqual(self.read(
            "SELECT COUNT(*) AS users_found FROM Users WHERE username = %s", (name,)
        )["users_found"], 1)

    def test_t50_duplicate_submission_creates_one_record(self):
        client, owner, _ = self.register()
        form = client.get("/bubbles/new")
        values = {
            "csrf_token": hidden(form, "csrf_token"),
            "create_ticket": hidden(form, "create_ticket"),
            "title": "One save",
            "content": "Save twice on the same form.",
            "color": "#F4C2C2",
            "size": "Small",
        }
        with client.session_transaction() as session:
            cookie_data = dict(session)
        barrier = Barrier(2, timeout=5)

        def submit():
            other_tab = self.app.test_client()
            with other_tab.session_transaction() as session:
                session.update(cookie_data)
            barrier.wait()
            return other_tab.post("/bubbles/new", data=values).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.submit(submit), pool.submit(submit)
            statuses = sorted((first.result(), second.result()))
        self.assertIn(statuses, ([302, 302], [302, 409]))
        self.assertEqual(client.post("/bubbles/new", data=values).status_code, 302)
        self.assertEqual(self.read(
            "SELECT COUNT(*) AS bubbles_found FROM Bubbles WHERE user_id = %s", (owner,)
        )["bubbles_found"], 1)

    def test_t51_concurrent_edit_preserves_first_write(self):
        client, owner, _ = self.register()
        bubble = self.new_bubble(client, owner)
        endpoint = f"/bubbles/{bubble}"
        original = client.get(endpoint)
        values = {
            "csrf_token": hidden(original, "csrf_token"),
            "version": hidden(original, "version"),
            "title": "First version",
            "content": "First change",
            "color": "#F4C2C2",
            "size": "Small",
        }
        self.assertEqual(client.post(endpoint, data=values).status_code, 302)
        self.assertEqual(client.post(endpoint, data=values | {"title": "Stale change"}).status_code, 409)
        self.assertEqual(self.read(
            "SELECT title FROM Bubbles WHERE bubble_id = %s", (bubble,)
        )["title"], "First version")

    def test_t52_database_unavailable_has_friendly_response(self):
        with socket.socket() as unavailable:
            unavailable.bind(("127.0.0.1", 0))
            port = unavailable.getsockname()[1]
            app = create_app({
                "TESTING": True, "SECRET_KEY": "offline-test-key", "DB_HOST": "127.0.0.1",
                "DB_PORT": port, "DB_PASSWORD": "credential-not-for-the-response",
            })
            client = app.test_client()
            with client.session_transaction() as session:
                session["user_id"] = 1
            response = client.get("/dashboard")
        self.assertEqual(response.status_code, 503)
        self.assertIn(b"Database unavailable", response.data)
        self.assertNotIn(b"credential-not-for-the-response", response.data)

    def test_bubble_tag_transaction_and_trash_lifecycle(self):
        client, owner, _ = self.register()
        tag = self.tag(owner)
        form = client.get("/bubbles/new")
        values = {
            "csrf_token": hidden(form, "csrf_token"),
            "create_ticket": hidden(form, "create_ticket"),
            "title": "Atomic draft",
            "content": "This draft has labels.",
            "color": "#F4C2C2",
            "size": "Small",
            "tag_ids": [str(tag), "2147483647"],
        }
        self.assertEqual(client.post("/bubbles/new", data=values).status_code, 400)
        self.assertIsNone(self.read("SELECT bubble_id FROM Bubbles WHERE user_id = %s", (owner,)))
        self.assertEqual(client.post("/bubbles/new", data=values | {"tag_ids": [str(tag)]}).status_code, 302)
        bubble = self.read("SELECT bubble_id FROM Bubbles WHERE user_id = %s", (owner,))["bubble_id"]
        self.assertIsNotNone(self.read(
            "SELECT bubble_tag_id FROM Bubble_Tags WHERE bubble_id = %s AND tag_id = %s", (bubble, tag)
        ))
        delete_path = f"/bubbles/{bubble}/delete"
        editor = client.get(f"/bubbles/{bubble}")
        self.assertIn(f'action="{delete_path}"'.encode(), editor.data)
        self.assertIn(b'Move this bubble to Trash?', editor.data)
        self.assertEqual(client.get(delete_path).status_code, 405)
        self.assertEqual(self.post(client, delete_path, {"version": "stale"}).status_code, 409)
        self.assertEqual(self.post(client, delete_path, {"version": hidden(editor, "version")}).location, "/trash")
        self.assertEqual(self.post(client, delete_path, {}).status_code, 404)
        self.assertEqual(client.get(f"/bubbles/{bubble}").status_code, 404)
        self.assertNotIn(b"Atomic draft", client.get("/dashboard").data)
        self.assertIn(b"Atomic draft", client.get("/trash").data)
        self.assertIn(b"This draft has labels.", client.get(f"/trash/{bubble}").data)
        self.assertIsNotNone(self.read("SELECT deleted_at FROM Bubbles WHERE bubble_id = %s", (bubble,))["deleted_at"])
        self.assertIsNotNone(self.read("SELECT bubble_tag_id FROM Bubble_Tags WHERE bubble_id = %s", (bubble,)))
        self.assertEqual(self.post(client, f"/trash/{bubble}/restore", {}, "/trash").location, "/trash")
        self.assertIsNone(self.read("SELECT deleted_at FROM Bubbles WHERE bubble_id = %s", (bubble,))["deleted_at"])
        self.assertIn(b"Atomic draft", client.get("/dashboard").data)
        self.assertEqual(self.post(client, f"/trash/{bubble}/delete", {}).status_code, 404)
        self.assertEqual(self.post(client, delete_path, {}).location, "/trash")
        self.assertEqual(self.post(client, f"/trash/{bubble}/delete", {}, "/trash").location, "/trash")
        self.assertIsNone(self.read("SELECT bubble_id FROM Bubbles WHERE bubble_id = %s", (bubble,)))
        self.assertIsNone(self.read("SELECT bubble_tag_id FROM Bubble_Tags WHERE bubble_id = %s", (bubble,)))
        self.assertIsNotNone(self.read("SELECT tag_id FROM Tags WHERE tag_id = %s", (tag,)))

    def test_historical_deleted_entries_stay_out_of_the_diary(self):
        client, owner, _ = self.register()
        bubble = self.new_bubble(client, owner, title="Historical entry")
        with self.app.app_context():
            db.execute("UPDATE Bubbles SET is_deleted = 1 WHERE bubble_id = %s", (bubble,))
        self.assertNotIn(b"Historical entry", client.get("/dashboard").data)
        self.assertIn(b'href="/trash"', client.get("/dashboard").data)
        self.assertEqual(client.get(f"/bubbles/{bubble}").status_code, 404)
        self.assertEqual(client.get(f"/bubbles/{bubble}/tags").status_code, 404)
        self.assertEqual(self.post(client, f"/bubbles/{bubble}/delete", {}).status_code, 404)
        self.assertIsNotNone(self.read("SELECT bubble_id FROM Bubbles WHERE bubble_id = %s", (bubble,)))

    def test_trash_permissions_expiration_and_empty(self):
        client, owner, _ = self.register()
        outsider, other_owner, _ = self.register()
        active = self.new_bubble(client, owner, title="Active entry")
        other = self.new_bubble(outsider, other_owner, title="Private trash")
        self.post(outsider, f"/bubbles/{other}/delete", {})
        with self.app.app_context():
            _, expired = db.execute(
                """INSERT INTO Bubbles (user_id, title, content, is_deleted, created_at, deleted_at)
                   VALUES (%s, 'Expired entry', 'expired', 1, UTC_TIMESTAMP(6) - INTERVAL 40 DAY,
                           UTC_TIMESTAMP(6) - INTERVAL 30 DAY)""",
                (owner,),
            )
        self.assertEqual(self.app.test_client().get("/trash").location, "/login")
        self.assertNotIn(b"Private trash", client.get("/trash").data)
        self.assertEqual(client.get(f"/trash/{other}").status_code, 404)
        self.assertEqual(self.post(client, f"/trash/{other}/restore", {}, "/trash").status_code, 404)
        self.assertEqual(self.post(client, f"/trash/{other}/delete", {}, "/trash").status_code, 404)
        self.assertIn(b"Expired", client.get("/trash").data)
        self.assertEqual(self.post(client, f"/trash/{expired}/restore", {}, "/trash").status_code, 404)
        self.assertEqual(client.post("/trash/empty").status_code, 400)
        self.assertEqual(self.post(client, "/trash/empty", {}, "/trash").location, "/trash")
        self.assertIsNone(self.read("SELECT bubble_id FROM Bubbles WHERE bubble_id = %s", (expired,)))
        for bubble in (active, other):
            self.assertIsNotNone(self.read("SELECT bubble_id FROM Bubbles WHERE bubble_id = %s", (bubble,)))

    def test_reports_include_zero_days_and_tags_and_scope_active_user(self):
        client, owner, _ = self.register()
        outsider, other_owner, _ = self.register()
        tag = self.tag(owner)
        active = self.new_bubble(client, owner, title="Visible report entry", favorite="1", tag_ids=[str(tag)])
        trashed = self.new_bubble(client, owner, title="Trashed report entry", tag_ids=[str(tag)])
        other = self.new_bubble(outsider, other_owner, title="Other user's report entry")
        with self.app.app_context():
            db.execute(
                "UPDATE Bubbles SET created_at = '2025-03-01 23:59:59.999999' WHERE bubble_id IN (%s, %s, %s)",
                (active, trashed, other),
            )
        self.post(client, f"/bubbles/{trashed}/delete", {})
        date_filter = "period=custom&start=2025-03-01&end=2025-03-02"
        activity = client.get("/reports?" + date_filter)
        self.assertEqual(activity.status_code, 200)
        for item in (b"Visible report entry", b"0 bubbles", b"data-report-total>1", b"data-report-favorites>1"):
            self.assertIn(item, activity.data)
        for item in (b"Trashed report entry", b"Other user"):
            self.assertNotIn(item, activity.data)
        tags = client.get("/reports/tags?" + date_filter)
        self.assertEqual(tags.status_code, 200)
        self.assertRegex(tags.get_data(as_text=True), r'<strong>Love</strong>\s+<span class="muted">1 bubble</span>')
        self.assertIn(b"0 bubbles", tags.data)
        self.assertEqual(self.app.test_client().get("/reports").location, "/login")
        self.assertEqual(client.get("/reports?period=week&date=2025-03-02").status_code, 200)
        self.assertEqual(client.get("/reports?period=month&date=2025-03-02&page=2").status_code, 200)
        self.assertEqual(client.get("/reports?period=day&date=2025-03-01&page=2").status_code, 404)
        self.assertEqual(client.get("/reports?period=custom&start=2025-03-02&end=2025-03-01").status_code, 400)

    def test_legacy_password_upgrade_keeps_existing_login(self):
        _, owner, name = self.register()
        with self.app.app_context():
            db.execute("UPDATE Users SET password_hash = %s WHERE user_id = %s", (PASSWORD, owner))
        client = self.app.test_client()
        logged_in = self.post(client, "/login", {"identifier": name, "password": PASSWORD}, "/login")
        self.assertEqual(logged_in.location, "/dashboard")
        stored = self.read("SELECT password_hash FROM Users WHERE user_id = %s", (owner,))["password_hash"]
        self.assertTrue(stored.startswith("$argon2id$"))
        self.assertTrue(hasher.verify(stored, PASSWORD))
        self.assertEqual(client.get("/dashboard").status_code, 200)

    def test_tag_edit_and_association_forms(self):
        client, owner, _ = self.register()
        tag = self.tag(owner)
        bubble = self.new_bubble(client, owner)
        add = f"/bubbles/{bubble}/tags/new"
        self.assertEqual(self.post(client, add, {"tag_id": str(tag)}, add).status_code, 302)
        current = self.read("SELECT updated_at FROM Bubbles WHERE bubble_id = %s", (bubble,))["updated_at"]
        edit = f"/tags/{tag}"
        self.assertEqual(self.post(client, edit, {"name": "Renamed", "color": "#AABBCC"}, edit).status_code, 302)
        self.assertGreater(
            self.read("SELECT updated_at FROM Bubbles WHERE bubble_id = %s", (bubble,))["updated_at"], current
        )
        self.assertIn(b"Renamed", client.get(f"/bubbles/{bubble}/tags").data)
        remove = f"/bubbles/{bubble}/tags/{tag}"
        self.assertEqual(self.post(client, remove, {}, remove).status_code, 302)
        self.assertIsNotNone(self.read("SELECT tag_id FROM Tags WHERE tag_id = %s", (tag,)))
        self.assertEqual(self.post(client, add, {"tag_id": str(tag)}, add).status_code, 302)
        self.assertEqual(self.post(client, f"/tags/{tag}/delete", {}, edit).status_code, 302)
        self.assertIsNone(self.read("SELECT bubble_tag_id FROM Bubble_Tags WHERE tag_id = %s", (tag,)))
        self.assertIsNotNone(self.read("SELECT bubble_id FROM Bubbles WHERE bubble_id = %s", (bubble,)))

    def test_account_password_and_confirmed_deletion(self):
        client, owner, name = self.register()
        bubble = self.new_bubble(client, owner)
        bad = self.post(client, "/account/delete", {"current_password": PASSWORD})
        self.assertEqual(bad.status_code, 400)
        changed = self.post(client, "/account/password", {
            "current_password": PASSWORD, "password": "NewBubble9", "confirmation": "NewBubble9",
        })
        self.assertEqual(changed.status_code, 302)
        stored = self.read("SELECT password_hash FROM Users WHERE user_id = %s", (owner,))["password_hash"]
        self.assertTrue(stored.startswith("$argon2id$"))
        self.assertTrue(hasher.verify(stored, "NewBubble9"))
        self.assertEqual(self.post(client, "/account/delete", {
            "current_password": PASSWORD, "confirmation": "delete",
        }).status_code, 400)
        self.assertEqual(self.post(client, "/account/delete", {
            "current_password": "NewBubble9", "confirmation": "delete",
        }).location, "/login")
        self.assertIsNone(self.read("SELECT user_id FROM Users WHERE username = %s", (name,)))
        self.assertIsNone(self.read("SELECT bubble_id FROM Bubbles WHERE bubble_id = %s", (bubble,)))

    def test_theme_admin_and_user_demo_forms(self):
        client, owner, name = self.register()
        self.assertEqual(client.get("/themes/new").status_code, 403)
        self.app.config["ADMIN_USERNAME"] = name
        self.assertEqual(client.get(f"/demo/users/{owner}").status_code, 200)
        self.assertEqual(client.get(f"/demo/settings/{owner}").status_code, 200)
        color = "#" + uuid4().hex[:6].upper()
        self.theme_colors.append(color)
        response = self.post(client, "/themes/new", {
            "name": "Integration preset", "color": color, "active": "1",
        }, "/themes/new")
        self.assertEqual(response.status_code, 302)
        theme_id = self.read("SELECT theme_id FROM Theme_Presets WHERE hex_color = %s", (color,))["theme_id"]
        self.assertEqual(client.get(f"/themes/{theme_id}").status_code, 200)
        self.app.config["ADMIN_USERNAME"] = ""
        self.assertEqual(self.post(client, f"/themes/{theme_id}", {
            "name": "Forbidden change", "color": color,
        }).status_code, 403)
        self.assertEqual(self.read(
            "SELECT theme_name FROM Theme_Presets WHERE theme_id = %s", (theme_id,)
        )["theme_name"], "Integration preset")


    def test_bubble_creation_validates_limits_and_recovers_from_an_expired_form(self):
        client, owner, _ = self.register()
        form = client.get("/bubbles/new")
        values = {
            "csrf_token": hidden(form, "csrf_token"),
            "create_ticket": hidden(form, "create_ticket"),
            "title": "a" * 100,
            "content": "A valid diary entry.",
            "color": "#F4C2C2",
        }
        cases = (
            ({"title": "a" * 101}, b"Title must be at most 100 characters."),
            ({"content": "  "}, b"Write something in your bubble first."),
            ({"color": "#ZZZZZZ"}, b"Enter a color such as"),
            ({"tag_ids": "invalid"}, b"Choose a valid record."),
        )
        for changes, message in cases:
            with self.subTest(fields=tuple(changes)):
                response = client.post("/bubbles/new", data=values | changes)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.data)
        expired = client.post("/bubbles/new", data=values | {"create_ticket": "expired"})
        self.assertEqual(expired.status_code, 409)
        self.assertIn(b"The form expired.", expired.data)
        self.assertIsNone(self.read("SELECT bubble_id FROM Bubbles WHERE user_id = %s", (owner,)))
        retried = client.post("/bubbles/new", data=values | {"create_ticket": hidden(expired, "create_ticket")})
        self.assertEqual(retried.location, "/dashboard")
        self.assertEqual(self.read("SELECT title FROM Bubbles WHERE user_id = %s", (owner,))["title"], "a" * 100)

    def test_diary_filter_exceptions_and_inclusive_utc_boundaries(self):
        client, owner, _ = self.register()
        lower = self.new_bubble(client, owner, title="Lower boundary")
        upper = self.new_bubble(client, owner, title="Upper boundary")
        outside = self.new_bubble(client, owner, title="Outside the filter")
        with self.app.app_context():
            for bubble, timestamp in ((lower, "2026-02-03 00:00:00"),
                                      (upper, "2026-02-03 23:59:59.999999"),
                                      (outside, "2026-02-04 00:00:00")):
                db.execute("UPDATE Bubbles SET created_at = %s WHERE bubble_id = %s", (timestamp, bubble))
        day = client.get("/dashboard", query_string={"start": "2026-02-03", "end": "2026-02-03", "view": "List"})
        self.assertEqual(day.status_code, 200)
        self.assertIn(b"Lower boundary", day.data)
        self.assertIn(b"Upper boundary", day.data)
        self.assertNotIn(b"Outside the filter", day.data)

        cases = (
            ({"start": "2026-02-29"}, b"Enter a valid date range."),
            ({"start": "2026-02-04", "end": "2026-02-03"}, b"The start date must be on or before the end date."),
            ({"view": "Grid"}, b"Choose a valid view and sort order."),
            ({"sort": "random"}, b"Choose a valid view and sort order."),
            ({"tag": "2147483648"}, b"Choose a valid record."),
            ({"page": "0"}, b"Choose a valid page number."),
            ({"page": "not-a-number"}, b"Choose a valid page number."),
        )
        for filters, message in cases:
            with self.subTest(filters=filters):
                response = client.get("/dashboard", query_string=filters)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.data)

    def test_settings_tags_and_theme_validation(self):
        client, owner, name = self.register()
        before = self.read("SELECT theme_color, default_view, default_sort FROM User_Settings WHERE user_id = %s", (owner,))
        defaults = {"color": "#ABCDEF", "view": "List", "sort": "title"}
        for changes in ({"view": "Grid"}, {"sort": "random"}, {"color": "red"}):
            with self.subTest(preferences=changes):
                self.assertEqual(self.post(client, "/settings", defaults | changes, "/settings").status_code, 400)
        self.assertEqual(self.read("SELECT theme_color, default_view, default_sort FROM User_Settings WHERE user_id = %s", (owner,)), before)

        for values, status, message in (
            ({"name": "  ", "color": "#ABCDEF"}, 400, b"Tag name must contain"),
            ({"name": "a" * 46, "color": "#ABCDEF"}, 400, b"Tag name must contain"),
            ({"name": "Invalid", "color": "#ZZZZZZ"}, 400, b"Enter a color such as"),
            ({"name": "love", "color": "#ABCDEF"}, 409, b"You already have a tag with that name."),
        ):
            with self.subTest(tag=values["name"]):
                response = self.post(client, "/tags/new", values, "/tags/new")
                self.assertEqual(response.status_code, status)
                self.assertIn(message, response.data)
        self.assertEqual(self.read("SELECT COUNT(*) AS n FROM Tags WHERE user_id = %s", (owner,))["n"], 6)

        self.app.config["ADMIN_USERNAME"] = name
        sample = self.read("SELECT hex_color FROM Theme_Presets ORDER BY theme_id LIMIT 1")["hex_color"]
        for values, status, message in (
            ({"name": "a" * 31, "color": sample}, 400, b"Theme name must contain"),
            ({"name": "Validation theme", "color": "invalid"}, 400, b"Enter a color such as"),
            ({"name": "Validation theme", "color": sample}, 409, b"A preset already uses that color."),
        ):
            with self.subTest(theme=values["name"], http_status=status):
                response = self.post(client, "/themes/new", values, "/themes/new")
                self.assertEqual(response.status_code, status)
                self.assertIn(message, response.data)

    def test_transient_database_errors_rollback_and_allow_retry(self):
        client, owner, _ = self.register()
        form = client.get("/bubbles/new")
        values = {
            "csrf_token": hidden(form, "csrf_token"),
            "create_ticket": hidden(form, "create_ticket"),
            "title": "Retry entry",
            "content": "A failure after the insert should roll back.",
            "color": "#F4C2C2",
        }
        for errno in (1205, 1213):
            with self.subTest(mysql_error=errno):
                failure = DatabaseError(msg="internal-error-details", errno=errno)
                with patch("app.diary.replace_tags", side_effect=failure):
                    response = client.post("/bubbles/new", data=values)
                self.assertEqual(response.status_code, 409)
                self.assertIn(b"Another save is in progress.", response.data)
                self.assertNotIn(b"internal-error-details", response.data)
                self.assertIsNone(self.read("SELECT bubble_id FROM Bubbles WHERE user_id = %s", (owner,)))
        self.assertEqual(client.post("/bubbles/new", data=values).location, "/dashboard")
        self.assertEqual(self.read("SELECT COUNT(*) AS n FROM Bubbles WHERE user_id = %s", (owner,))["n"], 1)

    def test_oversized_request_is_rejected_without_writing(self):
        client, owner, _ = self.register()
        self.app.config["MAX_CONTENT_LENGTH"] = 4096
        form = client.get("/bubbles/new")
        response = client.post("/bubbles/new", data={
            "csrf_token": hidden(form, "csrf_token"),
            "create_ticket": hidden(form, "create_ticket"),
            "title": "Oversized entry",
            "content": "x" * 8192,
            "color": "#F4C2C2",
        })
        self.assertEqual(response.status_code, 413)
        self.assertIn(b"Request Entity Too Large", response.data)
        self.assertIsNone(self.read("SELECT bubble_id FROM Bubbles WHERE user_id = %s", (owner,)))


if __name__ == "__main__":
    unittest.main()
