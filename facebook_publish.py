"""Anteprima News: independent, fail-closed Facebook publication."""
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests
from PIL import Image

SITE = "https://www.anteprimanews.com"
PAGE_ID = "1597641606761440"
SYSTEM_USER_ID = "61597905947943"
GRAPH = "https://graph.facebook.com/v27.0"
MAX_IMAGE = 15 * 1024 * 1024
TOKEN = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN", "")
MODE = os.getenv("FACEBOOK_MODE", "dry-run")
LIMIT = 1
ROME = ZoneInfo("Europe/Rome")
MIN_GAP = timedelta(minutes=60)
DAILY_LIMIT = 14
DAY_START, DAY_END = 8, 23  # Europe/Rome; no new publication at night

def checked(response):
    try:
        result = response.json()
    except ValueError:
        raise RuntimeError(f"Graph request failed: HTTP {response.status_code}; no JSON response") from None
    if not isinstance(result, dict):
        raise RuntimeError("Unexpected Graph response")
    if not response.ok or "error" in result:
        error = result.get("error", {})
        if not isinstance(error, dict):
            error = {}
        code = error.get("code")
        subcode = error.get("error_subcode")
        # Only numeric codes, never raw response or credential.
        details = f"HTTP {response.status_code}"
        if isinstance(code, int):
            details += f", Meta code {code}"
        if isinstance(subcode, int):
            details += f", subcode {subcode}"
        raise RuntimeError("Graph request failed: " + details)
    return result

def graph(method, path, **kwargs):
    try:
        response = requests.request(method, GRAPH + "/" + path.lstrip("/"),
                                    headers={"Authorization": "Bearer " + TOKEN},
                                    timeout=35, allow_redirects=False, **kwargs)
    except requests.RequestException:
        raise RuntimeError("Graph network failure; no automatic write retry") from None
    return checked(response)

def pages(path, params, maximum=15):
    params = dict(params)
    cursors = set()
    for _ in range(maximum):
        payload = graph("GET", path, params=params)
        if not isinstance(payload.get("data"), list):
            raise RuntimeError("Unexpected Graph listing response")
        yield from payload["data"]
        paging = payload.get("paging", {})
        if not paging.get("next"):
            return
        after = paging.get("cursors", {}).get("after")
        if not after or after in cursors:
            break
        cursors.add(after)
        params["after"] = after
    raise RuntimeError("Incomplete Graph listing; refusing potential duplicate")

def authenticate_page():
    """Accept only the existing Page or its dedicated system user."""
    global TOKEN
    if not TOKEN:
        raise RuntimeError("Missing Facebook credential")
    who = graph("GET", "me", params={"fields": "id,name"})
    identity = str(who.get("id"))
    print("Graph identity matches known public Facebook profile:", identity == "61598446013999")
    print("Graph identity matches Page name:", normalize(str(who.get("name", ""))) == "anteprima news")
    print("Graph identity matches system user name:", normalize(str(who.get("name", ""))) == "anteprimaautomation")
    if identity == PAGE_ID:
        print("Page credential verified")
        return
    # Graph may return an app-scoped identity different from Business Suite.
    # The system name is only a read-only discovery hint, never a write authorization.
    if identity != SYSTEM_USER_ID and normalize(str(who.get("name", ""))) != "anteprimaautomation":
        raise RuntimeError("Credential does not match the authorized Page or system user")
    # Meta's supported system user flow: retrieve the assigned Page token.
    matches = [p for p in pages("me/accounts", {"fields": "id,name,access_token", "limit": 100})
               if str(p.get("id")) == PAGE_ID]
    if len(matches) != 1 or not matches[0].get("access_token"):
        raise RuntimeError("Expected Page not present among system user's assigned Pages")
    TOKEN = matches[0]["access_token"]
    # Do not log either credential; check the derived identity before any write.
    who = graph("GET", "me", params={"fields": "id,name"})
    if str(who.get("id")) != PAGE_ID:
        raise RuntimeError("Derived credential does not match the intended Page")
    print("System user and derived Page credential verified")

