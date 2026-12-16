"""Public feeds and deterministic job normalization. Registry entries never imply hiring."""

import re, json, os, hashlib, time, html
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit, quote
from functools import lru_cache
import httpx
from catalog import FAMILIES, WATCH, SOURCES
from engine import now, check, url, skills, match, log, rows
import research

FEEDS = {
    "lever": {
        "paytm": ("Paytm", "paytm.com"),
        "palantir": ("Palantir", "palantir.com"),
        "zoox": ("Zoox", "zoox.com"),
        "finix": ("Finix", "finix.com"),
    },
    "ashby": {
        "sarvam": ("Sarvam AI", "sarvam.ai"),
        "cohere": ("Cohere", "cohere.com"),
        "perplexity": ("Perplexity", "perplexity.ai"),
        "openai": ("OpenAI", "openai.com"),
        "replit": ("Replit", "replit.com"),
        "notion": ("Notion", "notion.com"),
        "linear": ("Linear", "linear.app"),
        "ramp": ("Ramp", "ramp.com"),
        "elevenlabs": ("ElevenLabs", "elevenlabs.io"),
        "ashby": ("Ashby", "ashbyhq.com"),
    },
    "smartrecruiters": {
        "Freshworks": ("Freshworks", "freshworks.com"),
        "BoschGroup": ("Bosch", "bosch.com"),
        "WesternDigital": ("Western Digital", "westerndigital.com"),
        "ServiceNow": ("ServiceNow", "servicenow.com"),
    },
    "greenhouse": {
        "stripe": ("Stripe", "stripe.com"),
        "rubrik": ("Rubrik", "rubrik.com"),
        "mongodb": ("MongoDB", "mongodb.com"),
        "databricks": ("Databricks", "databricks.com"),
        "cloudflare": ("Cloudflare", "cloudflare.com"),
        "groww": ("Groww", "groww.in"),
        "razorpaysoftwareprivatelimited": ("Razorpay", "razorpay.com"),
        "airbnb": ("Airbnb", "airbnb.com"),
        "coinbase": ("Coinbase", "coinbase.com"),
        "twilio": ("Twilio", "twilio.com"),
        "scaleai": ("Scale AI", "scale.com"),
        "sendbird": ("Sendbird", "sendbird.com"),
        "anthropic": ("Anthropic", "anthropic.com"),
    },
}
ATS = {
    "greenhouse": "https://boards.greenhouse.io/",
    "lever": "https://jobs.lever.co/",
    "ashby": "https://jobs.ashbyhq.com/",
    "smartrecruiters": "https://careers.smartrecruiters.com/",
}
YC = "https://yc-oss.github.io/api/companies/all.json"
GEO = [
    "Delhi NCR",
    "Gurugram",
    "Noida",
    "Bengaluru",
    "Mumbai",
    "Hyderabad",
    "Pune",
    "Chennai",
    "Ahmedabad",
    "Kolkata",
    "Remote India",
    "Singapore",
    "UAE",
    "UK",
    "International",
]
DIMS = [
    "Cohort alignment",
    "Verified demand",
    "Experience",
    "Role relevance",
    "Compensation",
    "Growth",
    "Strategic value",
    "Stakeholder access",
]
DEFAULT = dict(
    taxonomy=FAMILIES,
    locations=GEO,
    scoreWeights=[25, 20, 15, 15, 10, 5, 5, 5],
    minimumFixed=0,
    salesFilter=True,
    pageSize=100,
    budget=180,
    daily=300,
    interval=24,
    enabled=True,
    sourceTypes=list(ATS) + ["yc", "rss", "careers"],
    maxAge=0,
)
MODES = {
    "Quick Scan": 4,
    "Standard Scan": 13,
    "Deep Market Scan": 500,
    "Custom Scan": 500,
    "Employer Watchlist Scan": 500,
}
SYN = {
    "ml engineer": "machine learning engineer",
    "gen ai": "generative ai",
    "genai": "generative ai",
    "artificial intelligence": "ai",
    "apm": "associate product manager",
    "revops": "revenue operations",
    "go to market": "gtm",
    "founders office": "founder office",
    "ceos office": "ceo office",
    "focos": "founder office",
    "founders associate": "founder associate",
    "sr": "senior",
    "jr": "junior",
    "ops": "operations",
    "strategy operations": "strategy and operations",
    "business intelligence engineer": "business intelligence analyst",
}


