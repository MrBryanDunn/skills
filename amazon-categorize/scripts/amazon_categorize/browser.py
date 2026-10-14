"""Read Amazon pages in a dedicated persistent browser profile.

Extraction of charge/item relationships is agent-assisted: preserve visible source
evidence instead of silently guessing relationships from volatile Amazon markup.
"""
from datetime import datetime, timezone
from pathlib import Path
import re
from urllib.parse import urlparse, parse_qs
from .store import save_json

ORDERS = "https://www.amazon.com/your-orders/orders"
PAYMENTS = "https://www.amazon.com/cpe/yourpayments/transactions"


def amazon_url(url):
    p = urlparse(url)
    if p.scheme != "https" or p.hostname not in ("www.amazon.com", "amazon.com"):
        raise ValueError("Browser collector only reads https://www.amazon.com URLs")
    return url


def ensure_signed_in(page):
    if "/ap/signin" in page.url or page.locator('input[type="password"], #captchacharacters').count():
        raise RuntimeError("Amazon needs sign-in/MFA or CAPTCHA. Run login and complete it in the browser.")
    body = page.locator("body").inner_text()
    if re.search(r"enter the characters you see|sorry, we just need to make sure you're not a robot", body, re.I):
        raise RuntimeError("Amazon verification needed. Complete it yourself using login.")
    return body


def read_page(page):
    text = ensure_signed_in(page)
    links = page.locator("a[href]").evaluate_all("els => els.map(e => ({text: e.innerText, url: e.href}))")
    return {"url": page.url, "captured_at": datetime.now(timezone.utc).isoformat(), "text": text, "links": links}


def order_links(snapshot):
    result = {}
    for link in snapshot["links"]:
        p = urlparse(link["url"])
        if p.hostname not in ("www.amazon.com", "amazon.com") or "order-details" not in p.path:
            continue
        order_id = parse_qs(p.query).get("orderID", parse_qs(p.query).get("orderId", [""]))[0]
        if re.fullmatch(r"\d{3}-\d{7}-\d{7}", order_id):
            result[order_id] = amazon_url(link["url"])
    return result


def launch(playwright, root):
    return playwright.chromium.launch_persistent_context(str(root / "amazon-browser"), headless=False, viewport={"width": 1280, "height": 900})


def login(root):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        context = launch(p, root)
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(ORDERS)
            input("Sign into Amazon in this browser, finish MFA, and open Your Orders. Press Enter here when ready: ")
            # Sign-in may finish in another tab (e.g. passkey or user navigation).
            # Reload orders using the shared cookies before checking the old page.
            page.goto(ORDERS, wait_until="domcontentloaded")
            ensure_signed_in(page)
            if not order_links(read_page(page)) and not re.search(r"Your Orders|you have not placed any orders", page.locator("body").inner_text(), re.I):
                raise RuntimeError("Could not verify the Your Orders page")
        finally:
            context.close()


def capture(root, url):
    from playwright.sync_api import sync_playwright
    amazon_url(url)
    target = root / "captures" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f.json")
    with sync_playwright() as p:
        context = launch(p, root)
        try:
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded")
            save_json(target, read_page(page))
        finally:
            context.close()
    return {"capture": str(target), "status": "captured; charge extraction still required"}


def collect(root, year, max_pages=100, resume=False):
    """Checkpoint each order/page. Completion refers only to the standard orders listing."""
    from playwright.sync_api import sync_playwright
    import json
    folder = root / "captures" / str(year)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    manifest_file = folder / "manifest.json"
    manifest = json.loads(manifest_file.read_text()) if resume and manifest_file.exists() else {
        "year": year, "scope": "standard Amazon.com orders listing; digital/subscription/payment coverage separate",
        "next_url": ORDERS + f"?timeFilter=year-{year}", "pages": [], "orders": {}, "listing_complete": False,
    }
    if manifest["listing_complete"]:
        return manifest
    with sync_playwright() as p:
        context = launch(p, root)
        try:
            listing = context.new_page()
            detail = context.new_page()
            for _ in range(max_pages):
                listing.goto(amazon_url(manifest["next_url"]), wait_until="domcontentloaded")
                snapshot = read_page(listing)
                links = order_links(snapshot)
                if not links and not re.search(r"you have not placed any orders|0 orders", snapshot["text"], re.I):
                    raise RuntimeError("Order layout unrecognized; no order-detail links found. Use browser-assisted capture.")
                page_path = folder / f"listing-{len(manifest['pages']) + 1}.json"
                save_json(page_path, snapshot)
                # Only commit page progress after every detail succeeds.
                for order_id, url in links.items():
                    if resume and order_id in manifest["orders"]:
                        continue
                    detail.goto(url, wait_until="domcontentloaded")
                    detail_path = folder / f"order-{order_id}.json"
                    save_json(detail_path, read_page(detail))
                    manifest["orders"][order_id] = str(detail_path)
                    save_json(manifest_file, manifest)
                manifest["pages"].append({"url": listing.url, "capture": str(page_path)})
                next_links = listing.locator("li.a-last:not(.a-disabled) a")
                if next_links.count() == 1:
                    next_url = next_links.first.evaluate("e => e.href")
                    if next_url in {row["url"] for row in manifest["pages"]}:
                        raise RuntimeError("Pagination repeated a page; coverage remains incomplete")
                    manifest["next_url"] = amazon_url(next_url)
                elif listing.locator("li.a-last.a-disabled").count() or re.search(r"0 orders", snapshot["text"], re.I):
                    manifest["listing_complete"] = True
                    manifest["next_url"] = None
                else:
                    manifest["status"] = "Pagination end not verified; inspect last capture"
                    save_json(manifest_file, manifest)
                    break
                save_json(manifest_file, manifest)
                if manifest["listing_complete"]:
                    break
        finally:
            context.close()
    return manifest
