import unittest, tempfile, secrets, json, os, hashlib, base64, httpx
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet
import app as a, integrations as io, research


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.org = "qa_" + secrets.token_hex(6)
        self.sender = "admin@campus.example"
        self.provider = "google"
        self.messages = []
        self.calls = []
        self.fail = False
        self.occupied = False
        self.db = os.getenv("TEST_DATABASE_URL", "")
        env = patch.dict(
            os.environ,
            OUTBOUND="approved",
            DATABASE_URL=self.db,
            SENDER=self.sender,
            TOKEN_KEY=Fernet.generate_key().decode(),
            PUBLIC_URL="https://testserver",
            GOOGLE_CLIENT_ID="g",
            GOOGLE_CLIENT_SECRET="random",
            MICROSOFT_CLIENT_ID="m",
            MICROSOFT_CLIENT_SECRET="random",
            BOARDS=json.dumps(
                {"vendor": dict(website="https://vendor.example", name="Vendor")}
            ),
        )
        env.start()
        self.addCleanup(env.stop)
        a.DATA = Path(tmp.name)
        a.DEMO = False
        a.limits.clear()
        digest = hashlib.scrypt(b"test", salt=b"salt", n=16384, r=8, p=1).hex()
        a.accounts = {
            "admin": dict(
                org=self.org, role="admin", password_hash=b"salt".hex() + ":" + digest
            )
        }
        self.client = TestClient(
            a.app, base_url="https://testserver", headers={"X-Covalent": "1"}
        )
        self.client.auth = ("admin", "test")
        self.addCleanup(self.client.close)
        for obj, name, value in [
            (io.httpx, "post", self.token),
            (io.httpx, "request", self.request),
            (research, "get", self.board),
        ]:
            m = patch.object(obj, name, value)
            m.start()
            self.addCleanup(m.stop)

    def token(self, url, data, **kw):
        assert data.get("code_verifier") or data.get("refresh_token")
        return httpx.Response(
            200,
            json=dict(
                access_token="access-value",
                refresh_token="refresh-value",
                expires_in=3600,
            ),
            request=httpx.Request("POST", url),
        )

    def board(self, url):
        return json.dumps(
            {
                "jobs": [
                    dict(
                        title="AI Engineer",
                        location={"name": "Bengaluru"},
                        absolute_url="https://vendor.example/role",
                        content="Python SQL 1 year of experience",
                    ),
                    dict(
                        title="Data Analyst",
                        location={"name": "Remote"},
                        absolute_url="https://vendor.example/data",
                        content="SQL",
                    ),
                ]
            }
        ).encode()

    def request(self, method, url, **kw):
        self.calls.append(url)
        assert kw["headers"]["Authorization"] == "Bearer access-value"
        g = self.provider == "google"
        if url in [io.GMAIL + "/profile", io.GRAPH]:
            data = dict(emailAddress=self.sender, mail=self.sender)
        elif url.endswith("/messages/send") or url.endswith("/sendMail"):
            if self.fail:
                raise httpx.ReadTimeout("unknown")
            data = {"id": "mail-id"} if g else None
        elif url.endswith("/messages"):
            data = {"messages" if g else "value": self.messages}
        elif url.endswith("/messages/abc"):
            data = dict(
                payload=dict(
                    headers=[dict(name="From", value="talent@vendor.example")],
                    mimeType="text/plain",
                    body=dict(
                        data=base64.urlsafe_b64encode(
                            b"Please schedule a meeting"
                        ).decode()
                    ),
                ),
                body=dict(content="Please schedule a meeting"),
            )
        elif url.endswith("/freeBusy") or url.endswith("/getSchedule"):
            busy = (
                [dict(start="2020-01-01T00:00:00Z", end="2090-01-01T00:00:00Z")]
                if self.occupied
                else []
            )
            data = (
                {"calendars": {"primary": {"busy": busy}}}
                if g
                else {"value": [{"scheduleItems": []}]}
            )
        elif "/events" in url:
            data = {"id": "event-id"}
        else:
            raise AssertionError(url)
        return httpx.Response(
            200 if data else 202, json=data, request=httpx.Request(method, url)
        )

    def get(self):
        return self.client.get("/api").json()

    def post(self, path, i=0, status=200, **p):
        resp = self.client.post(
            path if path.startswith("/") else "/api/" + path, json=dict(id=i, data=p)
        )
        self.assertEqual(resp.status_code, status, resp.text[:180])
        return resp.json()

    def connect(self):
        k = self.provider
        params = parse_qs(urlsplit(self.post("/connect/" + k)["url"]).query)
        self.assertIn("code_challenge", params)
        r = self.client.get(
            "/oauth/" + k + "/callback",
            params={"code": "code", "state": params["state"][0]},
            follow_redirects=False,
        )
        self.assertEqual(r.status_code, 303, r.text)
        self.assertEqual(
            self.client.get(
                "/oauth/" + k + "/callback",
                params={"code": "code", "state": params["state"][0]},
            ).status_code,
            403,
        )
        self.assertNotIn("refresh-value", str(self.get()))
        with a.database(self.org) as db:
            secret = db.execute("SELECT secret FROM mailbox").fetchone()[0]
            self.assertNotIn("refresh-value", secret)
            d = io.unseal(secret)
            d["expires"] = 1
            db.execute("UPDATE mailbox SET secret=?", (io.seal(d),))

    def prepare(self):
        self.connect()
        self.post(
            "student",
            alias="id",
            verified=True,
            consent=True,
            resume="Python SQL",
            experience=1,
            project="Project",
        )
        self.post("discover")
        a.tick(self.org)
        s = self.get()
        self.assertEqual(len(s["evidence"]), 2, s["events"][:1])
        self.post(
            "contact",
            1,
            person="Campus Lead",
            title="Lead",
            email="talent@vendor.example",
            checked=True,
            reference="https://vendor.example/contact",
            restriction="",
        )
        self.post("draft", 1, kind="Initial outreach")
        self.post("send", 1, 422)
        self.post("approve", 1)

    def run_flow(self):
        self.prepare()
        self.post("send", 1)
        self.assertEqual(self.get()["drafts"][0]["state"], "Submitted")
        self.post("send", 1, 422)
        self.messages = [
            {
                "id": "abc",
                "from": {"emailAddress": {"address": "talent@vendor.example"}},
            }
        ]
        self.post("/office/sync")
        self.post("/office/sync")
        self.assertEqual(
            [r["category"] for r in self.get()["responses"]], ["Meeting requested"]
        )
        slot = self.post("/office/slots")[0]
        self.post(
            "book",
            1,
            slot=slot,
            confirmed=True,
            invite=True,
            recipient="talent@vendor.example",
        )
        self.assertEqual(self.get()["meetings"][0]["confirmation"], "event-id")
        self.post("outcome", 1, meeting=1, outcome="Recruitment opportunity")
        self.post("/office/disconnect")
        self.assertIsNone(self.get()["office"]["account"])

    def test_google(self):
        self.run_flow()

    def test_microsoft(self):
        self.provider = "microsoft"
        self.run_flow()

    def test_timeout(self):
        self.prepare()
        self.fail = True
        self.post("send", 1)
        self.assertEqual(self.get()["drafts"][0]["state"], "Uncertain")
        self.post("send", 1, 422)
        self.assertEqual(sum(url.endswith("/messages/send") for url in self.calls), 1)

    def test_self_only(self):
        self.prepare()
        os.environ["OUTBOUND"] = "self-test"
        self.post("send", 1, 403)
        self.post("/office/email")
        self.post("/office/email", 0, 409)
        self.post("/office/calendar")
        self.post("/office/calendar", 0, 409)

    def test_geography_and_seniority(self):
        s = dict(
            kind="Open roles",
            verified=True,
            expires=a.now(1)[:10],
            confidence=90,
            skills=[],
            years=None,
            salary=None,
            expansion=False,
            city="Bangalore, India",
            role="Staff AI Engineer",
        )
        result = a.match(s, [], a.cfg0)
        self.assertTrue(result["geo"])
        self.assertFalse(result["eligible"])
        self.assertEqual(result["points"][2], 0)

    def test_sender_lock(self):
        with patch.dict(os.environ, SELF_ONLY="1", OUTBOUND="approved"):
            with self.assertRaises(a.HTTPException):
                io.policy("talent@vendor.example")
            io.policy(self.sender)

    def test_slot_conflict(self):
        self.connect()
        self.occupied = True
        self.assertEqual(self.post("/office/slots"), [])

    def test_mismatch(self):
        self.sender = "unexpected@example.com"
        url = self.post("/connect/google")["url"]
        state = parse_qs(urlsplit(url).query)["state"][0]
        r = self.client.get(
            "/oauth/google/callback", params=dict(code="code", state=state)
        )
        self.assertEqual(r.status_code, 403)

    def test_sources(self):
        with patch.object(
            research,
            "get",
            return_value=b'{"jobs":[{"title":"AI Engineer","location":"Remote","jobUrl":"https://jobs.ashbyhq.com/example","descriptionPlain":"SQL"}]}',
        ):
            self.assertEqual(
                research.discover(
                    "test",
                    {"provider": "ashby", "website": "https://vendor.example"},
                    a.cfg0,
                )[0]["skills"],
                ["SQL"],
            )
        with patch.object(
            research,
            "get",
            return_value=b'[{"text":"AI Engineer","categories":{},"hostedUrl":"https://jobs.lever.co/example"}]',
        ):
            self.assertEqual(
                len(
                    research.discover(
                        "test",
                        {"provider": "lever", "website": "https://vendor.example"},
                        a.cfg0,
                    )
                ),
                1,
            )

    def test_rss(self):
        from email.utils import formatdate

        xml = f"<rss><channel><item><title>New office in Bengaluru</title><pubDate>{formatdate()}</pubDate><link>https://vendor.example/news</link></item></channel></rss>"
        with patch.object(research, "get", return_value=xml.encode()):
            sig = research.discover(
                "news",
                dict(
                    provider="rss",
                    website="https://vendor.example",
                    rss="https://vendor.example/feed",
                ),
                a.cfg0,
            )[0]
            self.assertEqual(sig["kind"], "New office")