def norm(t):
    return " ".join(
        re.sub(
            r"[^a-z0-9]+",
            " ",
            str(t).lower().replace("&", " and ").replace("’", "").replace("'", ""),
        ).split()
    )


synrx = re.compile(r"\b(?:" + "|".join(sorted(SYN, key=len, reverse=True)) + r")\b")


def normal(t):
    return synrx.sub(lambda m: SYN[m.group()], norm(t))


def canonical(link):
    u = urlsplit(link)
    url(link)
    check(not u.password and not u.port or u.port == 443, "Invalid source")
    return urlunsplit(
        (
            "https",
            u.netloc.lower(),
            u.path.rstrip("/"),
            urlencode(
                sorted(
                    (k, v)
                    for k, v in parse_qsl(u.query)
                    if not k.startswith("utm_")
                    and k not in ["source", "ref", "gh_src", "trk"]
                )
            ),
            "",
        )
    )


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()[:22]


def registry():
    result = {}
    for p, boards in FEEDS.items():
        for key, (name, domain) in boards.items():
            result[key] = dict(
                provider=p,
                name=name,
                website="https://" + domain,
                careers=ATS[p] + key,
                industry=next((k for k, v in WATCH.items() if name in v), "Unknown"),
            )
    for k, m in json.loads(os.getenv("BOARDS", "{}")).items():
        result[k] = {**result.get(k, {}), **m}
        result[k].setdefault("provider", "greenhouse")
    result["yc-directory"] = dict(
        provider="yc", name="YC directory · YC-OSS", website=YC
    )
    return result


def config(cfg):
    return {**DEFAULT, **cfg.get("scanner", {})}


def planner(cfg, selected=None):
    families = config(cfg)["taxonomy"]
    groups = {k: list(v) for k, v in families.items() if not selected or k in selected}
    custom = [
        t
        for t in cfg.get("roles", [])
        if t not in sum(list(families.values()), [])
        and t not in sum(list(FAMILIES.values()), [])
    ]
    if custom and (not selected or "Additional cohort roles" in selected):
        groups["Additional cohort roles"] = custom
    return {
        k: list(dict.fromkeys(t.strip() for t in v if t.strip()))
        for k, v in groups.items()
    }


@lru_cache(32)
def index(encoded):
    terms = {}
    for family, titles in json.loads(encoded).items():
        for title in titles:
            if normal(title):
                terms.setdefault(normal(title), family)
    for i, aliases in [
        (0, ["applied ai", "ai software engineer", "machine learning scientist"]),
        (3, ["product manager", "product operations"]),
        (5, ["gtm", "growth analyst", "growth manager"]),
        (6, ["business operations", "strategy and operations"]),
        (7, ["data scientist", "analytics engineer"]),
    ]:
        family = list(FAMILIES)[i]
        if family in json.loads(encoded):
            for alias in aliases:
                terms.setdefault(alias, family)
    return terms


def category(title, terms):
    words = normal(title).split()
    for n in range(min(9, len(words)), 0, -1):
        for i in range(len(words) - n + 1):
            phrase = " ".join(words[i : i + n])
            if phrase in terms:
                return terms[phrase]
    return ""


def detect_ats(markup):
    for k, site in ATS.items():
        host = urlsplit(site).hostname
        pattern = (
            r"https://"
            + (
                r"(?:job-)?boards(?:\.eu)?\.greenhouse\.io"
                if k == "greenhouse"
                else re.escape(host)
            )
            + r"/([A-Za-z0-9_-]+)"
        )
        found = re.search(pattern, markup, re.I)
        if found:
            return k, found[1]
    return None


