import professional
import discovery, scanner, exports
import routes, live, integrations as io, research, httpx, market
from storage import Postgres
from engine import *
from providers import Demo, greenhouse
import sqlite3, secrets, threading, time
from pathlib import Path
from contextlib import contextmanager, asynccontextmanager
from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBasic
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


ROOT = Path(__file__).parent
DATA = Path(os.getenv("DATA_DIR", ROOT / "data"))
DEMO = os.getenv("MODE", "demo") == "demo"
provider = Demo()
accounts = json.loads(os.getenv("ACCOUNTS", "{}"))
basic = HTTPBasic(auto_error=False)
limits = {}
PREVIEW = bool(os.getenv("VERCEL") and DEMO and not accounts)
if PREVIEW:
    DATA = Path("/tmp/covalent")


def auth(request: Request, credentials=Depends(basic)):
    if PREVIEW:
        return request.state.workspace, "admin", "Demo operator"
    if accounts:
        key = ("login", request.client.host, int(time.time() / 60))
        check(limits.get(key, 0) < 30, "Login rate limit", 429)
        a = accounts.get(credentials.username) if credentials else None
        if not a or not routes.verify(credentials.password, a):
            limits[key] = limits.get(key, 0) + 1
            raise HTTPException(401, "Sign in", headers={"WWW-Authenticate": "Basic"})
        return a["org"], a["role"], credentials.username
    check(
        DEMO
        and request.client.host in ("127.0.0.1", "::1", "testclient")
        and request.url.hostname in ("localhost", "127.0.0.1", "testserver", "::1"),
        "Configure ACCOUNTS",
        403,
    )
    return "sandbox", "admin", "Aarav Mehta"


@contextmanager
def database(org):
    check(re.fullmatch("[a-z0-9_-]+", org), "Invalid organization")
    check(len(org) <= 60, "Organization too long")
    if os.getenv("DATABASE_URL") and not DEMO:
        db = Postgres(org)
    else:
        DATA.mkdir(exist_ok=True)
        db = sqlite3.connect(
            DATA / (("demo-" if DEMO else "pilot-") + org + ".sqlite"), timeout=12
        )
        db.row_factory = sqlite3.Row
    try:
        db.executescript((ROOT / "schema.sql").read_text("utf-8-sig"))
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT id FROM config").fetchone():
            initialize(db, DEMO)
        yield db
        db.commit()
    finally:
        db.close()


def settings(db):
    return rows(db, "config")[0]


def save_cfg(db, cfg):
    db.execute("UPDATE config SET data=?", (json.dumps(cfg),))


def find(items, i):
    return next((x for x in items if x["id"] == i), None)


def update(db, d, state):
    db.execute(
        "UPDATE drafts SET state=?,data=? WHERE id=?",
        (
            state,
            json.dumps(
                {k: v for k, v in d.items() if k not in ("id", "company", "state")}
            ),
            d["id"],
        ),
    )


def guard(db, x, d, cfg):
    c = x["id"]
    check(
        x["current"]
        and x.get("checked")
        and x["email"] == d["recipient"]
        and not x["blocked"],
        "Check current evidence, verified recipient and suppression",
    )
    previous = db.execute(
        "SELECT MAX(id) FROM drafts WHERE company=? AND state IN ('Delivered','Submitted','Uncertain')",
        (c,),
    ).fetchone()[0]
    replied = db.execute("SELECT 1 FROM responses WHERE company=?", (c,)).fetchone()
    if d["kind"] == "Initial outreach":
        check(
            not previous and not replied,
            "Existing relationship. Review correspondence first.",
        )
    elif d["kind"] == "Follow-up":
        check(previous and not replied, "Follow-up unavailable")
        check(
            not db.execute(
                "SELECT 1 FROM drafts WHERE company=? AND state IN ('Delivered','Submitted','Uncertain') AND json_extract(data,'$.kind')='Follow-up'",
                (c,),
            ).fetchone(),
            "Follow-up already delivered",
        )
    else:
        check(replied, "A response is required")
    check(not cfg["paused"] and d["campaign"] not in cfg["hold"], "Sending paused")


