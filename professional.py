"""Optional administrator-operated professional directory. No guessed addresses."""

import os, re, httpx, json
from engine import check, now, log, url, rows, companies


def enabled():
    return bool(os.getenv("HUNTER_API_KEY") and int(os.getenv("HUNTER_DAILY") or 0) > 0)


def hunter(domain, email=None):
    headers = {"X-API-KEY": os.environ["HUNTER_API_KEY"]}
    params = (
        {"email": email}
        if email
        else {"domain": domain, "type": "personal", "department": "hr", "limit": 10}
    )
    endpoint = "email-verifier" if email else "domain-search"
    try:
        with httpx.Client(timeout=25, follow_redirects=False) as client:
            response = client.get(
                "https://api.hunter.io/v2/" + endpoint, headers=headers, params=params
            )
            if response.status_code == 202:
                return "Unknown"
            response.raise_for_status()
            data = response.json()["data"]
            if email:
                return {
                    "valid": "Verified",
                    "accept_all": "Catch-all domain",
                    "invalid": "Invalid",
                    "disposable": "Invalid",
                    "webmail": "Invalid",
                }.get(data["status"], "Unknown")
            leads = []
            for r in data.get("emails", []):
                if (
                    not r.get("first_name")
                    or not r.get("last_name")
                    or not r.get("sources")
                    or not r.get("position")
                ):
                    continue
                if not re.search(
                    r"recruit|talent|campus|university|human resources|early career",
                    r["position"],
                    re.I,
                ):
                    continue
                if not re.fullmatch(
                    r"[a-zA-Z0-9._%+-]+@" + re.escape(domain), r["value"]
                ):
                    continue
                ref = r["sources"][0]["uri"]
                if not ref.startswith("https://"):
                    continue
                url(ref)
                leads.append(
                    dict(
                        person=r["first_name"] + " " + r["last_name"],
                        title=r["position"],
                        reference=ref,
                        email=r["value"],
                    )
                )
            return leads
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        check(
            False,
            "Directory request failed. Check provider availability and quota.",
            502,
        )


def query(database, org, actor, c, action):
    check(enabled(), "Hunter is disabled", 403)
    check(action in ("verify", "directory"), "Unknown operation")
    with database(org) as db:
        used = db.execute(
            "SELECT COUNT(*) FROM events WHERE agent='Hunter' AND action='Requested' AND stamp>=?",
            (now()[:10],),
        ).fetchone()[0]
        check(
            used < int(os.environ["HUNTER_DAILY"]),
            "Directory request limit reached",
            429,
        )
        x = next(
            (r for r in companies(db, rows(db, "config")[0], []) if r["id"] == c), None
        )
        check(x and not x["blocked"], "Employer unavailable or restricted")
        email = x.get("email") if action == "verify" else None
        check(email or action == "directory", "Record a business email first")
        log(db, c, "Hunter", "Requested", action, actor)
    result = hunter(x["domain"], email)
    with database(org) as db:
        if action == "directory":
            suppressed = {r["email"] for r in rows(db, "suppression")}
            return (
                [r for r in result if r["email"].lower() not in suppressed]
                if isinstance(result, list)
                else []
            )
        raw = db.execute(
            "SELECT data FROM contacts WHERE company=? AND email=?", (c, email)
        ).fetchone()
        check(
            raw
            and not db.execute(
                "SELECT 1 FROM suppression WHERE email=?", (email,)
            ).fetchone(),
            "Contact changed or suppressed",
        )
        p = json.loads(raw[0])
        check(not p.get("restriction"), "Contact restricted")
        p.update(
            verification=result,
            verificationProvider="Hunter",
            verifiedAt=now(),
            checked=now()[:10] if result == "Verified" else "",
        )
        db.execute("UPDATE contacts SET data=? WHERE company=?", (json.dumps(p), c))
        db.execute(
            "UPDATE drafts SET state='Review' WHERE company=? AND state IN ('Scheduled','Approved')",
            (c,),
        )
        log(db, c, "Hunter", "Verification", result, actor)
        return result