def pages(k, m, fetch, size):
    p = m["provider"]
    check(re.fullmatch("[A-Za-z0-9_-]{1,100}", k), "Invalid feed")
    if p == "careers":
        endpoint = m["careers"]
        check(
            url(endpoint) == url(m["website"]),
            "Only preapproved official careers pages",
        )
        markup = fetch(endpoint).decode("utf8", "replace")
        detected = detect_ats(markup)
        if detected:
            yield from pages(detected[1], dict(m, provider=detected[0]), fetch, size)
            return
        jobs = []
        for raw in re.findall(
            r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", markup, re.I | re.S
        ):
            try:
                j = json.loads(raw)
            except ValueError:
                continue
            for item in j if isinstance(j, list) else j.get("@graph", [j]):
                if item.get("@type") == "JobPosting" and item.get("url"):
                    jobs.append(item)
        check(jobs, "No machine-readable listing")
        yield jobs, p
        return
    if p in ("greenhouse", "ashby"):
        link = (
            "https://boards-api.greenhouse.io/v1/boards/" + k + "/jobs?content=true"
            if p == "greenhouse"
            else "https://api.ashbyhq.com/posting-api/job-board/" + k
        )
        yield json.loads(fetch(link))["jobs"], p
        return
    check(p in ("lever", "smartrecruiters"), "Source unavailable")
    offset = m.get("offset", 0)
    seen = set()
    while True:
        if p == "lever":
            data = json.loads(
                fetch(
                    f"https://api.lever.co/v0/postings/{k}?mode=json&limit={size}&skip={offset}"
                )
            )
            done = len(data) < size
        else:
            batch = json.loads(
                fetch(
                    f"https://api.smartrecruiters.com/v1/companies/{k}/postings?limit={size}&offset={offset}"
                )
            )
            data = batch["content"]
            done = offset + len(data) >= batch["totalFound"]
        if data:
            marker = data[0].get("id")
            check(marker not in seen, "Provider repeated a page")
            seen.add(marker)
        yield data, p
        if done or not data:
            break
        offset += len(data)


def fields(p, j, k):
    loc = j.get("location") or {}
    if p == "greenhouse":
        return (
            j["title"],
            loc.get("name", "Unknown"),
            j["absolute_url"],
            j.get("first_published"),
            j.get("content"),
        )
    if p == "ashby":
        return (
            j["title"],
            j.get("location"),
            j["jobUrl"],
            j.get("publishedAt"),
            j.get("descriptionPlain"),
        )
    if p == "lever":
        return (
            j["text"],
            j.get("categories", {}).get("location"),
            j["hostedUrl"],
            None,
            (j.get("descriptionPlain") or "")
            + " "
            + " ".join(t.get("content", "") for t in j.get("lists", [])),
        )
    if p == "smartrecruiters":
        return (
            j["name"],
            loc.get("fullLocation") or loc.get("city"),
            "https://jobs.smartrecruiters.com/"
            + j["company"]["identifier"]
            + "/"
            + j["id"],
            j.get("releasedDate"),
            "",
        )
    location = j.get("jobLocation") or {}
    if isinstance(location, list):
        location = location[0] if location else {}
    return (
        j["title"],
        location.get("address", {}).get("addressLocality"),
        j["url"],
        j.get("datePosted"),
        j.get("description"),
    )


