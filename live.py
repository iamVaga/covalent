import os, json, hashlib, secrets
from datetime import datetime
from fastapi import HTTPException
from engine import check, log, now, rows
import integrations as io


def synchronize(db, execute):
    m = io.account(db)
    check(m, "Connect a mailbox")
    start = now()
    users = {p["email"]: p["company"] for p in rows(db, "contacts") if p.get("checked")}
    count = 0
    for mid, sender, body in io.Office(db).inbox(m["synced"], users):
        if db.execute("SELECT 1 FROM receipts WHERE remote=?", (mid,)).fetchone():
            continue
        c = users[sender]
        db.execute("INSERT INTO receipts VALUES(?,?,?)", (mid, c, start))
        execute(db, "reply", c, dict(text=body), "Mailbox")
        count += 1
    db.execute("UPDATE mailbox SET synced=? WHERE id=1", (start,))
    if count:
        log(db, None, "Response Intelligence", "Processed replies", count)
    return count


def reserve(db, key, c, user):
    check(
        not db.execute("SELECT 1 FROM dispatch WHERE key=?", (key,)).fetchone(),
        "Already attempted. Reconcile with provider history.",
        409,
    )
    db.execute("INSERT INTO dispatch VALUES(?,?,'Pending',?,'')", (key, c, now()))
    log(db, c, "Dispatch", "Reserved", key, user)
    # A crash after this point must never cause an automatic resend.
    db.commit()
    if hasattr(db, "begin"):
        db.begin()
    else:
        db.execute("BEGIN IMMEDIATE")


def send(db, x, d, user, execute, guard, update):
    check(d["state"] in ["Approved", "Scheduled"], "Human approval required")
    check(os.getenv("OUTBOUND") == "approved", "External outreach disabled", 403)
    io.policy(d["recipient"])
    synchronize(db, execute)
    current = db.execute("SELECT state FROM drafts WHERE id=?", (d["id"],)).fetchone()
    if current[0] != d["state"]:
        return "Cancelled"
    cfg = rows(db, "config")[0]
    guard(db, x, d, cfg)
    check(d.get("sender") == io.account(db)["email"], "Sender changed")
    count = db.execute(
        "SELECT COUNT(*) FROM dispatch WHERE key LIKE 'mail-%' AND stamp>=?",
        (now()[:10],),
    ).fetchone()[0]
    check(count < cfg["limit"], "Daily sending limit reached")
    key = "mail-" + str(d["id"])
    client = io.Office(db)
    reserve(db, key, x["id"], user)
    latest = next(y for y in rows(db, "drafts") if y["id"] == d["id"])
    check(
        latest == d and io.account(db) and io.account(db)["email"] == d["sender"],
        "Review changed before dispatch",
    )
    guard(db, x, d, rows(db, "config")[0])
    try:
        ref = client.send(d, hashlib.sha256((client.sender + key).encode()).hexdigest())
        check(ref, "Missing provider reference")
        state = "Submitted"
    except Exception:
        state = "Uncertain"
        ref = "Check sent folder before any further action"
    db.execute("UPDATE dispatch SET state=?,reference=? WHERE key=?", (state, ref, key))
    d["providerReference"] = ref
    update(db, d, state)
    log(db, x["id"], "Relationship Memory", state, ref, user)
    return state


def invite(db, x, p, user):
    check(
        p.get("confirmed") is True and p.get("recipient") == x["email"],
        "Confirm invitation recipient",
    )
    check(os.getenv("OUTBOUND") == "approved", "External invitations disabled", 403)
    io.policy(x["email"])
    cfg = rows(db, "config")[0]
    check(not cfg["paused"], "Sending paused")
    key = "event-" + p["slot"]
    client = io.Office(db)
    reserve(db, key, x["id"], user)
    try:
        check(
            not rows(db, "config")[0]["paused"]
            and io.account(db)["email"] == client.sender,
            "Sending paused",
        )
        contact = next(r for r in rows(db, "contacts") if r["company"] == x["id"])
        check(
            contact["email"] == x["email"]
            and contact["checked"]
            and not contact.get("restriction")
            and not db.execute(
                "SELECT 1 FROM suppression WHERE email=?", (x["email"],)
            ).fetchone(),
            "Contact changed",
        )
        result = client.invite(
            x["email"],
            p["slot"],
            "Recruitment conversation · " + cfg["institution"] + " × " + x["name"],
            hashlib.sha256((client.sender + key).encode()).hexdigest(),
        )
        db.execute(
            "UPDATE dispatch SET state='Confirmed',reference=? WHERE key=?",
            (result, key),
        )
        return result
    except HTTPException as err:
        if err.status_code == 409:
            db.execute("DELETE FROM dispatch WHERE key=?", (key,))
            db.commit()
        raise
    except Exception:
        raise HTTPException(
            502, "Invitation uncertain. Check calendar before retrying."
        )


def self_test(db, what, user):
    check(
        what in ("email", "calendar") and os.getenv("OUTBOUND") == "self-test",
        "Self-test mode required",
    )
    client = io.Office(db)
    check(not rows(db, "config")[0]["paused"], "Sending paused")
    key = "self-" + what
    slots = client.slots() if what == "calendar" else None
    if slots is not None:
        check(slots, "No available slots")
    reserve(db, key, None, user)
    digest = hashlib.sha256((client.sender + key).encode()).hexdigest()
    if what == "email":
        ref = client.send(
            dict(
                recipient=client.sender,
                subject="COVALENT integration test",
                body="This is the authorized mailbox connectivity test. No action is required.",
            ),
            digest,
        )
    else:
        ref = client.invite(
            client.sender, slots[0], "COVALENT private integration test", digest
        )
    db.execute(
        "UPDATE dispatch SET state='Accepted',reference=? WHERE key=?", (ref, key)
    )
    log(db, None, "Self-test", what, ref, user)
    return "Provider accepted " + what
