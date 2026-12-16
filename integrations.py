"""Single institutional sender per tenant. Never return provider secrets to the browser."""

import os, json, secrets, hashlib, time, re, base64
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, quote
from email.message import EmailMessage
from email.utils import parseaddr
import httpx
from cryptography.fernet import Fernet
from engine import check, now, log

GOOGLE = "https://www.googleapis.com"
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
GRAPH = "https://graph.microsoft.com/v1.0/me"
MS = "https://login.microsoftonline.com/organizations/oauth2/v2.0/"
PROVIDERS = {
    "google": (
        "https://accounts.google.com/o/oauth2/v2/auth",
        "https://oauth2.googleapis.com/token",
        " ".join(
            GOOGLE + "/auth/" + s
            for s in [
                "gmail.send",
                "gmail.readonly",
                "calendar.events",
                "calendar.freebusy",
            ]
        ),
    ),
    "microsoft": (
        MS + "authorize",
        MS + "token",
        "offline_access User.Read Mail.Read Mail.Send Calendars.ReadWrite",
    ),
}
IST = timezone(timedelta(hours=5, minutes=30))


def available():
    return [
        k
        for k in PROVIDERS
        if all(
            os.getenv(v)
            for v in [
                "TOKEN_KEY",
                "PUBLIC_URL",
                "SENDER",
                k.upper() + "_CLIENT_ID",
                k.upper() + "_CLIENT_SECRET",
            ]
        )
    ]


def seal(data):
    return (
        Fernet(os.environ["TOKEN_KEY"].encode())
        .encrypt(json.dumps(data).encode())
        .decode()
    )


def unseal(value):
    return json.loads(Fernet(os.environ["TOKEN_KEY"].encode()).decrypt(value.encode()))


def callback(k):
    origin = os.environ["PUBLIC_URL"].rstrip("/")
    check(
        origin.startswith("https://") or origin.startswith("http://127.0.0.1:"),
        "Configure HTTPS",
    )
    return origin + "/oauth/" + k + "/callback"


def safe(k):
    check(k in available(), "OAuth client unavailable", 503)
    return os.environ[k.upper() + "_CLIENT_ID"]


def authorize(db, k, user):
    client = safe(k)
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    db.execute("DELETE FROM oauth WHERE expires<? OR actor=?", (now(), user))
    db.execute(
        "INSERT INTO oauth VALUES(?,?,?,?,?)",
        (state, user, seal(verifier), k, now(10 / 1440)),
    )
    params = dict(
        client_id=client,
        scope=PROVIDERS[k][2],
        redirect_uri=callback(k),
        response_type="code",
        state=state,
        code_challenge=challenge,
        code_challenge_method="S256",
        login_hint=os.environ["SENDER"],
        prompt="consent",
    )
    if k == "google":
        params["access_type"] = "offline"
    return PROVIDERS[k][0] + "?" + urlencode(params), state


def token(k, **params):
    data = (
        httpx.post(
            PROVIDERS[k][1],
            timeout=12,
            data=dict(
                client_id=safe(k),
                client_secret=os.environ[k.upper() + "_CLIENT_SECRET"],
                **params,
            ),
        )
        .raise_for_status()
        .json()
    )
    return dict(
        access=data["access_token"],
        refresh=data.get("refresh_token") or params.get("refresh_token"),
        expires=time.time() + int(data["expires_in"]),
    )


def call(method, url, access, **kw):
    headers = {"Authorization": "Bearer " + access, **kw.pop("headers", {})}
    response = httpx.request(
        method, url, headers=headers, timeout=12, **kw
    ).raise_for_status()
    return response.json() if response.content else {}


def finish(db, k, state, code, user):
    row = db.execute(
        "SELECT * FROM oauth WHERE state=? AND actor=? AND provider=? AND expires>?",
        (state, user, k, now()),
    ).fetchone()
    check(row and code, "Expired authorization", 403)
    db.execute("DELETE FROM oauth WHERE state=?", (state,))
    data = token(
        k,
        grant_type="authorization_code",
        code=code,
        redirect_uri=callback(k),
        code_verifier=unseal(row["verifier"]),
    )
    check(data["refresh"], "Offline access not granted")
    profile = call(
        "GET", GMAIL + "/profile" if k == "google" else GRAPH, data["access"]
    )
    sender = (
        profile.get("emailAddress")
        if k == "google"
        else profile.get("mail") or profile.get("userPrincipalName")
    ) or ""
    check(
        sender and sender.lower() == os.environ["SENDER"].lower(),
        "Unexpected institutional identity",
        403,
    )
    db.execute(
        "INSERT INTO mailbox VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET provider=excluded.provider,email=excluded.email,secret=excluded.secret,synced=excluded.synced",
        (k, sender.lower(), seal(data), now()),
    )
    db.execute(
        "UPDATE drafts SET state='Review' WHERE state IN ('Approved','Scheduled')"
    )
    log(db, None, "OAuth", "Connected", k, user)