def record(p, j, k, m, terms, opts):
    if (
        not j.get("isListed", True)
        or (j.get("validThrough") or "9999")[:10] < now()[:10]
    ):
        return "expired"
    t, city, link, pub, raw = fields(p, j, k)
    title = research.text(t)[:200]
    family = category(title, terms)
    if not family:
        return "filtered"
    desc = research.text(raw)
    if opts["salesFilter"] and re.search(
        r"telecall|commission.only|field sales", title + " " + desc[:300], re.I
    ):
        return "filtered"
    src = canonical(link)
    host = url(src)
    if not any(
        host == d or host.endswith("." + d)
        for d in [
            url(m["website"]),
            "greenhouse.io",
            "lever.co",
            "ashbyhq.com",
            "smartrecruiters.com",
        ]
    ):
        return "pending"
    date = (pub or "")[:10]
    if opts["maxAge"] and date and date < now(-opts["maxAge"])[:10]:
        return "filtered"
    yr = re.search(
        r"\b(\d{1,2})(?:\s*(?:-|–|to)\s*(\d{1,2}))?\+?\s+years?\s+(?:of\s+)?(?:relevant |professional |work )?experience",
        desc,
        re.I,
    )
    auth = re.search(
        r"[^.]{0,65}(?:work authori[sz]ation|visa sponsorship|right to work)[^.]{0,100}",
        desc,
        re.I,
    )
    pay = re.search(
        r"(?:₹|INR)\s*([0-9]+(?:\.[0-9]+)?)\s*(?:-|–|to)\s*(?:₹|INR)?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:LPA|lakhs? per annum)",
        desc,
        re.I,
    )
    mode = j.get("workplaceType") or (
        "Remote" if j.get("isRemote") or "remote" in str(city).lower() else "Unknown"
    )
    city = research.text(city)[:190] or "Unknown"
    return dict(
        source=src,
        kind="Open roles",
        verified=True,
        confidence=90,
        published=date,
        expires=now(3)[:10],
        role=title,
        city=city,
        skills=[
            s for s in skills if re.search(r"\b" + re.escape(s) + r"\b", desc, re.I)
        ],
        years=int(yr[1]) if yr else None,
        maxYears=int(yr[2]) if yr and yr[2] else None,
        salary=float(pay[1]) if pay else None,
        upper=float(pay[2]) if pay else None,
        currency="INR LPA" if pay else "Unknown",
        payStatus="Employer-published range" if pay else "Unknown",
        expansion=False,
        evidence=title
        + " · "
        + city
        + " · "
        + (desc[:260] or "Official board listing"),
        family=family,
        mode=str(mode),
        workAuth=auth[0] if auth else "Unknown",
        employment=j.get("employmentType")
        or j.get("categories", {}).get("commitment")
        or ("Internship" if "intern" in title.lower() else "Unknown"),
        provider=p,
        external=str(j.get("id") or digest(src)),
        board=k,
    )


def merge(records, domain):
    result = []
    keys = {}
    for s in records:
        identifiers = [
            ("url", canonical(s["source"])),
            ("source", s.get("provider"), s.get("external")),
        ]
        if not s.get("external"):
            identifiers.pop()
        title = (domain, normal(s["role"]), norm(s["city"]))
        alias = keys.get(title)
        if (
            alias
            and alias.get("provider") != s.get("provider")
            and s["city"] != "Unknown"
        ):
            identifiers.append(title)
        existing = next((keys[i] for i in identifiers if i in keys), None)
        if existing:
            existing["citations"] = list(
                dict.fromkeys(existing["citations"] + [s["source"]])
            )
        else:
            existing = {**s, "citations": s.get("citations", [s["source"]])}
            result.append(existing)
        for i in identifiers + [title]:
            keys[i] = existing
    return result


def portfolio(fetch):
    found = []
    for j in json.loads(fetch(YC)):
        if (
            j.get("status") != "Active"
            or "india" not in str(j.get("all_locations", "")).lower()
        ):
            continue
        site = j.get("website") or ""
        if not site.startswith("https://") or not re.fullmatch(
            "[a-zA-Z0-9-]+", j.get("slug", "")
        ):
            continue
        try:
            domain = url(site)
        except Exception:
            continue
        found.append(
            dict(
                name=j["name"],
                website=site,
                domain=domain,
                city=j.get("all_locations"),
                batch=j.get("batch"),
                industry=j.get("industry"),
                source="https://www.ycombinator.com/companies/" + j["slug"],
                retrieved=now(),
            )
        )
    return list({j["domain"]: j for j in found}.values())


