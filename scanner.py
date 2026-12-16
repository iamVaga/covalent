"""Transactional queue. Claim one board, fetch outside the tenant lock, checkpoint each result."""

import json, time, os, secrets, re
import httpx
from datetime import datetime, timedelta
import discovery as d
from engine import rows, log, check, now, url, match, save_contact
import research


def last(db):
    row = db.execute("SELECT id,data FROM scans ORDER BY id DESC LIMIT 1").fetchone()
    return dict(json.loads(row[1]), id=row[0]) if row else None


def save(db, run):
    db.execute("UPDATE scans SET data=? WHERE id=?", (json.dumps(run), run["id"]))


def new(db, cfg, mode, actor, params={}):
    previous = last(db)
    check(
        not previous or previous["status"] != "Running",
        "A scan is already running",
        409,
    )
    check(mode in d.MODES, "Unknown scan profile")
    options = d.config(cfg)
    boards = d.registry()
    selected = params.get("boards", [])
    check(
        isinstance(selected, list) and all(k in boards for k in selected),
        "Invalid board",
    )
    keys = [
        k
        for k, m in boards.items()
        if m["provider"] in options["sourceTypes"] and (not selected or k in selected)
    ]
    if mode == "Employer Watchlist Scan":
        watch = {
            d.norm(n) for n in sum(d.WATCH.values(), []) + options.get("watchlist", [])
        }
        keys = [k for k in keys if d.norm(boards[k]["name"]) in watch]
    first = [
        "paytm",
        "sarvam",
        "Freshworks",
        "stripe",
        "yc-directory",
        "groww",
        "razorpaysoftwareprivatelimited",
        "rubrik",
        "cohere",
        "mongodb",
        "databricks",
        "cloudflare",
        "palantir",
    ]
    keys = sorted(
        keys,
        key=lambda k: (
            first.index(k) if k in first else 999 if k == "BoschGroup" else len(first)
        ),
    )[: d.MODES[mode]]
    check(keys, "No connected sources match this selection")
    plan = d.planner(cfg, params.get("families"))
    check(plan, "No matching families")
    budget = min(
        options["budget"], max(1, int(params.get("budget", options["budget"])))
    )
    run = dict(
        started=now(),
        mode=mode,
        actor=actor,
        status="Running",
        plan=list(plan),
        keys=keys,
        index=0,
        used=0,
        budget=budget,
        failed=0,
        attempt=0,
        lease="",
        retry="",
        refresh=params.get("refresh") is True,
    )
    run["id"] = db.execute(
        "INSERT INTO scans VALUES(NULL,?) RETURNING id", (json.dumps(run),)
    ).fetchone()[0]
    log(
        db,
        None,
        "Search Query Planner",
        mode,
        str(len(plan)) + " families across " + str(len(keys)) + " sources",
        actor,
    )
    return run


def command(db, cmd, p, user, cfg):
    if cmd == "start":
        return new(db, cfg, p.get("mode", "Standard Scan"), user, p)
    run = last(db)
    check(run, "No previous scan")
    if cmd == "cancel":
        check(run["status"] == "Running", "Scan already stopped")
        run.update(status="Cancelled", lease="")
    elif cmd == "resume":
        check(run["status"] in ["Cancelled", "Paused"], "No paused scan")
        run.update(
            status="Running",
            lease="",
            retry="",
            budget=run["used"] + d.config(cfg)["budget"],
        )
    else:
        check(False, "Unknown action")
    save(db, run)
    log(db, None, "Discovery", cmd, run["id"], user)
    return run


def bulk(db, sql, seq):
    if not seq:
        return
    if hasattr(db, "conn"):
        with db.conn.cursor() as cur:
            cur.executemany(sql.replace("?", "%s"), seq)
    else:
        db.executemany(sql, seq)


def persist(db, key, m, cfg, signals, stats):
    if m["provider"] == "yc":
        bulk(
            db,
            "INSERT INTO portfolio VALUES(?,?) ON CONFLICT(domain) DO UPDATE SET data=excluded.data",
            [(p["domain"], json.dumps(p)) for p in signals],
        )
        stats["raw"] = stats["portfolio"] = len(signals)
        return
    old = db.execute(
        "SELECT id FROM companies WHERE domain=?", (url(m["website"]),)
    ).fetchone()
    existing = (
        {
            r["source"]: json.loads(r["data"])
            for r in db.execute("SELECT * FROM evidence WHERE company=?", (old[0],))
        }
        if old
        else {}
    )
    stamp = now()
    changes = []
    stale = []
    for s in signals:
        prev = existing.pop(s["source"], {})
        s["first"] = prev.get("first") or stamp
        if (
            not prev
            or not prev.get("verified")
            or prev.get("evidence") != s["evidence"]
        ):
            changes.append((s["source"], stamp, json.dumps(s)))
    for source, prior in existing.items():
        if (
            stats.get("subset")
            or prior.get("board", key) != key
            or not prior.get("verified")
        ):
            continue
        prior.update(verified=False, withdrawn=stamp)
        stale.append((json.dumps(prior), source))
        changes.append((source, stamp, json.dumps(prior)))
    stats["expired"] += len(stale)
    bulk(db, "UPDATE evidence SET data=? WHERE source=?", stale)
    bulk(db, "INSERT INTO snapshots(source,stamp,data) VALUES(?,?,?)", changes)
    if signals or not stats.get("subset"):
        research.analyze(db, key, m, cfg, signals)
    students = rows(db, "students")
    stats["matched"] = sum(s["kind"] == "Open roles" for s in signals)
    stats["qualified"] = sum(
        d.job_scores(s, cfg, students)["qualified"]
        for s in signals
        if s["kind"] == "Open roles"
    )
    stats["changed"] = len(changes)


