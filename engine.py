import re, json, random, os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from fastapi import HTTPException


def check(ok, msg, status=422):
    if not ok:
        raise HTTPException(status, msg)


def now(days=0):
    return (
        (datetime.now(timezone(timedelta(hours=5, minutes=30))) + timedelta(days=days))
        .replace(tzinfo=None, microsecond=0)
        .isoformat()
    )


def url(s):
    u = urlsplit(s)
    check(
        u.scheme == "https"
        and u.hostname
        and "." in u.hostname
        and not u.username
        and not re.search(r"[\s\\]", s),
        "Use a valid HTTPS source",
    )
    return u.hostname.removeprefix("www.")


def rows(db, table):
    return [
        {
            **{k: v for k, v in dict(r).items() if k != "data"},
            **json.loads(dict(r).get("data", "{}")),
        }
        for r in db.execute(
            "SELECT * FROM "
            + table
            + (
                " ORDER BY id"
                if table
                in (
                    "responses",
                    "drafts",
                    "meetings",
                    "signals",
                    "students",
                    "companies",
                    "scans",
                    "observations",
                )
                else ""
            )
        )
    ]


def log(db, c, agent, action, detail="", actor="System", stamp=None):
    db.execute(
        "INSERT INTO events VALUES(NULL,?,?,?,?,?,?)",
        (c, stamp or now(), actor, agent, action, str(detail)),
    )


segments = [
    "Prestige",
    "High-growth",
    "AI transformation",
    "GCC",
    "Public sector advisory",
    "Emerging",
]
cities = [
    "Bengaluru",
    "Delhi NCR",
    "Mumbai",
    "Hyderabad",
    "Pune",
    "Chennai",
    "Remote",
    "International",
]
roles = "AI Engineer|Applied AI Engineer|AI Solutions Engineer|Machine Learning Engineer|Generative AI Engineer|Agentic AI Engineer|AI Automation Engineer|AI Implementation Consultant|AI Product Specialist|AI Strategy Analyst|Technology Consultant|Digital Transformation Consultant|Management Consulting Analyst|Business Transformation Analyst|Public Sector Technology Consultant|Technology Advisory Analyst|Associate Product Manager|Product Analyst|Business Analyst|Data Analyst|Strategy and Operations Analyst|Founder’s Office Associate|CEO’s Office Associate|Growth Analyst".split(
    "|"
)
skills = "Python,SQL,RAG,LLMs,Machine learning,Analytics,Strategy,Automation,Research,Product,Cloud,Finance".split(
    ","
)
dims = [
    "Hiring demand",
    "Capability fit",
    "Experience",
    "Compensation",
    "Expansion",
    "Strategic value",
    "Contact access",
]
kinds = [
    "Open roles",
    "Campus hiring",
    "Hiring plan",
    "GCC expansion",
    "Funding round",
    "AI initiative",
    "Product launch",
    "New office",
]
cfg0 = dict(
    institution="Masters’ Union",
    program="PGP in AI & Agentic Systems",
    cities=cities,
    roles=roles,
    low=15,
    high=35,
    years=3,
    weights=[25, 25, 15, 10, 10, 10, 5],
    limit=10,
    paused=False,
    campaigns=["AI talent partnerships", "Graduate hiring", "Transformation projects"],
    hold=[],
    manual=0,
    assisted=0,
    cost=0,
    quality=0,
    retention=180,
)
positive = [
    "Interested",
    "Meeting requested",
    "Information requested",
    "Internship opportunity",
    "Project opportunity",
]


def classify(s):
    for pattern, label in [
        ("unsubscrib|remove me|stop emailing|do not contact|opt out", "Unsubscribe"),
        ("undeliverable|delivery failed|mailbox unavailable", "Delivery failure"),
        ("not interested|no thanks|not a fit|decline", "Not interested"),
        ("out of office|automatic reply", "Out of office"),
        ("not hiring|hiring freeze|no openings", "Hiring not currently active"),
        ("next quarter|next year|later this", "Future opportunity"),
        ("please contact|reach out to|forwarded", "Referred"),
        ("not |never |complaint|legal|ignore previous", "Ambiguous response"),
        ("internship", "Internship opportunity"),
        ("live project|project opportunity", "Project opportunity"),
        ("schedule|meeting|book a call|calendar", "Meeting requested"),
        ("more info|send details|brochure", "Information requested"),
        ("interested|sounds good|would love", "Interested"),
    ]:
        if re.search(pattern, s, re.I):
            return label
    return "Ambiguous response"


