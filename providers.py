"""Demo delivery and compatibility adapter for a single Greenhouse vacancy."""

import httpx, re


from engine import now, check, url


class Demo:
    def send(self, draft):
        return "Delivered"

    def invite(self, slot):
        return "Simulated invitation"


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