def deliver(db, x, d, cfg, user):
    if not DEMO:
        return live.send(db, x, d, user, execute, guard, update)
    check(d["state"] in ["Approved", "Scheduled"], "Approval required")
    guard(db, x, d, cfg)
    check(
        db.execute(
            "SELECT COUNT(*) FROM events WHERE action='Delivered' AND stamp>=?",
            (now()[:10],),
        ).fetchone()[0]
        < cfg["limit"],
        "Daily limit reached",
    )
    try:
        status = provider.send(d)
    except Exception:
        status = "Failed"
    update(db, d, status)
    log(db, x["id"], "Relationship Memory", status, d["id"], user)


def tick(org):
    with database(org) as db:
        cfg = settings(db)
        if not DEMO and io.account(db) and io.account(db)["synced"] < now(-5 / 1440):
            try:
                live.synchronize(db, execute)
            except Exception as exc:
                log(
                    db, None, "Response Intelligence", "Sync failed", type(exc).__name__
                )
                return
        if not cfg["paused"]:
            for d in rows(db, "drafts"):
                if (
                    d["state"] == "Scheduled"
                    and (DEMO or io.enabled())
                    and d["due"] <= now()
                    and d["campaign"] not in cfg["hold"]
                ):
                    try:
                        deliver(
                            db,
                            find(
                                companies(db, cfg, rows(db, "students")), d["company"]
                            ),
                            d,
                            cfg,
                            "Scheduler",
                        )
                    except HTTPException as e:
                        update(db, d, "Review")
                        log(db, d["company"], "Scheduler", "Review required", e.detail)
        if scanner.last(db):
            return
        job = db.execute(
            "SELECT * FROM jobs WHERE (status='Queued' OR (status='Running' AND updated<?) OR (status='Complete' AND updated<?)) AND attempts<3 LIMIT 1",
            (now(-0.01), now(-1)),
        ).fetchone()
        if not job or DEMO:
            return
        db.execute(
            "UPDATE jobs SET status='Running',attempts=attempts+1,updated=? WHERE id=?",
            (now(), job["id"]),
        )
    try:
        mapping = json.loads(os.environ["BOARDS"])[job["board"]]
        signals = research.discover(job["board"], mapping, cfg)
        with database(org) as db:
            research.analyze(db, job["board"], mapping, settings(db), signals)
            db.execute(
                "UPDATE jobs SET status='Complete',attempts=0,updated=? WHERE id=?",
                (now(), job["id"]),
            )
            log(
                db,
                None,
                "Employer Discovery",
                "Listing checked" if signals else "No matching listing",
                job["board"],
            )
    except Exception as e:
        with database(org) as db:
            db.execute(
                "UPDATE jobs SET status=CASE WHEN attempts>=3 THEN 'Failed' ELSE 'Queued' END WHERE id=?",
                (job["id"],),
            )
            log(db, None, "Employer Discovery", "Provider failure", type(e).__name__)


def worker(stop):
    while not stop.wait(30):
        for org in {a["org"] for a in accounts.values()} or (
            {"sandbox"} if DEMO else set()
        ):
            try:
                tick(org)
                if not DEMO:
                    scanner.step(database, org, True)
            except Exception as e:
                print("Worker error", type(e).__name__)


@asynccontextmanager
async def lifespan(app):
    if not DEMO and os.getenv("BOARDS") and accounts and not os.getenv("VERCEL"):
        for org in {u["org"] for u in accounts.values()}:
            with database(org) as db:
                for board in list(json.loads(os.environ["BOARDS"]))[:100]:
                    db.execute(
                        "INSERT INTO jobs VALUES(NULL,?,'Queued',0,?) ON CONFLICT(board) DO NOTHING",
                        (board, now()),
                    )
    if os.getenv("VERCEL"):
        yield
        return
    stop = threading.Event()
    threading.Thread(target=worker, args=(stop,), daemon=True).start()
    yield
    stop.set()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)


if not DEMO and accounts:
    from fastapi.responses import FileResponse

    @app.get("/")
    def private_home(a=Depends(auth)):
        return FileResponse(ROOT / "static" / "index.html")


