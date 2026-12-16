"""Bounded deterministic agents. Only administrator-configured feeds can be fetched."""

import re, json, html, httpx
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree import ElementTree
from engine import (
    now,
    check,
    url,
    skills,
    kinds,
    add,
    save_contact,
    log,
    rows,
    companies,
    compose,
    match,
)


def text(raw):
    return " ".join(re.sub("<[^>]+>", " ", html.unescape(raw or "")).split())[:60000]


def get(endpoint):
    with httpx.stream("GET", endpoint, timeout=12, follow_redirects=False) as r:
        r.raise_for_status()
        data = bytearray()
        for b in r.iter_bytes():
            data.extend(b)
            check(len(data) < 16000000, "Feed too large")
        return bytes(data)


def postings(board, mapping):
    check(re.fullmatch("[A-Za-z0-9_-]{1,80}", board), "Invalid board")
    kind = mapping.get("provider", "greenhouse")
    if kind == "greenhouse":
        for j in json.loads(
            get(
                "https://boards-api.greenhouse.io/v1/boards/"
                + board
                + "/jobs?content=true"
            )
        )["jobs"][:500]:
            yield (
                j["title"],
                j["location"]["name"],
                j["absolute_url"],
                j.get("first_published"),
                text(j.get("content")),
            )
    elif kind == "lever":
        for j in json.loads(
            get("https://api.lever.co/v0/postings/" + board + "?mode=json&limit=500")
        )[:500]:
            yield (
                j["text"],
                j["categories"].get("location", "Unknown"),
                j["hostedUrl"],
                None,
                text(
                    j.get("descriptionPlain", "")
                    + " "
                    + " ".join(t.get("content", "") for t in j.get("lists", []))
                ),
            )
    elif kind == "ashby":
        for j in json.loads(
            get("https://api.ashbyhq.com/posting-api/job-board/" + board)
        )["jobs"][:500]:
            if j.get("isListed", True):
                yield (
                    j["title"],
                    j.get("location", "Unknown"),
                    j["jobUrl"],
                    j.get("publishedAt"),
                    text(j.get("descriptionPlain")),
                )
    else:
        check(kind == "rss", "Unknown provider")


def announcements(m, cfg):
    endpoint = m.get("rss")
    if not endpoint:
        return
    domain = url(m["website"])
    check(url(endpoint) == domain, "Use an official feed on the company domain")
    raw = get(endpoint)
    check(
        b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(), "Unsafe XML"
    )
    for node in ElementTree.fromstring(raw).findall(".//item")[:40]:
        link = node.findtext("link", "")
        if not link.startswith("https://") or url(link) != domain:
            continue
        try:
            date = (
                parsedate_to_datetime(node.findtext("pubDate", "")).date().isoformat()
            )
        except (TypeError, ValueError):
            continue
        if not now(-45)[:10] <= date <= now()[:10]:
            continue
        title = text(node.findtext("title"))[:250]
        for pattern, kind in [
            ("capability cent|\\bgcc\\b", "GCC expansion"),
            ("raises|funding|series [abc]", "Funding round"),
            ("new office|opens.*office", "New office"),
            ("artificial intelligence|\\bAI\\b", "AI initiative"),
            ("launches|unveils", "Product launch"),
        ]:
            if re.search(pattern, title, re.I):
                yield dict(
                    source=link,
                    evidence=title,
                    kind=kind,
                    confidence=60,
                    verified=True,
                    published=date,
                    expires=now(14)[:10],
                    expansion=True,
                    role=m.get("potential_role", "Unknown"),
                    city=m.get("city", "Unknown"),
                    skills=[],
                    years=None,
                    salary=None,
                )
                break


def discover(board, m, cfg):
    output = []
    for title, city, link, pub, desc in postings(board, m):
        title = text(title)[:160]
        target = next(
            (
                r
                for r in sorted(cfg["roles"], key=len, reverse=True)
                if r.lower() in title.lower()
            ),
            None,
        )
        if not target:
            continue
        if not link.startswith("https://"):
            continue
        host = url(link)
        if not any(
            host == d or host.endswith("." + d)
            for d in [url(m["website"]), "greenhouse.io", "lever.co", "ashbyhq.com"]
        ):
            continue
        city = text(city)[:120]
        found = [
            s for s in skills if re.search(r"\b" + re.escape(s) + r"\b", desc, re.I)
        ]
        yrs = re.search(
            r"\b(\d{1,2})\+? years? (?:of )?(?:relevant |professional )?experience",
            desc,
            re.I,
        )
        output.append(
            dict(
                source=link,
                evidence=f"{title} · {city} · "
                + (desc[:300] or "Official job listing"),
                kind="Open roles",
                confidence=90,
                verified=True,
                published=(pub or "")[:10],
                expires=now(3)[:10],
                expansion=False,
                role=title,
                city=city,
                skills=found,
                years=int(yrs[1]) if yrs else None,
                salary=None,
            )
        )
    output.extend(announcements(m, cfg))
    return list({s["source"]: s for s in output}.values())[:80]