def site_url(url, prefix):
    parsed = urlparse(url)
    return (parsed.scheme == "https" and parsed.netloc == "www.anteprimanews.com"
            and parsed.path.startswith(prefix) and not parsed.username
            and not parsed.fragment and not parsed.query)

def site_get(url, prefix):
    if not site_url(url, prefix):
        raise ValueError("Invalid Anteprima URL")
    response = requests.get(url, timeout=30, allow_redirects=False)
    if response.status_code != 200:
        raise ValueError(f"Site HTTP {response.status_code}")
    return response

def normalize(s):
    return " ".join(s.split()).casefold()

def article_queue(now):
    doc = site_get(SITE + "/redazione-social.html", "/redazione-social.html").text
    match = re.search(r'<script[^>]*id="queue-data"[^>]*>(.*?)</script>', doc, re.S)
    if not match:
        raise RuntimeError("Public editorial queue missing")
    payload = json.loads(match.group(1))
    seen = set()
    items = []
    for item in payload["items"]:
        title, url, image = (item.get(k, "") for k in ("title", "url", "image"))
        if not title or not site_url(url, "/notizie/") or not site_url(image, "/foto/"):
            continue
        published = datetime.fromisoformat(item["published"])
        if not now - timedelta(hours=24) <= published <= now:
            continue
        if url in seen:
            continue
        seen.add(url)
        items.append(item)
    return sorted(items, key=lambda x: x["published"], reverse=True)