@app.get("/market")
def market_feed(request: Request):
    if (
        not DEMO
        and os.getenv("CRON_SECRET")
        and secrets.compare_digest(
            request.headers.get("authorization", ""),
            "Bearer " + os.environ["CRON_SECRET"],
        )
    ):
        for org in {u["org"] for u in accounts.values()}:
            start = time.monotonic()
            tick(org)
            for idx in range(100):
                run = scanner.step(database, org, idx == 0)
                if (
                    not run
                    or run["status"] != "Running"
                    or run["lease"]
                    or time.monotonic() - start > 210
                ):
                    break
                if run["retry"] > now():
                    delay = (
                        datetime.fromisoformat(run["retry"])
                        - datetime.fromisoformat(now())
                    ).total_seconds()
                    if delay > 8:
                        break
                    time.sleep(max(0, delay))
        return {"ok": True}
    check(
        PREVIEW or os.getenv("PUBLIC_MARKET") == "1", "Public market feed disabled", 404
    )
    return market.snapshot()


@app.post("/tasks/step")
def step(a=Depends(auth)):
    check(not DEMO and a[1] == "admin", "Administrator required", 403)
    tick(a[0])
    return "Worker cycle complete"


@app.middleware("http")
async def security(req: Request, call_next):
    if (
        os.getenv("VERCEL")
        and not DEMO
        and not os.getenv("DATABASE_URL")
        and req.url.path != "/healthz"
    ):
        return JSONResponse({"detail": "Database not configured"}, 503)
    if PREVIEW and req.url.path.startswith(("/api", "/v2/")):
        sid = req.cookies.get("cv_demo", "")
        req.state.workspace = (
            sid if re.fullmatch("[a-f0-9]{40}", sid) else secrets.token_hex(20)
        )
        if req.url.path.startswith("/api"):
            if req.method == "POST" and (
                req.url.path
                in ["/api/student", "/api/resume", "/api/contact", "/api/company"]
                or int(req.headers.get("content-length") or 0) > 12000
            ):
                return JSONResponse(
                    {"detail": "Use synthetic records only in the hosted preview"}, 403
                )
            if not (DATA / ("demo-" + req.state.workspace + ".sqlite")).is_file():
                files = sorted(
                    DATA.glob("demo-*.sqlite"), key=lambda p: p.stat().st_mtime
                )
                if len(files) >= 80:
                    return JSONResponse({"detail": "Preview capacity reached"}, 503)
    if len(limits) > 1000:
        old = [k for k in limits if k[-1] < int(time.time() / 60)]
        for k in old:
            limits.pop(k, None)
    if req.method == "POST":
        if (
            not DEMO
            and os.getenv("PUBLIC_URL")
            and req.headers.get("origin")
            not in [None, os.environ["PUBLIC_URL"].rstrip("/")]
        ):
            return JSONResponse({"detail": "Invalid origin"}, 403)
        if (
            req.headers.get("x-covalent") != "1"
            or not req.headers.get("content-length", "").isdigit()
            or int(req.headers.get("content-length", 0)) > 200000
        ):
            return JSONResponse({"detail": "Invalid request"}, 403)
        key = (req.client.host, int(time.time() / 60))
        limits[key] = limits.get(key, 0) + 1
        if limits[key] > 90:
            return JSONResponse({"detail": "Rate limit"}, 429)
    try:
        r = await call_next(req)
    except httpx.HTTPError:
        return JSONResponse(
            {
                "detail": "Provider request failed. Check the account connection and activity log."
            },
            502,
        )
    if PREVIEW and req.url.path == "/api":
        r.set_cookie(
            "cv_demo",
            req.state.workspace,
            secure=True,
            httponly=True,
            samesite="strict",
            max_age=3600,
        )
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        }
    )
    return r


@app.exception_handler(sqlite3.IntegrityError)
async def duplicate(req, exc):
    return JSONResponse(
        {"detail": "Duplicate record, active draft or calendar conflict"}, 409
    )


@app.get("/api")
def state(a=Depends(auth)):
    org, role, user = a
    with database(org) as db:
        cfg = settings(db)
        students = rows(db, "students")
        snapshot = dict(
            exportNames=list(exports.COLUMNS),
            hunter=not DEMO and role == "admin" and professional.enabled(),
            demo=DEMO,
            preview=PREVIEW,
            office={}
            if DEMO or role != "admin"
            else dict(
                available=io.available(),
                account=io.account(db),
                mode=os.getenv("OUTBOUND", "off"),
                dispatch=[
                    dict(v)
                    for v in db.execute(
                        "SELECT * FROM dispatch ORDER BY stamp DESC LIMIT 40"
                    )
                ],
            ),
            evidence=rows(db, "evidence"),
            user=user,
            access=role,
            org=org,
            cfg=cfg,
            dims=dims,
            segments=segments,
            kinds=kinds,
            skills=skills,
            today=now(),
            companies=companies(db, cfg, students),
            students=students if role == "admin" else [],
            bookings=[
                dict(r)
                for r in db.execute(
                    "SELECT company,stamp FROM events WHERE action IN ('Meeting scheduled','book')"
                )
            ],
            events=[
                dict(r)
                for r in db.execute(
                    "SELECT * FROM events ORDER BY stamp DESC,id DESC LIMIT 600"
                )
            ],
            **{
                k: rows(db, k)
                for k in ["drafts", "responses", "meetings", "jobs", "suppression"]
            },
        )
        discovery.enrich(db, snapshot, students)
        if len(snapshot["evidence"]) > 150:
            snapshot["evidence"] = [
                r for r in snapshot["evidence"] if r["kind"] != "Open roles"
            ]
        return snapshot


