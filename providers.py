"""Adapters accept short-lived tokens from an external credential manager."""

import httpx, os, re
from email.message import EmailMessage
from base64 import urlsafe_b64encode
from engine import now, check, url


class Demo:
    def send(self, draft):
        return "Delivered"

    def invite(self, slot):
        return "Simulated invitation"


class Google:
    def __init__(self, token):
        self.api = httpx.Client(
            headers={"Authorization": "Bearer " + token}, timeout=10
        )

    def inbox(self):
        return (
            self.api.get(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages",
                params={"q": "in:inbox", "maxResults": 25},
            )
            .raise_for_status()
            .json()
        )

    def availability(self, start, end):
        return (
            self.api.post(
                "https://www.googleapis.com/calendar/v3/freeBusy",
                json=dict(timeMin=start, timeMax=end, items=[dict(id="primary")]),
            )
            .raise_for_status()
            .json()
        )

    def send(self, draft):
        msg = EmailMessage()
        msg["From"] = os.environ["SENDER"]
        msg["To"] = draft["recipient"]
        msg["Subject"] = draft["subject"]
        msg.set_content(draft["body"])
        return (
            self.api.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                json={"raw": urlsafe_b64encode(msg.as_bytes()).decode()},
            )
            .raise_for_status()
            .json()["id"]
        )

    def invite(self, event):
        return (
            self.api.post(
                "https://www.googleapis.com/calendar/v3/calendars/primary/events?sendUpdates=all",
                json=event,
            )
            .raise_for_status()
            .json()["id"]
        )


def greenhouse(board, cfg):
    check(re.fullmatch("[A-Za-z0-9_-]{1,80}", board), "Invalid board")
    endpoint = "https://boards-api.greenhouse.io/v1/boards/" + board
    data = httpx.get(endpoint + "/jobs", timeout=7).raise_for_status().json()
    for job in data["jobs"][:500]:
        title = job["title"][:160]
        if not any(r.lower() in title.lower() for r in cfg["roles"]):
            continue
        link = job["absolute_url"]
        url(link)
        city = job["location"]["name"][:120]
        published = job.get("first_published") or ""
        return dict(
            kind="Open roles",
            source=link,
            published=published[:10],
            expires=now(7)[:10],
            verified=True,
            confidence=90,
            expansion=False,
            evidence=title + " · " + city + " · Greenhouse listing",
            role=title,
            city=city,
        )
    return None