def analyze(db, board, m, cfg, signals):
    domain = url(m["website"])
    current = db.execute(
        "SELECT id,data FROM companies WHERE domain=?", (domain,)
    ).fetchone()
    if not signals:
        if current:
            old = db.execute(
                "SELECT data FROM signals WHERE company=?", (current[0],)
            ).fetchone()
            s = json.loads(old[0])
            if s.get("board") == board:
                s["verified"] = False
                db.execute(
                    "UPDATE signals SET data=? WHERE company=?",
                    (json.dumps(s), current[0]),
                )
                db.execute(
                    "UPDATE drafts SET state='Review' WHERE company=? AND state IN ('Approved','Scheduled')",
                    (current[0],),
                )
                log(db, current[0], "Hiring Signal", "No longer listed", board)
        return
    students = rows(db, "students")
    verified = sum(1 for s in students if s["verified"] and s["consent"])

    def rank(s):
        result = match(s, students, cfg)
        return (
            result["explicit"],
            result["eligible"],
            result["geo"],
            s["years"] is not None and s["years"] <= cfg["years"],
            result["score"],
        )

    primary = max(signals, key=rank)
    s = dict(primary, board=board)
    d = dict(
        name=m["name"],
        website=m["website"],
        context=m.get("context", "Official employer listing")
        + " · "
        + str(len(signals))
        + " matching signals",
        industry=m.get("industry", "Unknown"),
        segment=m.get("segment", "Emerging"),
        owner=m.get("owner", "Unassigned"),
    )
    for k in ["city", "role", "skills", "years", "salary"]:
        d[k] = s.pop(k)
    if not current:
        c = add(db, d, s)
    else:
        c = current[0]
        d.pop("name")
        d["owner"] = json.loads(current[1])["owner"]
        prev = db.execute(
            "SELECT source,data FROM signals WHERE company=?", (c,)
        ).fetchone()
        source = s.pop("source")
        if (
            prev[0] != source
            or json.loads(prev[1])["evidence"] != s["evidence"]
            or json.loads(current[1]) != d
        ):
            db.execute(
                "UPDATE drafts SET state='Research requested' WHERE company=? AND state IN ('Review','Scheduled','Approved')",
                (c,),
            )
        db.execute("UPDATE companies SET data=? WHERE id=?", (json.dumps(d), c))
        db.execute(
            "UPDATE signals SET source=?,retrieved=?,data=? WHERE company=?",
            (source, now(), json.dumps(s), c),
        )
    for sig in signals:
        db.execute(
            "INSERT INTO evidence VALUES(?,?,?,?) ON CONFLICT(source) DO UPDATE SET stamp=excluded.stamp,data=excluded.data WHERE evidence.company=excluded.company",
            (c, sig["source"], now(), json.dumps(sig)),
        )
    log(db, c, "Employer Research", "Sources normalized", len(signals))
    log(db, c, "Cohort Intelligence", "Authorized profiles", verified)
    if (
        m.get("contact")
        and not db.execute("SELECT 1 FROM contacts WHERE company=?", (c,)).fetchone()
    ):
        p = m["contact"]
        save_contact(
            db,
            c,
            dict(
                person=p["person"],
                title=p["title"],
                email=p["email"],
                reference=p["reference"],
                checked=False,
                restriction="",
            ),
            now(),
        )
    x = next(r for r in companies(db, cfg, students) if r["id"] == c)
    log(
        db,
        c,
        "Opportunity Matching",
        "Scored",
        json.dumps([x["score"], x["points"], x["coverage"]]),
    )
    log(
        db,
        c,
        "Stakeholder Intelligence",
        "Verified" if x.get("checked") else "Verify professional contact",
        x.get("reference", m["website"]),
    )
    log(db, c, "Recruitment Proposition", x["format"], ", ".join(x["fits"]))
    if (
        x["eligible"]
        and x["score"] >= 70
        and x["coverage"] >= 60
        and x.get("checked")
        and not x["blocked"]
        and x["current"]
        and verified
    ):
        if (
            not db.execute(
                "SELECT 1 FROM drafts WHERE company=? AND state!='Research requested'",
                (c,),
            ).fetchone()
            and not db.execute(
                "SELECT 1 FROM responses WHERE company=?", (c,)
            ).fetchone()
        ):
            db.execute(
                "INSERT INTO drafts VALUES(NULL,?,'Review',?)",
                (c, json.dumps(compose(x, cfg))),
            )
            log(db, c, "Personalized Outreach", "Awaiting human approval")