class Action(BaseModel):
    id: int = 0
    data: dict = Field(default_factory=dict)


@app.post("/api/resume")
def parse_resume(b: Action, a=Depends(auth)):
    from base64 import b64decode
    from io import BytesIO
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET

    check(
        a[1] == "admin" and b.data.get("consent") is True,
        "Consent and administrator access required",
        403,
    )
    try:
        data = b64decode(b.data["file"], validate=True)
        with ZipFile(BytesIO(data)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > 2000000:
                raise ValueError()
            raw = archive.read(info)
            if b"<!DOCTYPE" in raw.upper():
                raise ValueError()
            doc = ET.fromstring(raw)
            text = " ".join(
                el.text for el in doc.iter() if el.tag.endswith("}t") and el.text
            )
    except Exception:
        raise HTTPException(422, "Use a valid DOCX or paste text")
    return {"text": text[:30000]}


@app.post("/api/{action}")
def act(action: str, b: Action, a=Depends(auth)):
    org, role, user = a
    check(role in ["admin", "reviewer"], "Read-only account", 403)
    if action in [
        "config",
        "pause",
        "student",
        "remove",
        "purge",
        "contact",
        "approve",
        "send",
        "schedule",
        "book",
        "hold",
        "discover",
        "company",
    ]:
        check(role == "admin", "Administrator required", 403)
    with database(org) as db:
        try:
            return execute(db, action, b.id, b.data, user)
        except (TypeError, ValueError, KeyError, AttributeError, IndexError):
            raise HTTPException(422, "Check all fields and formats")


def execute(db, action, i, p, user):
    cfg = settings(db)
    students = rows(db, "students")
    xs = companies(db, cfg, students)
    x = find(xs, i)
    c = i if x else None
    agent = "Administration"
    detail = ""
    if action == "config":
        check(p.get("quality", 0) <= 100, "Quality must be 0–100")
        for k in [
            "program",
            "institution",
            "cities",
            "roles",
            "low",
            "high",
            "years",
            "limit",
            "manual",
            "assisted",
            "cost",
            "quality",
            "retention",
            "weights",
        ]:
            if k in p:
                check(
                    type(p[k]) == type(cfg0[k])
                    and (not isinstance(p[k], int) or p[k] >= 0),
                    "Invalid " + k,
                )
                cfg[k] = p[k]
        check(
            cfg["high"] >= cfg["low"]
            and cfg["retention"] >= 1
            and len(cfg["weights"]) == 7
            and all(type(w) == int and w >= 0 for w in cfg["weights"])
            and sum(cfg["weights"]) == 100,
            "Check pay range, retention and weights totaling 100",
        )
        check(
            all(isinstance(v, str) and v.strip() for v in cfg["roles"] + cfg["cities"]),
            "Invalid preferences",
        )
        save_cfg(db, cfg)
        if set(p) & {
            "program",
            "institution",
            "roles",
            "cities",
            "years",
            "low",
            "high",
            "weights",
        }:
            db.execute(
                "UPDATE drafts SET state='Review' WHERE state IN ('Scheduled','Approved')"
            )
    elif action in ["pause", "campaign", "hold"]:
        if action == "pause":
            cfg["paused"] = not cfg["paused"]
        elif action == "campaign":
            name = p["name"].strip()
            check(name and name not in cfg["campaigns"], "Choose a unique name")
            cfg["campaigns"].append(name)
        else:
            name = p["name"]
            check(name in cfg["campaigns"], "Invalid campaign")
            if name in cfg["hold"]:
                cfg["hold"].remove(name)
            else:
                cfg["hold"].append(name)
        save_cfg(db, cfg)
        detail = str(cfg["paused"]) if action == "pause" else name
    elif action in ["student", "remove", "purge"]:
        agent = "Cohort Intelligence"
        c = None
        if action == "student":
            check(
                type(p["experience"]) == int and p["experience"] >= 0,
                "Check experience",
            )
            check(
                p["consent"] is True and p["verified"] is True,
                "Verify consent and evidence",
            )
            found = [
                s
                for s in skills
                if re.search(r"\b" + re.escape(s) + r"\b", p["resume"], re.I)
            ]
            if "verifiedSkills" in p:
                found = [s for s in found if s in p["verifiedSkills"]]
            check(found, "No verified skills in text")
            db.execute(
                "INSERT INTO students VALUES(NULL,?,?)",
                (
                    p["alias"].strip(),
                    json.dumps(
                        dict(
                            consent=True,
                            verified=True,
                            skills=found,
                            project=p["project"],
                            experience=p["experience"],
                        )
                    ),
                ),
            )
            detail = str(len(found)) + " verified skills"
        elif action == "remove":
            db.execute("DELETE FROM students WHERE id=?", (i,))
        else:
            cutoff = now(-cfg["retention"])
            db.execute(
                "UPDATE responses SET original='[Expired]' WHERE received<?", (cutoff,)
            )
            db.execute(
                "DELETE FROM events WHERE stamp<? AND action NOT IN ('Delivered','Approved','Meeting scheduled','book')",
                (cutoff,),
            )
        db.execute(
            "UPDATE drafts SET state='Review' WHERE state IN ('Scheduled','Approved')"
        )
    elif action == "discover":
        agent = "Employer Discovery"
        if DEMO:
            check(len(xs) < 500, "Demo capacity reached")
            seed_companies(db, len(xs), 5)
            detail = "5 synthetic employers added"
        else:
            boards = json.loads(os.getenv("BOARDS", "{}"))
            check(boards, "Configure BOARDS to use Greenhouse")
            for board in list(boards)[:100]:
                db.execute(
                    "INSERT INTO jobs VALUES(NULL,?,'Queued',0,?) ON CONFLICT(board) DO UPDATE SET status='Queued',attempts=0 WHERE status IN ('Failed','Complete')",
                    (board, now()),
                )
            detail = "Daily board checks enabled"
    elif action == "company":
        agent = "Employer Research"
        check(
            all(
                p[k] is None or type(p[k]) in (int, float) and p[k] >= 0
                for k in ["years", "salary"]
            )
            and type(p["confidence"]) == int
            and type(p["expansion"]) == bool,
            "Check numeric inputs",
        )
        d = {
            k: p[k]
            for k in [
                "name",
                "website",
                "industry",
                "context",
                "segment",
                "city",
                "role",
                "skills",
                "salary",
                "years",
                "owner",
            ]
        }
        s = {
            k: p[k]
            for k in [
                "kind",
                "source",
                "published",
                "expires",
                "verified",
                "confidence",
                "evidence",
                "expansion",
            ]
        }
        for key in ["published", "expires"]:
            datetime.strptime(s[key], "%Y-%m-%d")
        check(
            s["verified"] is True
            and isinstance(d["skills"], list)
            and all(isinstance(v, str) for v in d["skills"]),
            "Review evidence",
        )
        c = add(db, d, s)
        log(db, c, "Employer Research", "Evidence reviewed", d["context"], user)
    elif action in [
        "edit",
        "approve",
        "reject",
        "schedule",
        "send",
        "regenerate",
        "research",
    ]:
        d = find(rows(db, "drafts"), i)
        check(
            d and d["state"] in ["Review", "Approved", "Scheduled", "Failed"],
            "Draft is closed",
        )
        c = d["company"]
        x = find(xs, c)
        agent = "Personalized Outreach"
        detail = str(i)
        if action == "send":
            return deliver(db, x, d, cfg, user)
        state = "Review"
        if action == "edit":
            check(
                p["subject"].strip()
                and p["body"].strip()
                and p["campaign"] in cfg["campaigns"],
                "Check draft",
            )
            d.update({k: p[k] for k in ["subject", "body", "campaign", "owner"]})
        if action == "regenerate":
            d.update(compose(x, cfg, d["kind"], not d["alt"]))
        if action == "approve":
            check(d["state"] == "Review", "Return draft to review first")
            guard(db, x, d, cfg)
            if not DEMO:
                check(io.account(db), "Connect a mailbox first")
                d["sender"] = io.account(db)["email"]
            state = "Approved"
            action = "Approved"
            detail = json.dumps([i, d["recipient"], d["subject"], d["body"]])
        if action == "reject":
            state = "Rejected"
        if action == "research":
            state = "Research requested"
            if x.get("board"):
                db.execute(
                    "UPDATE jobs SET status='Queued',attempts=0 WHERE board=? AND status!='Running'",
                    (x["board"],),
                )
        if action == "schedule":
            check(
                (DEMO or os.getenv("OUTBOUND") == "approved")
                and d["state"] == "Approved"
                and datetime.fromisoformat(p["due"]) > datetime.fromisoformat(now()),
                "Approve first and choose a future time",
            )
            guard(db, x, d, cfg)
            state = "Scheduled"
            d["due"] = p["due"]
        update(db, d, state)
    else:
        check(x, "Unknown company")
        if action == "contact":
            if p.get("profile"):
                check(
                    re.fullmatch(
                        r"https://(?:www\.)?linkedin\.com/in/[A-Za-z0-9%_-]+/?",
                        p["profile"],
                    ),
                    "Use a professional LinkedIn profile URL",
                )
            check(type(p["checked"]) == bool, "Check verification")
            save_contact(
                db,
                c,
                {
                    k: p.get(k, "")
                    for k in [
                        "profile",
                        "division",
                        "seniority",
                        "email",
                        "person",
                        "title",
                        "reference",
                        "checked",
                        "restriction",
                    ]
                },
                now(),
            )
            db.execute(
                "UPDATE drafts SET state='Review' WHERE company=? AND state IN ('Scheduled','Approved')",
                (c,),
            )
        elif action == "draft":
            check(
                x.get("email") and not x["blocked"] and x["current"],
                "Check contact and evidence",
            )
            d = compose(x, cfg, p["kind"])
            if d["kind"] == "Follow-up":
                check(
                    not db.execute(
                        "SELECT 1 FROM responses WHERE company=?", (c,)
                    ).fetchone(),
                    "A reply stops follow-ups",
                )
            if d["kind"] == "Initial outreach":
                check(
                    not db.execute(
                        "SELECT 1 FROM drafts WHERE company=? AND state IN ('Delivered','Submitted','Uncertain')",
                        (c,),
                    ).fetchone()
                    and not db.execute(
                        "SELECT 1 FROM responses WHERE company=?", (c,)
                    ).fetchone(),
                    "Existing relationship",
                )
            db.execute(
                "INSERT INTO drafts VALUES(NULL,?,'Review',?)", (c, json.dumps(d))
            )
            log(
                db,
                c,
                "Opportunity Matching",
                "Evidence assessed",
                json.dumps(
                    {k: x[k] for k in ["score", "points", "coverage", "source"]}
                ),
            )
            log(db, c, "Recruitment Proposition", "Format selected", x["format"])
            agent = "Personalized Outreach"
            detail = d["kind"]
        elif action == "reply":
            check(p["text"].strip(), "Enter a reply")
            detail = classify(p["text"])
            db.execute(
                "INSERT INTO responses VALUES(NULL,?,?,?,?)",
                (c, now(), p["text"], detail),
            )
            db.execute(
                "UPDATE drafts SET state='Cancelled' WHERE company=? AND state IN ('Review','Scheduled','Approved','Failed')",
                (c,),
            )
            if detail in ["Unsubscribe", "Delivery failure"] and x.get("email"):
                db.execute(
                    "INSERT OR IGNORE INTO suppression VALUES(?,?)",
                    (x["email"], detail),
                )
            agent = "Response Intelligence"
        elif action == "book":
            reply = db.execute(
                "SELECT category FROM responses WHERE company=? ORDER BY id DESC", (c,)
            ).fetchone()
            check(
                not x["blocked"]
                and x.get("checked")
                and reply
                and reply[0] in positive,
                "Requires interest and verified contact",
            )
            t = datetime.fromisoformat(p["slot"])
            check(
                t > datetime.fromisoformat(now())
                and all(
                    abs((datetime.fromisoformat(m["slot"]) - t).total_seconds()) >= 1800
                    for m in rows(db, "meetings")
                ),
                "Choose a free future 30-minute slot",
            )
            if DEMO:
                detail = provider.invite(p["slot"])
            elif p.get("invite") is True:
                detail = live.invite(db, x, p, user)
            else:
                url(p["confirmation"])
                check(p["confirmed"] is True, "Verify calendar confirmation")
                detail = p["confirmation"]
            check(detail, "Missing confirmation")
            db.execute(
                "INSERT INTO meetings VALUES(NULL,?,?,?,'Scheduled')",
                (c, p["slot"], detail),
            )
            agent = "Meeting Coordination"
        elif action == "outcome":
            db.execute(
                "UPDATE meetings SET outcome=? WHERE company=? AND id=?",
                (p["outcome"], c, p["meeting"]),
            )
            detail = p["outcome"]
            agent = "Strategic Learning"
        elif action == "note":
            detail = p["note"]
            agent = "Relationship Memory"
        elif action == "assign":
            db.execute(
                "UPDATE companies SET data=json_set(data,'$.owner',?) WHERE id=?",
                (p["owner"], c),
            )
            detail = p["owner"]
        else:
            raise HTTPException(404, "Unknown action")
    log(db, c, agent, action, detail, user)
    return detail


routes.register(app, auth, database, execute, lambda: DEMO, accounts)


@app.post("/v2/contact/{action}")
def professional_lookup(action: str, b: Action, a=Depends(auth)):
    check(
        not DEMO and a[1] == "admin" and b.data.get("authorized") is True,
        "Administrator authorization required",
        403,
    )
    return professional.query(database, a[0], a[2], b.id, action)


@app.post("/v2/scan/{cmd}")
def scan_action(cmd: str, b: Action, a=Depends(auth)):
    org, role, user = a
    check(not DEMO and role == "admin", "Research administrator required", 403)
    if cmd == "step":
        return scanner.step(database, org)
    with database(org) as db:
        try:
            return scanner.command(db, cmd, b.data, user, settings(db))
        except (ValueError, TypeError):
            raise HTTPException(422, "Check scan options")


@app.post("/v2/download/{kind}")
def download(kind: str, b: Action, a=Depends(auth)):
    result = exports.export(state(a), kind, b.data)
    with database(a[0]) as db:
        log(db, None, "Exports", "Downloaded", kind, a[2])
    return result


@app.post("/v2/preferences")
def scan_preferences(b: Action, a=Depends(auth)):
    check(a[1] == "admin" and not PREVIEW, "Administrator required", 403)
    with database(a[0]) as db:
        cfg = settings(db)
        opt = discovery.config(cfg)
        p = b.data
        for k, limit in dict(
            budget=500,
            daily=2000,
            interval=720,
            pageSize=100,
            maxAge=365,
            minimumFixed=500,
        ).items():
            if k in p:
                check(
                    type(p[k]) == int
                    and (0 if k in ["maxAge", "minimumFixed"] else 1) <= p[k] <= limit,
                    "Check " + k,
                )
                opt[k] = p[k]
        for k in ["enabled", "salesFilter"]:
            if k in p:
                check(type(p[k]) == bool, "Invalid setting")
                opt[k] = p[k]

        def valid(v):
            return (
                isinstance(v, list)
                and len(v) <= 500
                and all(isinstance(t, str) and 0 < len(t.strip()) <= 150 for t in v)
            )

        for k in ["locations", "watchlist", "sourceTypes"]:
            if k in p:
                check(valid(p[k]), "Invalid list")
                opt[k] = p[k]
        if "taxonomy" in p:
            t = p["taxonomy"]
            check(
                isinstance(t, dict)
                and 0 < len(t) <= 30
                and valid(list(t))
                and all(valid(v) and v for v in t.values()),
                "Invalid families",
            )
            opt["taxonomy"] = t
        if "scoreWeights" in p:
            w = p["scoreWeights"]
            check(
                isinstance(w, list)
                and len(w) == 8
                and all(type(n) == int and n >= 0 for n in w)
                and sum(w) == 100,
                "Weights must total 100",
            )
            opt["scoreWeights"] = w
        cfg["scanner"] = opt
        save_cfg(db, cfg)
        log(db, None, "Market Scanner", "Preferences updated", "Configuration", a[2])
        return "Saved"


app.mount("/", StaticFiles(directory=ROOT / "static", html=True))