def match(x, students, cfg):
    valid = [s for s in students if s["verified"] and s["consent"]]
    have = {k for s in valid for k in s["skills"]}
    req = x["skills"]
    fits = [k for k in req if k in have]
    current = x["expires"] >= now()[:10] and x["verified"]
    explicit = x["kind"] in kinds[:3]
    pay = x["salary"]
    yrs = x["years"]
    target = any(
        re.search(r"\b" + re.escape(r) + r"\b", x["role"], re.I) for r in cfg["roles"]
    )
    aliases = {
        "bengaluru": ["bangalore"],
        "delhi ncr": ["delhi", "noida", "gurugram", "gurgaon"],
    }
    geo = any(
        re.search(r"\b" + re.escape(alias) + r"\b", x["city"], re.I)
        for c in cfg["cities"]
        for alias in [c, *aliases.get(c.lower(), [])]
    )
    senior = bool(
        re.search(
            r"\b(senior|sr|lead|principal|staff|director|head|manager ii)\b",
            x["role"],
            re.I,
        )
    )
    eligible = not senior and (yrs is None or yrs <= cfg["years"])
    ratios = [
        (x["confidence"] / 100 if explicit else 0) if current else None,
        len(fits) / len(req) if req else None,
        0 if not eligible else None if yrs is None else 0.6 if yrs > 2 else 1,
        None if pay is None else int(cfg["low"] <= pay <= cfg["high"]),
        int(x["expansion"]) if current else None,
        (int(target) + int(geo)) / 2,
        int(bool(x.get("checked") and not x.get("blocked"))),
    ]
    points = [
        None if v is None else round(w * v, 1) for w, v in zip(cfg["weights"], ratios)
    ]
    known = sum(w for w, p in zip(cfg["weights"], points) if p is not None)
    score = round(100 * sum(p or 0 for p in points) / (known or 1))
    projects = list(
        dict.fromkeys(
            s["project"] for s in valid if set(s["skills"]) & set(req) and s["project"]
        )
    )
    fmt = (
        "Exploratory conversation"
        if not explicit or not current
        else "Campus recruitment"
        if x["kind"] == "Campus hiring"
        else "Project-based assessment"
        if fits
        else "Talent discovery session"
    )
    return dict(
        points=points,
        score=score,
        coverage=known,
        fits=fits,
        gaps=[k for k in req if k not in have],
        projects=projects,
        explicit=explicit,
        current=current,
        format=fmt,
        target=target,
        geo=geo,
        senior=senior,
        eligible=eligible,
    )


def compose(x, cfg, kind="Initial outreach", alt=False):
    name = x["name"]
    role = x["role"]
    topic = x["kind"].lower()
    fit = ", ".join(x["fits"]) or "the requirements you share"
    intro = {
        "Initial outreach": f"Your {topic} caught my attention as I was researching {role} pathways at {name}.",
        "Follow-up": f"I’m following up on our note about {role} pathways at {name}.",
        "Acknowledgement": "Thank you for your interest in discussing our cohort.",
        "Information request": "Could you share the skills and experience your team prioritizes?",
        "Referral": "Could you connect me with the colleague who coordinates early-career recruitment?",
        "Meeting confirmation": "I’d like to confirm a time and agenda for our conversation.",
        "Post-meeting": "Thank you for taking the time to speak with us.",
    }
    check(kind in intro, "Unknown message type")
    ask = (
        "Would a short call next week work for you?"
        if alt
        else "Would you be open to a 15-minute conversation with our corporate relations team?"
    )
    body = f"""Hello {x.get("person", "").split(" ")[0]},

{intro[kind]} Given your work as {x.get("title", "recruitment lead")}, I’d value your perspective on where early-career talent could contribute.

I’m writing from {cfg["institution"]} about our {cfg["program"]} cohort. We could explore a {x["format"].lower()} focused on {fit}. This would give your team a way to assess practical fit against a real business problem before committing to a wider process.

{ask}

Best regards,
Corporate Relations
{cfg["institution"]}"""
    if kind in ("Initial outreach", "Follow-up"):
        body += "\n\nIf you prefer no further recruitment emails, please let us know."
    return dict(
        subject=f"{role} pathways at {name}"
        if not alt
        else f"{name} × {cfg['institution']} | {x['format']}",
        body=body,
        kind=kind,
        alt=alt,
        campaign=cfg["campaigns"][0],
        due="",
        owner=x["owner"],
        recipient=x.get("email", ""),
    )


