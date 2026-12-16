import unittest, json, io, zipfile, csv
import discovery as d, engine, exports
from openpyxl import load_workbook


class MarketV2(unittest.TestCase):
    def test_plan(self):
        terms = d.index(json.dumps(d.planner(engine.cfg0)))
        self.assertEqual(len(d.FAMILIES), 10)
        for i, t in enumerate(d.FAMILIES.values()):
            for title in t:
                self.assertTrue(d.category(title, terms), title)
        for title, i in [
            ("Founder’s Office", 4),
            ("GTM Analyst", 5),
            ("Technology Management Associate", 1),
            ("Business Operations Analyst", 6),
            ("Product Manager", 3),
        ]:
            self.assertEqual(d.category(title, terms), list(d.FAMILIES)[i])

    def test_pages(self):
        config = {"scanner": {"pageSize": 1}}
        m = d.registry()["paytm"]
        cp = {}

        def fetch(u):
            n = int(u.split("skip=")[1])
            return json.dumps(
                []
                if n >= 2
                else [
                    dict(
                        text="AI Engineer",
                        hostedUrl="https://jobs.lever.co/paytm/" + str(n),
                        id=n + 1,
                    )
                ]
            )

        with self.assertRaises(d.Budget):
            d.scan("paytm", m, config, d.counters("paytm", m, 1), fetch, cp)
        self.assertEqual(cp["offset"], 1)
        out = d.scan("paytm", m, config, d.counters("paytm", m, 2), fetch, cp)
        self.assertEqual(len(out), 2)
        self.assertIsNone(out[0]["salary"])
        self.assertEqual(
            len(
                d.merge(
                    [
                        dict(out[0], city="Delhi"),
                        dict(out[1], city="Delhi", provider="careers"),
                    ],
                    "paytm.com",
                )
            ),
            1,
        )

    def test_directory(self):
        p = d.portfolio(
            lambda u: json.dumps(
                [
                    dict(
                        name="Acme",
                        status="Active",
                        all_locations="Delhi, India",
                        website="https://acme.example",
                        slug="acme",
                    )
                ]
            )
        )
        self.assertEqual(p[0]["source"], "https://www.ycombinator.com/companies/acme")

    def test_careers(self):
        self.assertEqual(
            d.detect_ats("https://jobs.lever.co/paytm"), ("lever", "paytm")
        )
        m = dict(
            name="Acme",
            provider="careers",
            careers="https://acme.example/jobs",
            website="https://acme.example",
        )
        out = d.scan(
            "acme",
            m,
            {},
            d.counters("acme", m, 1),
            lambda u: (
                b'<script type="application/ld+json">{"@type":"JobPosting","title":"GTM Associate","url":"https://acme.example/a"}</script>'
            ),
        )
        self.assertEqual(out[0]["role"], "GTM Associate")

    def test_formula(self):
        self.assertTrue(exports.safe(' =HYPERLINK("x")').startswith("'"))


class Professional(unittest.TestCase):
    def test_contact_status(self):
        from unittest.mock import patch
        import professional, os

        with (
            patch.dict(os.environ, HUNTER_API_KEY="fixture"),
            patch.object(professional.httpx, "Client") as client,
        ):
            reply = client.return_value.__enter__.return_value.get.return_value
            for code, status in [
                ("accept_all", "Catch-all domain"),
                ("invalid", "Invalid"),
                ("valid", "Verified"),
                ("unknown", "Unknown"),
            ]:
                reply.json.return_value = {"data": {"status": code}}
                self.assertEqual(
                    professional.hunter("vendor.example", "work@vendor.example"), status
                )
            reply.json.return_value = {
                "data": {
                    "emails": [
                        dict(
                            first_name="A",
                            last_name="B",
                            position="Campus recruiting",
                            sources=[dict(uri="https://vendor.example/careers")],
                            value="a@other.example",
                        )
                    ]
                }
            }
            self.assertEqual(professional.hunter("vendor.example"), [])
