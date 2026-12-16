import os, secrets, hashlib, hmac
from fastapi import Request, Depends, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from engine import now, check, log
import integrations as io
import live


def verify(password, config):
    if "password_hash" not in config:
        return (
            bool(config.get("password"))
            and not os.getenv("DATABASE_URL")
            and hmac.compare_digest(
                password.encode(), config.get("password", "").encode()
            )
        )
    salt, digest = config["password_hash"].split(":")
    return hmac.compare_digest(
        hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1
        ).hex(),
        digest,
    )


def register(app, auth, database, execute, is_demo, accounts):
    @app.get("/healthz")
    def health():
        return {"ok": True}

    @app.get("/readyz")
    def ready():
        if not accounts and not is_demo():
            return JSONResponse({"ready": False}, 503)
        for org in {a["org"] for a in accounts.values()}:
            with database(org) as db:
                db.execute("SELECT 1")
        return {"ready": True}

    def admin(a=Depends(auth)):
        check(
            not is_demo() and a[1] == "admin",
            "Administrator in research mode required",
            403,
        )
        return a

    @app.post("/connect/{provider}")
    def connect(provider: str, a=Depends(admin)):
        with database(a[0]) as db:
            location, state = io.authorize(db, provider, a[2])
            res = JSONResponse({"url": location})
            res.set_cookie(
                "cv_oauth",
                state,
                httponly=True,
                samesite="lax",
                secure=io.callback(provider).startswith("https"),
                max_age=600,
                path="/oauth",
            )
            return res

    @app.get("/oauth/{provider}/callback")
    def callback(
        provider: str,
        request: Request,
        state: str = "",
        code: str = "",
        a=Depends(admin),
    ):
        check(
            state
            and secrets.compare_digest(request.cookies.get("cv_oauth", ""), state),
            "Invalid session",
            403,
        )
        with database(a[0]) as db:
            io.finish(db, provider, state, code, a[2])
        r = RedirectResponse("/", 303)
        r.delete_cookie("cv_oauth", path="/oauth")
        return r

    @app.post("/office/{command}")
    def office(command: str, a=Depends(admin)):
        with database(a[0]) as db:
            if command == "disconnect":
                db.execute("DELETE FROM mailbox")
                db.execute("DELETE FROM oauth")
                db.execute(
                    "UPDATE drafts SET state='Review' WHERE state IN ('Approved','Scheduled')"
                )
                log(db, None, "OAuth", "Disconnected", "", a[2])
                return "Disconnected. Revoke access in the provider console."
            if command == "sync":
                return str(live.synchronize(db, execute)) + " new replies"
            if command == "slots":
                return io.Office(db).slots()
            if command in ["email", "calendar"]:
                return live.self_test(db, command, a[2])
            raise HTTPException(404, "Unknown operation")