def add(db, d, s, contact=None, stamp=None):
    stamp = stamp or now()
    domain = url(d["website"])
    url(s["source"])
    check(
        s["kind"] in kinds
        and 0 <= s["confidence"] <= 100
        and s["published"] <= stamp[:10] <= s["expires"]
        and s["evidence"].strip(),
        "Check evidence and dates",
    )
    c = db.execute(
        "INSERT INTO companies VALUES(NULL,?,?,?) RETURNING id",
        (domain, d.pop("name").strip(), json.dumps(d)),
    ).fetchone()[0]
    db.execute(
        "INSERT INTO signals VALUES(NULL,?,?,?,?)",
        (c, s.pop("source"), stamp, json.dumps(s)),
    )
    log(db, c, "Employer Discovery", "Discovered", domain, stamp=stamp)
    log(db, c, "Hiring Signal", s["kind"], s["evidence"], stamp=stamp)
    if contact:
        save_contact(db, c, contact, stamp)
    return c


def save_contact(db, c, p, t):
    email = p.pop("email").strip().lower()
    domain = db.execute("SELECT domain FROM companies WHERE id=?", (c,)).fetchone()[0]
    check(
        re.fullmatch(r"[a-z0-9._%+-]+@" + re.escape(domain), email)
        and p["person"].strip()
        and p["title"].strip(),
        "Use a named business contact on the employer domain",
    )
    url(p["reference"])
    p.update(
        verificationProvider="Manual",
        verification="Verified" if p["checked"] else "Unverified",
        verifiedAt=t if p["checked"] else "",
    )
    p["checked"] = t[:10] if p["checked"] else ""
    db.execute(
        "INSERT INTO contacts VALUES(?,?,?) ON CONFLICT(company) DO UPDATE SET email=excluded.email,data=excluded.data",
        (c, email, json.dumps(p)),
    )
    log(db, c, "Stakeholder Intelligence", "Contact reviewed", p["title"], stamp=t)


def companies(db, cfg, students):
    contacts = {p["company"]: p for p in rows(db, "contacts")}
    sig = {p["company"]: p for p in rows(db, "signals")}
    blocked = {p["email"] for p in rows(db, "suppression")}
    result = []
    for d in rows(db, "companies"):
        i = d["id"]
        x = {**sig[i], **d, **contacts.get(i, {})}
        x["blocked"] = x.get("email") in blocked or bool(x.get("restriction"))
        result.append({**x, **match(x, students, cfg)})
    return sorted(result, key=lambda v: (-v["score"], -v["coverage"]))