class Budget(Exception):
    pass


def scan(k, m, cfg, stats, fetch=None, checkpoint=None):
    fetch = fetch or research.get
    opts = config(cfg)
    terms = index(json.dumps(planner(cfg)))
    checkpoint = checkpoint if checkpoint is not None else {}

    def download(link):
        if stats["requests"] >= stats["limit"]:
            raise Budget()
        stats["requests"] += 1
        return fetch(link)

    if m["provider"] == "yc":
        return portfolio(download)
    result = list(checkpoint.get("partial", []))
    if m["provider"] != "rss":
        paged = {**m, "offset": checkpoint.get("offset", 0)}
        for batch, p in pages(k, paged, download, opts["pageSize"]):
            stats["pages"] += 1
            for j in batch:
                stats["raw"] += 1
                try:
                    s = record(p, j, k, m, terms, opts)
                except Exception:
                    s = "pending"
                if isinstance(s, str):
                    stats[s] += 1
                else:
                    result.append(s)
            if p in ["lever", "smartrecruiters"]:
                checkpoint.update(
                    offset=checkpoint.get("offset", 0) + len(batch), partial=result
                )
    if m.get("rss"):
        if stats["requests"] >= stats["limit"]:
            raise Budget()
        stats["requests"] += 1
        for signal in research.announcements(m, cfg):
            result.append(dict(signal, board=k, provider="rss"))
    out = merge(result, url(m["website"]))
    stats["duplicates"] = len(result) - len(out)
    return out


def counters(k, m, limit):
    return dict(
        board=k,
        source=m["provider"],
        company=m["name"],
        stamp=now(),
        raw=0,
        filtered=0,
        expired=0,
        pending=0,
        duplicates=0,
        requests=0,
        pages=0,
        matched=0,
        limit=limit,
        cost=0,
        status="Queued",
        error="",
        seconds=0,
    )


def job_scores(x, cfg, students):
    from engine import match

    score = match(x, students, {**cfg, "cities": config(cfg)["locations"]})
    cap = (
        round(100 * len(score["fits"]) / len(x["skills"]))
        if students and x["skills"]
        else None
    )
    w = config(cfg)["scoreWeights"]
    pay = x.get("salary")
    ratios = [
        None if cap is None else cap / 100,
        x["confidence"] / 100 if score["current"] else 0,
        0
        if not score["eligible"]
        else None
        if x["years"] is None
        else 1
        if x["years"] <= 2
        else 0.6,
        1 if x.get("family") and x["family"] != "Other" else 0.5,
        None if pay is None else min(pay / max(cfg["low"], 1), 1),
        1 if x["expansion"] else None,
        (0.5 if score["geo"] else 0) + (0.5 if x.get("relationship") else 0),
        int(bool(x.get("checked") and not x.get("blocked")))
        if x.get("email")
        else None,
    ]
    points = [None if v is None else round(v * z, 1) for v, z in zip(ratios, w)]
    coverage = sum(v for v, t in zip(w, points) if t is not None)
    total = round(sum(t or 0 for t in points) * 100 / (coverage or 1))
    qualifies = (
        total >= 70
        and coverage >= 60
        and score["current"]
        and score["eligible"]
        and cap is not None
        and cap > 0
        and (pay is None or (x.get("upper") or pay) >= cfg["low"])
        and (x.get("fixed") is None or x["fixed"] >= config(cfg)["minimumFixed"])
    )
    return dict(
        total=total,
        coverage=coverage,
        breakdown=points,
        alignment=cap,
        eligible=score["eligible"],
        geo=score["geo"],
        qualified=qualifies,
        fit=score["fits"],
        gap=score["gaps"],
    )


