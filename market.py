"""Isolated read-only market feed. No access to institutional databases or OAuth."""

from concurrent.futures import ThreadPoolExecutor, wait
from threading import Lock
import time, re
import research, discovery
from engine import cfg0, now
from fastapi.responses import JSONResponse

BOARDS = {
    "paytm": "Paytm",
    "Freshworks": "Freshworks",
    "sarvam": "Sarvam AI",
    "notion": "Notion",
    "cohere": "Cohere",
    "openai": "OpenAI",
    "palantir": "Palantir",
    "groww": "Groww",
    "stripe": "Stripe",
    "cloudflare": "Cloudflare",
    "rubrik": "Rubrik",
    "mongodb": "MongoDB",
    "databricks": "Databricks",
}
lock = Lock()
last = 0
cache = None


def fetch(board):
    try:
        signals = research.discover(
            board,
            next(
                dict(website="https://" + items[board][1], provider=p)
                for p, items in discovery.FEEDS.items()
                if board in items
            ),
            cfg0,
        )
    except Exception:
        return None
    result = []
    for s in signals:
        record = {
            k: s[k] for k in ["source", "role", "city", "published", "years", "skills"]
        }
        record["employer"] = BOARDS[board]
        record["india"] = bool(
            re.search(
                r"\b(india|bengaluru|bangalore|mumbai|pune|delhi|noida|gurgaon|gurugram|chennai|hyderabad)\b",
                s["city"],
                re.I,
            )
        )
        result.append(record)
    return result


def snapshot():
    global last, cache
    with lock:
        if cache is None or time.monotonic() - last > 3600:
            pool = ThreadPoolExecutor(max_workers=6)
            pending = {board: pool.submit(fetch, board) for board in BOARDS}
            done, _ = wait(pending.values(), timeout=18)
            results = {
                k: f.result() if f in done and not f.exception() else None
                for k, f in pending.items()
            }
            pool.shutdown(wait=False, cancel_futures=True)
            items = [job for batch in results.values() if batch for job in batch]
            cache = dict(
                retrieved=now(),
                jobs=sorted(items, key=lambda j: (not j["india"], j["employer"])),
                failed=[BOARDS[k] for k, v in results.items() if v is None],
                boards=list(BOARDS.values()),
            )
            last = time.monotonic()
        return JSONResponse(
            cache,
            headers={
                "Vercel-CDN-Cache-Control": "public, s-maxage=3600, stale-while-revalidate=600"
            },
        )
