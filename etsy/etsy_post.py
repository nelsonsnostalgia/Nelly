"""NELLY Etsy poster (Dec 8 2026, Diane: "Turn it on for approved items").

Posts Eric-approved NELLY items to the Etsy shop NewToNostalgia, using the
Shopify product as the source (its photos already have measuring photos left
out and the size card last). Also takes Etsy listings down when an item sells
somewhere else, and reports Etsy sales so Shopify can be set to 0.

Read ETSY.md next to this file for the full run steps and rules.

Commands (run with: python3 -I etsy_post.py <command> ...):
  login-url                      print the Etsy sign-in link (saves verifier)
  login-code <redirect-url>      finish sign-in from the localhost URL Etsy sent
  whoami                         check the sign-in works; show shop + profiles
  taxonomy <words...>            find Etsy category ids by words
  find <words...>                look for the item already live on Etsy
  post <item.json>               create, add photos, set SKU, make it live
  state <listing_id>             show a listing's state and quantity
  end <listing_id>               take a listing off sale (inactive)
  sold <hours>                   Etsy sales in the last N hours (sku, listing)

Secrets: ETSY_KEYSTRING and ETSY_SHARED_SECRET come from the environment.
The sign-in (refresh token) is kept in /mnt/project-files/nelly/secrets/
etsy-token.json (private project folder) and replaced each time Etsy gives a
new one. Never print it or put it in chat, git or a listing.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import sys
import time
import urllib.parse
from pathlib import Path

import requests

API = "https://openapi.etsy.com/v3/application"
CONNECT = "https://www.etsy.com/oauth/connect"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
REDIRECT = os.environ.get("ETSY_REDIRECT_URI", "https://localhost/nelly-etsy")
SCOPES = "listings_r listings_w listings_d shops_r transactions_r"
SHOP_ID = os.environ.get("ETSY_SHOP_ID", "63846517")
SECRETS = Path("/mnt/project-files/nelly/secrets")
TOKEN_FILE = SECRETS / "etsy-token.json"
VERIFIER_FILE = SECRETS / "etsy-verifier.txt"

HANDLING_FEE = 1.25          # Diane, Dec 4: add $1.25 to the Etsy price
BANNED = ("amber", "ivory", "faux")   # Diane, Nov 25: never in a listing
SWAPS = [(r"\bfaux\b", "imitation"), (r"\bivory\b", "off-white"),
         (r"\bamber\b", "golden brown")]
VINTAGE_LAST_YEAR = 2006     # Etsy vintage = at least 20 years old (2026)


class EtsyError(RuntimeError):
    pass


def keystring() -> str:
    k = os.environ.get("ETSY_KEYSTRING", "")
    if not k:
        raise EtsyError("ETSY_KEYSTRING is not set in this environment.")
    return k


def api_key_header() -> dict:
    s = os.environ.get("ETSY_SHARED_SECRET", "")
    return {"x-api-key": f"{keystring()}:{s}" if s else keystring()}


# ---------------- sign-in ----------------

def login_url() -> str:
    SECRETS.mkdir(parents=True, exist_ok=True)
    v = secrets.token_urlsafe(48)
    VERIFIER_FILE.write_text(v)
    os.chmod(VERIFIER_FILE, 0o600)
    ch = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    q = {"response_type": "code", "client_id": keystring(), "redirect_uri": REDIRECT,
         "scope": SCOPES, "state": "nelly", "code_challenge": ch,
         "code_challenge_method": "S256"}
    return CONNECT + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)


def save_token(body: dict) -> None:
    SECRETS.mkdir(parents=True, exist_ok=True)
    data = {"refresh_token": body["refresh_token"],
            "access_token": body.get("access_token", ""),
            "access_expires": time.time() + int(body.get("expires_in", 0)),
            "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    tmp = TOKEN_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.chmod(tmp, 0o600)
    tmp.replace(TOKEN_FILE)


def login_code(redirect_url: str, verifier: str | None = None) -> None:
    q = urllib.parse.parse_qs(urllib.parse.urlparse(redirect_url).query)
    if "code" not in q:
        raise EtsyError("That link has no sign-in code in it: " + ", ".join(q))
    v = verifier or VERIFIER_FILE.read_text().strip()
    r = requests.post(TOKEN_URL, data={
        "grant_type": "authorization_code", "client_id": keystring(),
        "redirect_uri": REDIRECT, "code": q["code"][0], "code_verifier": v}, timeout=30)
    if r.status_code != 200:
        raise EtsyError(f"Etsy sign-in failed: {r.status_code} {r.text[:300]}")
    save_token(r.json())


def access_token() -> str:
    if not TOKEN_FILE.exists():
        raise EtsyError("NEEDS_SIGN_IN: no Etsy sign-in saved. Diane must sign in again.")
    t = json.loads(TOKEN_FILE.read_text())
    if t.get("access_token") and t.get("access_expires", 0) > time.time() + 120:
        return t["access_token"]
    r = requests.post(TOKEN_URL, data={"grant_type": "refresh_token",
                                       "client_id": keystring(),
                                       "refresh_token": t["refresh_token"]}, timeout=30)
    if r.status_code != 200:
        raise EtsyError(f"NEEDS_SIGN_IN: Etsy refused the saved sign-in "
                        f"({r.status_code} {r.text[:200]}). Diane must sign in again.")
    save_token(r.json())
    return r.json()["access_token"]


# ---------------- API ----------------

def call(method: str, path: str, *, auth: bool = True, **kw):
    headers = api_key_header()
    if auth:
        headers["Authorization"] = "Bearer " + access_token()
    for attempt in range(4):
        r = requests.request(method, API + path, headers=headers, timeout=90, **kw)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 * (attempt + 1))
            continue
        break
    if r.status_code not in (200, 201, 204):
        raise EtsyError(f"{method} {path} -> {r.status_code}: {r.text[:600]}")
    return r.json() if r.content else {}


def clean_words(text: str) -> str:
    for pat, new in SWAPS:
        text = re.sub(pat, lambda m: (new[0].upper() + new[1:]) if m.group(0)[:1].isupper() else new,
                      text, flags=re.I)
    return text


def check_words(*texts: str) -> None:
    hits = sorted({w for t in texts for w in BANNED if re.search(w, t or "", re.I)})
    if hits:
        raise EtsyError("Banned word(s) still in listing: " + ", ".join(hits))


def clean_title(title: str) -> str:
    t = re.sub(r"\s+", " ", clean_words(title)).strip()
    for ch in "%:&":           # Etsy: only one of each
        i = t.find(ch)
        if i != -1:
            t = t[:i + 1] + t[i + 1:].replace(ch, " ")
    t = re.sub(r"[^\w\s\-\.,'\"/()%:&!#+]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > 140:
        t = t[:140].rsplit(" ", 1)[0]
    return t


def clean_tags(tags: list[str]) -> list[str]:
    out: list[str] = []
    for tag in tags:
        t = re.sub(r"[^A-Za-z0-9 \-']", " ", clean_words(tag))
        t = re.sub(r"\s+", " ", t).strip()
        if len(t) > 20:
            t = t[:21].rsplit(" ", 1)[0].strip() or t[:20]
        if t and t.lower() not in {x.lower() for x in out}:
            out.append(t)
        if len(out) == 13:
            break
    return out


def html_to_text(html: str) -> str:
    t = re.sub(r"(?i)<br\s*/?>", "\n", html or "")
    t = re.sub(r"(?i)</p>|</li>|</div>|</h\d>", "\n\n", t)
    t = re.sub(r"(?i)<li[^>]*>", "• ", t)
    t = re.sub(r"<[^>]+>", "", t)
    for a, b in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"),
                 ("&quot;", '"'), ("&#39;", "'")):
        t = t.replace(a, b)
    t = re.sub(r"[ \t]+\n", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def when_made(year: int) -> str:
    if year > VINTAGE_LAST_YEAR:
        raise EtsyError(f"NOT_VINTAGE: year {year} is under 20 years old. "
                        "Etsy only allows vintage (20+ years) or handmade.")
    if year >= 2000:
        return "2000_2006"
    if year < 1700:
        return "before_1700"
    if year < 1800:
        return "1700s"
    if year < 1900:
        return "1800s"
    return f"{(year // 10) * 10}s"


def find_live(words: list[str]) -> list[dict]:
    """Active Etsy listings whose title has these words (dup check)."""
    q = " ".join(words)
    data = call("GET", f"/shops/{SHOP_ID}/listings/active",
                params={"keywords": q, "limit": 25}, auth=False)
    out = []
    for l in data.get("results", []):
        out.append({"listing_id": l["listing_id"], "title": l["title"],
                    "state": l.get("state"), "url": l.get("url", "").split("?")[0]})
    return out


def post(item: dict) -> dict:
    """item keys: title, description (plain text) or descriptionHtml, price
    (Shopify price; $1.25 is added here), qty, sku, images (urls in order, no
    measuring photos, size card last), year, taxonomy_id, packed_oz,
    box_in [L, W, H], tags (optional), shipping_profile_id (optional),
    activate (default true)."""
    year = int(item["year"])
    title = clean_title(item["title"])
    desc = item.get("description") or html_to_text(item.get("descriptionHtml", ""))
    desc = clean_words(desc)
    tags = clean_tags(item.get("tags") or [])
    check_words(title, desc, ",".join(tags))
    if not item.get("images"):
        raise EtsyError("No photos.")
    price = round(float(item["price"]) + HANDLING_FEE, 2)
    L, W, H = [max(1, round(float(x), 1)) for x in item["box_in"]]
    body = {
        "quantity": max(int(item.get("qty") or 1), 1),
        "title": title, "description": desc, "price": price,
        "who_made": "someone_else", "when_made": when_made(year),
        "is_supply": "false",
        "taxonomy_id": int(item["taxonomy_id"]), "type": "physical",
        "should_auto_renew": "true",
        "shipping_profile_id": int(item.get("shipping_profile_id") or
                                   os.environ.get("ETSY_SHIPPING_PROFILE_ID", "295869565620")),
        "readiness_state_id": int(os.environ.get("ETSY_READINESS_STATE_ID", "1452335676064")),
        "item_weight": round(float(item["packed_oz"]), 1), "item_weight_unit": "oz",
        "item_length": L, "item_width": W, "item_height": H,
        "item_dimensions_unit": "in",
    }
    if tags:
        body["tags"] = ",".join(tags)
    listing = call("POST", f"/shops/{SHOP_ID}/listings", data=body)
    lid = listing["listing_id"]
    result = {"listing_id": lid, "price": price, "photos": 0, "errors": []}
    for rank, url in enumerate(item["images"][:20], start=1):
        try:
            img = requests.get(url, timeout=60)
            img.raise_for_status()
            call("POST", f"/shops/{SHOP_ID}/listings/{lid}/images",
                 files={"image": (f"{lid}-{rank}.jpg", img.content)}, data={"rank": rank})
            result["photos"] += 1
        except Exception as e:  # keep going; report it
            result["errors"].append(f"photo {rank}: {e}"[:200])
    if item.get("sku"):
        set_sku(lid, item["sku"])
    if result["photos"] == 0:
        result["state"] = "draft"
        result["errors"].append("No photo uploaded, left as draft.")
        return result
    if item.get("activate", True):
        call("PATCH", f"/shops/{SHOP_ID}/listings/{lid}", data={"state": "active"})
    l = call("GET", f"/listings/{lid}")
    result.update(state=l.get("state"), url=f"https://www.etsy.com/listing/{lid}")
    return result


def set_sku(lid: int, sku: str) -> None:
    inv = call("GET", f"/listings/{lid}/inventory")
    products = []
    for p in inv["products"]:
        products.append({"sku": sku, "property_values": p.get("property_values", []),
                         "offerings": [{"price": o["price"]["amount"] / o["price"]["divisor"],
                                        "quantity": o["quantity"],
                                        "is_enabled": o["is_enabled"],
                                        "readiness_state_id": o.get("readiness_state_id")}
                                       for o in p["offerings"]]})
    call("PUT", f"/listings/{lid}/inventory", json={"products": products})


def state(lid: int) -> dict:
    l = call("GET", f"/listings/{lid}")
    return {"listing_id": lid, "state": l.get("state"), "quantity": l.get("quantity"),
            "title": l.get("title")}


def end(lid: int) -> dict:
    s = state(lid)
    if s["state"] in ("active",):
        call("PATCH", f"/shops/{SHOP_ID}/listings/{lid}", data={"state": "inactive"})
    s2 = state(lid)
    s2["confirmed_off_sale"] = s2["state"] != "active"
    return s2


def sold(hours: float) -> list[dict]:
    since = int(time.time() - hours * 3600)
    data = call("GET", f"/shops/{SHOP_ID}/receipts",
                params={"min_created": since, "limit": 100})
    out = []
    for rc in data.get("results", []):
        if (rc.get("status") or "").lower() == "canceled":
            continue
        for t in rc.get("transactions", []):
            out.append({"receipt_id": rc["receipt_id"], "listing_id": t.get("listing_id"),
                        "sku": t.get("sku"), "title": t.get("title"),
                        "quantity": t.get("quantity"), "paid": rc.get("is_paid"),
                        "created": rc.get("created_timestamp")})
    return out


def taxonomy(words: list[str]) -> list[dict]:
    data = call("GET", "/seller-taxonomy/nodes", auth=False)
    hits = []

    def walk(nodes, path):
        for n in nodes:
            p = path + [n["name"]]
            text = " > ".join(p).lower()
            score = sum(1 for w in words if w.lower() in text)
            if score:
                hits.append((score, -len(p), n["id"], " > ".join(p)))
            walk(n.get("children") or [], p)
    walk(data.get("results", []), [])
    hits.sort(reverse=True)
    return [{"id": h[2], "path": h[3]} for h in hits[:30]]


def main(argv: list[str]) -> None:
    if not argv:
        print(__doc__)
        return
    cmd, args = argv[0], argv[1:]
    try:
        if cmd == "login-url":
            print(login_url())
        elif cmd == "login-code":
            login_code(args[0], args[1] if len(args) > 1 else None)
            print("Etsy sign-in saved.")
        elif cmd == "whoami":
            me = call("GET", "/users/me")
            shop = call("GET", f"/shops/{SHOP_ID}", auth=False)
            prof = call("GET", f"/shops/{SHOP_ID}/shipping-profiles")
            print(json.dumps({"user_shop_id": me.get("shop_id"),
                              "shop": shop.get("shop_name"),
                              "active": shop.get("listing_active_count"),
                              "profiles": [{"id": p["shipping_profile_id"], "title": p["title"],
                                            "type": p.get("profile_type")}
                                           for p in prof.get("results", [])]}, indent=1))
        elif cmd == "taxonomy":
            print(json.dumps(taxonomy(args), indent=1))
        elif cmd == "find":
            print(json.dumps(find_live(args), indent=1))
        elif cmd == "post":
            print(json.dumps(post(json.loads(Path(args[0]).read_text())), indent=1))
        elif cmd == "state":
            print(json.dumps(state(int(args[0]))))
        elif cmd == "end":
            print(json.dumps(end(int(args[0]))))
        elif cmd == "sold":
            print(json.dumps(sold(float(args[0] if args else 24)), indent=1))
        else:
            print("Unknown command. Run with no command for help.")
            sys.exit(2)
    except EtsyError as e:
        print("ERROR:", e)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