def account(db):
    row = db.execute("SELECT provider,email,synced FROM mailbox WHERE id=1").fetchone()
    return dict(row) if row else None


def enabled():
    return os.getenv("OUTBOUND", "off") in ["self-test", "approved"]


def policy(to):
    check(
        enabled()
        and (not os.getenv("SELF_ONLY") or to.lower() == os.environ["SENDER"].lower())
        and (
            os.environ["OUTBOUND"] == "approved"
            or to.lower() == os.environ["SENDER"].lower()
        ),
        "Recipient outside sending policy",
        403,
    )


def plain(part):
    if part.get("mimeType") == "text/plain" and not part.get("filename"):
        return base64.urlsafe_b64decode(
            part.get("body", {}).get("data", "") + "==="
        ).decode("utf-8", "replace")
    return "\n".join(
        plain(p) for p in part.get("parts", []) if not p.get("filename")
    ).strip()


class Office:
    def __init__(self, db):
        m = db.execute("SELECT * FROM mailbox WHERE id=1").fetchone()
        check(
            m and m["email"] == os.environ.get("SENDER", "").lower(),
            "Connect the authorized mailbox in Settings",
            403,
        )
        self.k, self.sender = m["provider"], m["email"]
        self.google = self.k == "google"
        data = unseal(m["secret"])
        if data["expires"] < time.time() + 120:
            data = token(
                self.k, grant_type="refresh_token", refresh_token=data["refresh"]
            )
            db.execute("UPDATE mailbox SET secret=? WHERE id=1", (seal(data),))
        self.access = data["access"]

    def api(self, method, url, **kw):
        return call(method, url, self.access, **kw)

    def send(self, d, key):
        to = d["recipient"]
        policy(to)
        if self.google:
            msg = EmailMessage()
            msg["To"] = to
            msg["From"] = self.sender
            msg["Subject"] = d["subject"]
            msg["Message-ID"] = "<" + key + "@" + self.sender.split("@")[1] + ">"
            msg.set_content(d["body"])
            return self.api(
                "POST",
                GMAIL + "/messages/send",
                json={"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()},
            )["id"]
        msg = dict(
            subject=d["subject"],
            body=dict(contentType="Text", content=d["body"]),
            toRecipients=[dict(emailAddress=dict(address=to))],
            internetMessageHeaders=[dict(name="X-Covalent-ID", value=key)],
        )
        self.api(
            "POST", GRAPH + "/sendMail", json=dict(message=msg, saveToSentItems=True)
        )
        return "accepted-" + key

    def busy(self, start, end):
        if self.google:
            data = self.api(
                "POST",
                GOOGLE + "/calendar/v3/freeBusy",
                json=dict(
                    timeMin=start.isoformat(),
                    timeMax=end.isoformat(),
                    items=[dict(id="primary")],
                ),
            )
            cal = data["calendars"]["primary"]
            check(not cal.get("errors"), "Calendar unavailable", 503)
            return [
                (datetime.fromisoformat(b["start"]), datetime.fromisoformat(b["end"]))
                for b in cal["busy"]
            ]
        utc = lambda d: dict(
            dateTime=d.astimezone(timezone.utc).replace(tzinfo=None).isoformat(),
            timeZone="UTC",
        )
        data = self.api(
            "POST",
            GRAPH + "/calendar/getSchedule",
            json=dict(
                schedules=[self.sender],
                startTime=utc(start),
                endTime=utc(end),
                availabilityViewInterval=30,
            ),
        )["value"][0]
        check(
            not data.get("error") and "scheduleItems" in data,
            "Calendar unavailable",
            503,
        )

        def stamp(v):
            check(v["timeZone"] == "UTC", "Unexpected timezone")
            return datetime.fromisoformat(v["dateTime"]).replace(tzinfo=timezone.utc)

        return [
            (stamp(b["start"]), stamp(b["end"]))
            for b in data["scheduleItems"]
            if b["status"] != "free"
        ]

    def slots(self):
        start = datetime.now(IST).replace(
            hour=0, minute=0, second=0, microsecond=0
        ) + timedelta(days=1)
        busy = self.busy(start, start + timedelta(days=7))
        slots = [
            start + timedelta(days=i, hours=h)
            for i in range(7)
            for h in (10, 11, 15, 16)
        ]
        return [
            s.replace(tzinfo=None).isoformat(timespec="minutes")
            for s in slots
            if s.weekday() < 5
            and not any(a < s + timedelta(minutes=30) and b > s for a, b in busy)
        ]

    def invite(self, to, slot, title, key):
        policy(to)
        start = datetime.fromisoformat(slot).replace(tzinfo=IST)
        end = start + timedelta(minutes=30)
        check(not self.busy(start, end), "Slot no longer available", 409)
        if self.google:
            data = self.api(
                "POST",
                GOOGLE + "/calendar/v3/calendars/primary/events?sendUpdates=all",
                json=dict(
                    id=key,
                    summary=title,
                    start=dict(dateTime=start.isoformat()),
                    end=dict(dateTime=end.isoformat()),
                    attendees=[dict(email=to)],
                ),
            )
        else:
            fmt = lambda d: dict(
                dateTime=d.replace(tzinfo=None).isoformat(),
                timeZone="India Standard Time",
            )
            data = self.api(
                "POST",
                GRAPH + "/events",
                json=dict(
                    transactionId=key,
                    subject=title,
                    start=fmt(start),
                    end=fmt(end),
                    attendees=[dict(emailAddress=dict(address=to), type="required")],
                ),
            )
        check(
            data.get("id")
            and data.get("status") != "cancelled"
            and not data.get("isCancelled"),
            "No calendar confirmation",
        )
        return data["id"]

    def inbox(self, since, allowed):
        # Pages are bounded. Never advance a checkpoint across a truncated batch.
        after = int(
            (
                datetime.fromisoformat(since).replace(tzinfo=IST) - timedelta(minutes=5)
            ).timestamp()
        )
        url = (
            GMAIL + "/messages"
            if self.google
            else GRAPH + "/mailFolders/inbox/messages"
        )
        params = (
            {"q": f"in:inbox after:{after}", "maxResults": 100}
            if self.google
            else {
                "$filter": "receivedDateTime ge "
                + datetime.fromtimestamp(after, timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                "$select": "id,from,subject,receivedDateTime",
                "$top": 100,
            }
        )
        for _ in range(5):
            data = self.api("GET", url, params=params)
            for msg in data.get("messages" if self.google else "value", []):
                mid = msg["id"]
                if self.google:
                    meta = self.api(
                        "GET",
                        GMAIL + "/messages/" + quote(mid, safe=""),
                        params={"format": "metadata", "metadataHeaders": "From"},
                    )
                    sender = parseaddr(
                        next(
                            (
                                h["value"]
                                for h in meta["payload"]["headers"]
                                if h["name"].lower() == "from"
                            ),
                            "",
                        )
                    )[1].lower()
                else:
                    sender = (
                        msg.get("from", {})
                        .get("emailAddress", {})
                        .get("address", "")
                        .lower()
                    )
                bounce = sender.split("@")[0] in ["mailer-daemon", "postmaster"]
                if sender not in allowed and not bounce:
                    continue
                if self.google:
                    part = self.api("GET", GMAIL + "/messages/" + quote(mid, safe=""))[
                        "payload"
                    ]
                    body = plain(part)
                else:
                    body = self.api(
                        "GET",
                        GRAPH + "/messages/" + quote(mid, safe=""),
                        params={"$select": "body"},
                        headers={"Prefer": 'outlook.body-content-type="text"'},
                    )["body"]["content"]
                if bounce:
                    hits = set(re.findall(r"[\w.+-]+@[\w.-]+", body.lower())) & set(
                        allowed
                    )
                    if len(hits) != 1:
                        continue
                    sender = hits.pop()
                    body = "Delivery failed\n" + body
                yield (
                    self.k + ":" + mid,
                    sender,
                    body[:30000] or "[Non-text response. Review original in mailbox.]",
                )
            if self.google and data.get("nextPageToken"):
                params["pageToken"] = data["nextPageToken"]
            elif not self.google and data.get("@odata.nextLink"):
                url = data["@odata.nextLink"]
                check(
                    url.startswith("https://graph.microsoft.com/v1.0/"),
                    "Invalid pagination URL",
                )
                params = {}
            else:
                return
        raise RuntimeError("Inbox needs operator review")