def asset(item):
    article = site_get(item["url"], "/notizie/")
    if normalize(item["title"]) not in normalize(article.text):
        # HTML entities may encode punctuation; verify decoded markup as well.
        import html
        if normalize(item["title"]) not in normalize(html.unescape(article.text)):
            raise ValueError("Article title does not match public page")
    response = site_get(item["image"], "/foto/")
    if not response.headers.get("Content-Type", "").startswith("image/") or len(response.content) > MAX_IMAGE:
        raise ValueError("Not a valid editorial image")
    with Image.open(io.BytesIO(response.content)) as source:
        source.thumbnail((1600, 1600))
        if min(source.size) < 280:
            raise ValueError("Image too small")
        buf = io.BytesIO()
        canvas = source.convert("RGB")
        brand = site_get(SITE + "/foto/anteprima-icon.png", "/foto/")
        with Image.open(io.BytesIO(brand.content)) as mark:
            icon = mark.convert("RGBA")
            side = max(40, min(112, round(min(canvas.size) * 0.13)))
            icon.thumbnail((side, side), Image.Resampling.LANCZOS)
            margin = max(10, side // 5)
            canvas.paste(icon, (canvas.width - icon.width - margin,
                                canvas.height - icon.height - margin), icon)
        canvas.save(buf, "JPEG", quality=88, optimize=True)
        return buf.getvalue()

def caption(item, illustration=None, include_summary=True):
    if illustration is None:
        illustration = urlparse(item.get("image","")).path.startswith("/foto/illustrazione-")
    title = item["title"].strip()
    summary = " ".join(str(item.get("summary") or "").split())
    if not include_summary or len(summary)>300 or normalize(summary)==normalize(title):
        summary = ""
    return (title + ("\n\n" + summary if summary else "") + ("\n\nIllustrazione editoriale generata con IA." if illustration else "")
            + "\n\nL'articolo completo nel primo commento.")

def recent_posts(now):
    return list(pages(PAGE_ID + "/feed", {
        "fields": "id,message,created_time,from{id}", "limit": 100,
        "since": int((now - timedelta(days=8)).timestamp())
    }))

def publication_window(now, posts):
    """Enforce cadence using actual Page timestamps, not the cron schedule."""
    local = now.astimezone(ROME)
    if not DAY_START <= local.hour < DAY_END:
        return False, "outside Italian publishing hours"
    stamps = []
    for post in posts:
        owner = str((post.get("from") or {}).get("id") or "")
        if owner and owner not in {PAGE_ID, "61598446013999"}:
            continue
        try:
            stamp = datetime.fromisoformat(post["created_time"].replace("Z", "+00:00"))
            if stamp.tzinfo is None or stamp > now:
                return False, "unverified Page post timestamp"
        except (KeyError, ValueError, TypeError, AttributeError):
            return False, "unverified Page post timestamp"
        stamps.append(stamp)
    if sum(t.astimezone(ROME).date() == local.date() for t in stamps) >= DAILY_LIMIT:
        return False, "daily editorial cap reached"
    if stamps and now - max(stamps) < MIN_GAP:
        return False, "waiting for minimum one-hour interval"
    return True, "publication slot available"


def existing_comment(post_id, item):
    for comment in pages(post_id + "/comments", {"fields": "id,message,from{id}", "limit": 100}):
        if item["url"] in comment.get("message", "") and str(comment.get("from", {}).get("id")) == PAGE_ID:
            return comment["id"]
    return None

def ensure_comment(post_id, item):
    existing = existing_comment(post_id, item)
    if existing:
        return existing
    result = graph("POST", post_id + "/comments", data={"message": "Leggi l'articolo: " + item["url"]})
    cid = result.get("id")
    if not cid:
        raise RuntimeError("Comment response lacks ID; verify manually")
    check = graph("GET", cid, params={"fields": "id,message"})
    if item["url"] not in check.get("message", ""):
        raise RuntimeError("Comment could not be verified")
    return cid

def main():
    if MODE not in {"dry-run", "test", "publish"}:
        raise RuntimeError("Invalid mode")
    now = datetime.now(timezone.utc)
    items = article_queue(now)
    print(f"Eligible articles with images: {len(items)}")
    if MODE == "dry-run":
        for item in items[:4]:
            asset(item)
            print("DRY RUN:", item["title"])
        authenticate_page()
        recent_posts(now)
        print("Read-only page authentication verified")
        if not items:
            raise RuntimeError("No recent eligible article available for test")
        return
    authenticate_page()
    posts = recent_posts(now)
    allowed, reason = publication_window(datetime.now(timezone.utc), posts)
    print("New publication:", reason)
    count = 0
    for item in items:
        msg = caption(item)
        # Recognize the historical caption as well: an image replacement never republishes a story.
        accepted={normalize(caption(item,i,s)) for i in (False,True) for s in (False,True)}
        title_key = normalize(item["title"])
        ending = normalize("L'articolo completo nel primo commento.")
        def same_story(post):
            message = normalize(post.get("message", ""))
            # A revised summary must not make an already-shared title eligible again.
            first = normalize(post.get("message", "").split("\n\n", 1)[0])
            return message in accepted or (first == title_key and message.endswith(ending))
        matches = [p for p in posts if same_story(p)]
        if len(matches) > 1:
            raise RuntimeError("Duplicate captions on Page; manual review required")
        if matches:
            if not existing_comment(matches[0]["id"], item):
                ensure_comment(matches[0]["id"], item)
                print("Verified recovered first link:", item["title"])
            continue
        if not allowed or count >= LIMIT:
            continue
        try:
            image = asset(item)
        except (ValueError, OSError, requests.RequestException):
            print("Skipped invalid/missing article image:", item["title"])
            continue
        result = graph("POST", PAGE_ID + "/photos",
                       data={"message": msg, "published": "true"},
                       files={"source": ("anteprima.jpg", image, "image/jpeg")})
        post_id = result.get("post_id")
        if not post_id:
            # Never republish automatically when the write's outcome is uncertain.
            raise RuntimeError("Photo response lacks post_id; reconcile Page feed before further writes")
        check = graph("GET", post_id, params={"fields": "id,message,permalink_url"})
        if normalize(check.get("message", "")) != normalize(msg):
            raise RuntimeError("Post verification failed")
        ensure_comment(post_id, item)
        posts.append({"id": post_id, "message": msg})
        count += 1
        print("Verified publication and comment:", item["title"], check.get("permalink_url", ""))
    print(f"New verified posts: {count}")
    if MODE == "test" and allowed and count != 1:
        raise RuntimeError("Test did not verify one new post")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Only known sanitized RuntimeError strings are logged; never print request objects.
        print(str(exc) if isinstance(exc, RuntimeError) else "Facebook workflow failed; check inputs and permissions", file=sys.stderr)
        sys.exit(1)