def step(database, org, scheduled=False):
    with database(org) as db:
        cfg = rows(db, "config")[0]
        opts = d.config(cfg)
        run = last(db)
        if (
            scheduled
            and opts["enabled"]
            and (
                not run
                or (
                    run["status"] in ("Complete", "Partial")
                    and run["started"] <= now(-opts["interval"] / 24)
                )
            )
        ):
            run = new(db, cfg, "Deep Market Scan", "Scheduler")
        if not run or run["status"] != "Running":
            return run
        if run.get("until", "") > now() and run["lease"] or run["retry"] > now():
            return run
        k = run["keys"][run["index"]]
        m = d.registry()[k]
        today = sum(
            j["requests"]
            for j in rows(db, "observations")
            if j["stamp"][:10] == now()[:10]
        )
        available = min(opts["daily"] - today, run["budget"] - run["used"])
        if available <= 0:
            run["status"] = "Paused"
            save(db, run)
            return run
        stamp = secrets.token_hex(8)
        run.update(lease=stamp, until=now(2 / 1440))
        save(db, run)
        entry = db.execute(
            "SELECT data FROM scan_checkpoints WHERE board=?", (k,)
        ).fetchone()
        cp = json.loads(entry[0]) if entry else {}
        fingerprint = d.digest(
            json.dumps([opts, run["plan"], cfg["roles"], m], sort_keys=True)
        )
        if cp.get("fingerprint") != fingerprint:
            cp = {}
        stats = d.counters(k, m, min(available, 10))
        stats["query"] = " OR ".join(run["plan"]) + " · " + m["name"]
        stats["qualified"] = 0
    start = time.monotonic()
    status = "Complete"
    if cp.get("success", "") > now(-1 / 24) and not run["refresh"]:
        status = "Cached"
        stats["matched"] = cp["matched"]
        stats["qualified"] = cp.get("qualified", 0)
    else:
        try:
            local = cfg.copy()
            local["roles"] = []
            local["scanner"] = {**opts, "taxonomy": d.planner(cfg, run["plan"])}
            signals = d.scan(k, m, local, stats, checkpoint=cp)
        except d.Budget:
            status = "Continue"
        except Exception as e:
            status = "Failed"
            stats["error"] = type(e).__name__
            if isinstance(e, httpx.HTTPStatusError):
                stats["error"] = "HTTP " + str(e.response.status_code)
                if e.response.status_code == 429:
                    delay = e.response.headers.get("Retry-After", "60")
                    stats["cooldown"] = min(3600, int(delay)) if delay.isdigit() else 60
            if hasattr(e, "detail"):
                stats["error"] = str(e.detail)[:100]
    with database(org) as db:
        r = last(db)
        if not r or r["lease"] != stamp or r["status"] != "Running":
            return r
        r["lease"] = ""
        r["used"] += stats["requests"]
        if status == "Complete":
            db.execute("SAVEPOINT source_write")
            try:
                stats["subset"] = set(run["plan"]) != set(d.planner(cfg))
                persist(db, k, m, cfg, signals, stats)
                cp = dict(
                    success=now(),
                    matched=stats["matched"],
                    qualified=stats["qualified"],
                )
            except Exception as exc:
                db.execute("ROLLBACK TO SAVEPOINT source_write")
                status = "Failed"
                stats["error"] = "Save failed · " + type(exc).__name__
            db.execute("RELEASE SAVEPOINT source_write")
        cp["fingerprint"] = fingerprint
        db.execute(
            "INSERT INTO scan_checkpoints VALUES(?,?) ON CONFLICT(board) DO UPDATE SET data=excluded.data",
            (k, json.dumps(cp)),
        )
        if status == "Failed" and r["attempt"] < 2:
            r["attempt"] += 1
            r["retry"] = now(stats.get("cooldown", 2 ** r["attempt"]) / 86400)
            status = "Retry"
        elif status != "Continue":
            r.update(index=r["index"] + 1, attempt=0, retry="")
            if status == "Failed":
                r["failed"] += 1
        if r["index"] >= len(r["keys"]):
            r.update(status="Partial" if r["failed"] else "Complete", finished=now())
        elif r["used"] >= r["budget"]:
            r["status"] = "Paused"
        stats.update(status=status, seconds=round(time.monotonic() - start, 2))
        db.execute(
            "INSERT INTO observations VALUES(NULL,?,?)", (r["id"], json.dumps(stats))
        )
        log(db, None, "Market Scanner", status, k + " · " + stats["error"])
        save(db, r)
        return r