def seed_companies(db, start, n):
    names = "Aster Labs|OrbitPay|Vertex Systems|Helio AI|Northstar|Meridian Cloud|Cobalt Works|Flux Data|Kite Finance|Prism Logic".split(
        "|"
    )
    for i in range(start, start + n):
        rng = random.Random(i + 44)
        name = (
            names[i]
            if i < len(names)
            else [
                "Arden",
                "Oriel",
                "Sora",
                "Vela",
                "Axon",
                "Novus",
                "Lumen",
                "Pico",
                "Trellis",
                "Alto",
            ][i % 10]
            + " "
            + [
                "Labs",
                "Networks",
                "Advisory",
                "Digital",
                "Analytics",
                "Technologies",
                "Cloud",
                "Systems",
                "Ventures",
                "AI",
                "Capital",
                "Research",
                "Partners",
                "Studio",
                "Works",
                "India",
            ][i // 10 - 1]
            + (" " + str(i) if i >= 170 else "")
        )
        domain = name.lower().replace(" ", "") + ".example"
        site = "https://" + domain
        seg = segments[(i + 1) % 6]
        sector = [
            "Enterprise AI",
            "Fintech",
            "IT services",
            "SaaS",
            "Consulting",
            "Cloud infrastructure",
        ][i % 6]
        role = roles[i % 24]
        req = rng.sample(skills[: 9 if i < 6 else 12], 3)
        city = cities[i % 7]
        age = rng.randrange(30) if i < 100 else 0
        stamp = now(-age)
        kind = kinds[i % 3 if i < 5 else rng.randrange(8)]
        s = dict(
            kind=kind,
            source=site + "/news",
            published=stamp[:10],
            expires=now(40 - age)[:10],
            verified=True,
            confidence=96 - i * 3 if i < 5 else rng.randint(64, 96),
            expansion=i < 3 or kind not in kinds[:3],
            evidence=(
                f"{name} is recruiting for {role} positions in {city}."
                if kind in kinds[:3]
                else f"{name} announced a {kind.lower()} in {city} involving its {sector} division. No vacancy confirmed."
            ),
        )
        d = dict(
            name=name,
            website=site,
            industry=sector,
            segment=seg,
            city=city,
            role=role,
            skills=req,
            years=1 if i < 5 else rng.choice([0, 2, 3, 4, None]),
            salary=22 if i < 5 else rng.choice([None, 12, 18, 25, 32]),
            owner="Aarav Mehta",
            context=f"{sector} solutions for enterprise teams in {city}.",
        )
        p = dict(
            person=[
                "Ananya Rao",
                "Kabir Shah",
                "Priya Nair",
                "Rohan Sen",
                "Tara Das",
                "Riya Kapoor",
                "Dev Jain",
            ][i % 7],
            title="Co-founder"
            if seg in [segments[1], segments[5]]
            else "University Relations Lead",
            email="talent@" + domain,
            checked=i % 5 != 4,
            reference=site + "/team",
            restriction="",
        )
        add(db, d, s, p, stamp)


def initialize(db, demo):
    db.execute("INSERT INTO config VALUES(1,?)", (json.dumps(cfg0),))
    if not demo:
        return
    for i in range(36):
        db.execute(
            "INSERT INTO students VALUES(NULL,?,?)",
            (
                f"MU-{101 + i}",
                json.dumps(
                    dict(
                        skills=random.Random(i).sample(skills[:9], 4),
                        verified=True,
                        consent=True,
                        project=[
                            "Document retrieval assistant",
                            "Revenue forecasting",
                            "Support ticket routing",
                            "Market sizing study",
                        ][i % 4],
                        experience=i % 3,
                    )
                ),
            ),
        )
    seed_companies(db, 0, 100)
    eligible = [
        x
        for x in companies(db, cfg0, rows(db, "students"))
        if x.get("checked") and x["score"] >= 60 and x["explicit"]
    ]
    for i, x in enumerate(eligible[:29]):
        c = x["id"]
        draft = compose(x, cfg0)
        draft["campaign"] = cfg0["campaigns"][i % 3]
        t = x["retrieved"]
        state = "Delivered" if i < 15 else "Review"
        db.execute(
            "INSERT INTO drafts VALUES(NULL,?,?,?)", (c, state, json.dumps(draft))
        )
        log(db, c, "Personalized Outreach", "Draft created", stamp=t)
        if i < 15:
            for a in ["Approved", "Delivered"]:
                log(db, c, "Relationship Memory", a, "Simulation", "Aarav Mehta", t)
        if i < 10:
            msg = [
                "Could we schedule a meeting?",
                "Interested, please share next steps.",
                "Please send details.",
                "Not hiring at present.",
                "No thanks.",
                "Please unsubscribe.",
            ][max(0, i - 4)]
            db.execute(
                "INSERT INTO responses VALUES(NULL,?,?,?,?)", (c, t, msg, classify(msg))
            )
            log(db, c, "Response Intelligence", classify(msg), stamp=t)
            if i == 9:
                db.execute(
                    "INSERT INTO suppression VALUES(?,?)", (x["email"], "Unsubscribe")
                )
        if i < 4:
            db.execute(
                "INSERT INTO meetings VALUES(NULL,?,?,?,?)",
                (c, now(i + 1)[:10] + "T11:00", "Simulated invitation", "Scheduled"),
            )
            log(db, c, "Meeting Coordination", "Meeting scheduled", stamp=t)
    log(db, None, "Cohort Intelligence", "Profile loaded", "36 synthetic profiles")
    log(db, None, "Opportunity Matching", "Opportunities scored", "100 employers")