if __name__ == "__main__":
    unittest.main()


class MarketFlow(unittest.TestCase):
    setUp = Flow.setUp
    token = Flow.token
    request = Flow.request
    board = Flow.board

    def scan(self, cmd, data={}):
        r = self.client.post("/v2/scan/" + cmd, json={"data": data})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_scan_and_files(self):
        import csv, zipfile, io, exports
        from openpyxl import load_workbook

        self.scan("start", dict(boards=["vendor"]))
        self.scan("cancel")
        self.scan("resume")
        self.assertEqual(self.scan("step")["status"], "Complete")
        self.scan("start", dict(boards=["vendor"], refresh=True))
        self.scan("step")
        s = self.client.get("/api").json()
        self.assertEqual(len(s["listings"]), 2)
        self.assertEqual(s["companies"][0]["openCount"], 2)
        self.assertFalse(any(j["qualified"] for j in s["listings"]))
        self.assertEqual(len(s["diagnostics"]), 2)

        def file(k):
            r = self.client.post("/v2/download/" + k, json={})
            self.assertEqual(r.status_code, 200)
            return io.BytesIO(r.content)

        book = load_workbook(file("xlsx"), read_only=True)
        self.assertEqual(book.sheetnames, list(exports.COLUMNS))
        with zipfile.ZipFile(file("zip")) as z:
            self.assertEqual(len(z.namelist()), 7)
            for k, header in exports.COLUMNS.items():
                data = list(
                    csv.reader(io.StringIO(z.read(k + ".csv").decode("utf-8-sig")))
                )
                self.assertEqual(data[0], header)
                self.assertEqual(len(data) + 1, book[k].max_row)
        self.assertEqual(book["Jobs_Master"].max_row, 4)
        book.close()

    def test_failure(self):
        self.scan("start", dict(boards=["vendor"]))
        with patch.object(research, "get", side_effect=ValueError("private-token")):
            self.assertEqual(self.scan("step")["attempt"], 1)
        s = self.client.get("/api").json()
        self.assertEqual(s["diagnostics"][0]["error"], "ValueError")
        self.assertNotIn("private-token", str(s))