def enrich(db, state, students):
    cfg = state["cfg"]
    opts = config(cfg)
    companies = {x["id"]: x for x in state["companies"]}
    evidence = state["evidence"]
    grouped = {}
    for s in evidence:
        if s.get("kind") == "Open roles":
            grouped.setdefault(s["company"], []).append(s)
    listings = []
    terms = index(json.dumps(planner(cfg)))
    contacted = {
        d["company"]
        for d in state["drafts"]
        if d["state"] in ["Submitted", "Delivered"]
    }
    for c, x in companies.items():
        x["relationship"] = c in contacted
        x["responsibility"] = bool(
            re.search(
                r"recruit|talent|campus|university|early career",
                x.get("title", ""),
                re.I,
            )
        )
        x["relevance"] = (
            min(
                100,
                35 * x["responsibility"]
                + 15 * bool(x.get("division"))
                + 10 * bool(x.get("checked"))
                + 10 * bool(x.get("profile"))
                + 10 * bool(x.get("relationship"))
                + 10 * (x.get("checked", "") >= now(-90)[:10])
                + 10
                * bool(
                    re.search("founder|head|director|manager", x.get("title", ""), re.I)
                ),
            )
            if x.get("person")
            else 0
        )
        raw = grouped.get(c, [])
        if not raw and x["kind"] == "Open roles" and not x.get("board"):
            raw = [
                {
                    k: x[k]
                    for k in [
                        "role",
                        "city",
                        "source",
                        "years",
                        "skills",
                        "salary",
                        "kind",
                        "expansion",
                        "confidence",
                        "verified",
                        "published",
                        "expires",
                        "evidence",
                    ]
                }
                | {
                    "stamp": x["retrieved"],
                    "provider": "Demo" if state["demo"] else "Manual",
                }
            ]
        all_jobs = merge(
            sorted(raw, key=lambda y: y["stamp"], reverse=True), x["domain"]
        )
        active = []
        for s in all_jobs:
            s["family"] = s.get("family") or category(s["role"], terms) or "Other"
            s["provider"] = s.get("provider") or "greenhouse"
            s["company"] = c
            s["jid"] = digest(x["domain"] + "|" + s["source"])
            s["status"] = (
                "Expired"
                if s["expires"] < now()[:10]
                else "Unavailable"
                if not s["verified"]
                else "Active"
            )
            s.update(job_scores({**x, **s}, cfg, students))
            s["action"] = (
                "Recheck source"
                if s["status"] != "Active"
                else "Check seniority"
                if not s["eligible"]
                else "Review outreach"
                if s["qualified"] and x.get("checked") and not x["blocked"]
                else "Verify stakeholder"
                if s["qualified"]
                else "Review cohort fit"
            )
            if s["status"] == "Active":
                active.append(s)
            listings.append(s)
        x["openCount"] = len(active)
        x["jobTitles"] = list(dict.fromkeys(j["role"] for j in active))
        x["employerScore"] = max(
            (j["total"] for j in active), default=x["score"] if x["current"] else 0
        )
        x["readiness"] = (
            0
            if x["blocked"] or not x.get("checked") or not x["current"]
            else round(0.65 * x["employerScore"] + 0.35 * x["relevance"])
        )
    startups = rows(db, "portfolio")
    members = {p["domain"]: p for p in startups}
    for x in companies.values():
        if x["domain"] in members:
            x["accelerator"] = "YC · " + str(members[x["domain"]]["batch"])
    scans = rows(db, "scans")[-25:]
    diagnostics = rows(db, "observations")[-400:]
    run = scans[-1] if scans else None
    sources = registry()
    state.update(
        listings=sorted(
            listings,
            key=lambda j: (
                j["status"] != "Active",
                not j["eligible"],
                not j["geo"],
                -j["total"],
                -(j.get("salary") or 0),
            ),
        ),
        portfolio=startups,
        diagnostics=diagnostics,
        run=run,
        scanner=opts,
        scoreDims=DIMS,
        watch=WATCH,
        catalog=SOURCES,
        sourceList={
            k: {f: m.get(f) for f in ("name", "provider", "website", "careers")}
            for k, m in sources.items()
        },
        modes=list(MODES),
    )
    return state
