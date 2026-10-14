"""Pure reconciliation rules. All monetary arithmetic uses integer cents."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
import hashlib
import json
import re

SHEET_ID = "1pMjt8P1MtUWdB3Pdi7jLfCTBlO_aEk3W9Hg5o_B6n3I"
REVIEW = "__review__"
MIN_CONFIDENCE = 0.90  # Initial conservative gate; calibrate on reviewed purchases.
DATE_WINDOW = 7


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def cents(value):
    text = str(value).strip().replace("$", "").replace(",", "")
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    number = Decimal(text) * 100
    if not number.is_finite() or number != number.to_integral_value():
        raise ValueError(f"Invalid monetary amount: {value!r}")
    return int(number)


def iso_date(value):
    if isinstance(value, (int, float)):
        return (date(1899, 12, 30) + timedelta(days=int(value))).isoformat()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%B %d, %Y"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Unsupported date: {value!r}")


def last4(value):
    digits = re.sub(r"\D", "", str(value))
    return digits[-4:] if len(digits) >= 4 else ""


def is_amazon(tx):
    # Never match on Account: the Amazon-branded card has other merchants.
    return bool(re.search(r"\b(?:amazon|amzn)\b", tx["description"] + " " + tx["full_description"], re.I))


def parse_transactions(values):
    required = {"Date", "Description", "Category", "Amount", "Account", "Account #", "Transaction ID", "Full Description", "Categorized Date"}
    if not values or not required <= set(values[0]):
        raise ValueError("Transactions headers are missing required columns")
    headers = values[0]
    rows = []
    for row_number, raw in enumerate(values[1:], 2):
        v = dict(zip(headers, list(raw) + [""] * len(headers)))
        missing_id = not v.get("Transaction ID")
        if missing_id and not any(v.get(k) for k in ("Date", "Description", "Amount")):
            continue
        rows.append({
            "id": str(v["Transaction ID"]) if not missing_id else f"missing-id-row-{row_number}", "row": row_number,
            "missing_id": missing_id,
            "date": iso_date(v["Date"]), "description": str(v["Description"]),
            "category": str(v["Category"]), "amount": cents(v["Amount"]),
            "account": str(v["Account"]), "last4": last4(v["Account #"]),
            "full_description": str(v["Full Description"]),
            "categorized_date": v["Categorized Date"], "currency": "USD",
        })
    counts = Counter(t["id"] for t in rows)
    # Split/duplicated IDs are never safe write targets.
    for tx in rows:
        tx["duplicate_id"] = counts[tx["id"]] > 1
    return rows


def parse_categories(values):
    if not values or not {"Category", "Group", "Type"} <= set(values[0]):
        raise ValueError("Categories headers are missing")
    result = {}
    for raw in values[1:]:
        v = dict(zip(values[0], raw))
        if v.get("Category") and v.get("Type") == "Expense":
            result[str(v["Category"])] = str(v.get("Group", ""))
    if not result or len(result) >= 255:
        raise ValueError("Expected 1–254 expense categories")
    return result


def fingerprint(tx):
    return digest({k: tx[k] for k in ("id", "date", "description", "full_description", "amount", "account", "last4", "category", "categorized_date", "currency")})


def validate_charge(c):
    required = {"id", "order_ids", "date", "amount_cents", "currency", "last4", "source_url", "items", "adjustment_cents", "complete", "evidence"}
    if not required <= c.keys():
        raise ValueError(f"Charge missing fields: {sorted(required - c.keys())}")
    if not isinstance(c["id"], str) or not c["id"].strip() or not isinstance(c["order_ids"], list) or not c["order_ids"]:
        raise ValueError("Charge and order identifiers are required")
    if not isinstance(c["date"], str) or iso_date(c["date"]) != c["date"]:
        raise ValueError("Charge date must use YYYY-MM-DD")
    if c["currency"] != "USD" or not re.fullmatch(r"\d{4}", c["last4"]):
        raise ValueError("Only USD charges with payment last-four evidence are supported")
    from urllib.parse import urlparse
    url = urlparse(c["source_url"])
    if url.scheme != "https" or url.hostname not in ("www.amazon.com", "amazon.com"):
        raise ValueError("Charge evidence must link to Amazon.com")
    if type(c["amount_cents"]) is not int or not c["amount_cents"] or type(c["adjustment_cents"]) is not int:
        raise ValueError("Charge amount must be nonzero integer cents")
    if type(c["complete"]) is not bool or not isinstance(c["evidence"], str) or not c["evidence"].strip():
        raise ValueError("Charge needs a completeness flag and evidence description")
    if not c["items"]:
        raise ValueError("Charge has no items")
    ids = set()
    for item in c["items"]:
        if not {"id", "title", "subtotal_cents"} <= item.keys():
            raise ValueError("Item needs id, title, subtotal_cents")
        if item["id"] in ids or not item["title"].strip():
            raise ValueError("Duplicate item ID or empty title")
        ids.add(item["id"])
        if type(item["subtotal_cents"]) is not int or item["subtotal_cents"] <= 0:
            raise ValueError("Item line subtotal must be positive integer cents, including quantity")
    # Gift-card or reward-funded portions must not be disguised as adjustments.
    # Unsupported mixed tenders remain incomplete for review.
    if c["complete"] and sum(i["subtotal_cents"] for i in c["items"]) + c["adjustment_cents"] != abs(c["amount_cents"]):
        raise ValueError("Items plus tax/shipping/discount adjustment do not reconcile to charge")
    return c


def allocate(c):
    """Proportionally allocate receipt-level tax/shipping/discounts; preserve cents."""
    weights = [i["subtotal_cents"] for i in c["items"]]
    total = abs(c["amount_cents"])
    denom = sum(weights)
    allocations = [total * w // denom for w in weights]
    ranks = sorted(range(len(weights)), key=lambda n: (-(total * weights[n] % denom), n))
    for n in ranks[:total - sum(allocations)]:
        allocations[n] += 1
    return allocations


def candidate(tx, charge):
    delta = (date.fromisoformat(tx["date"]) - date.fromisoformat(charge["date"])).days
    return (tx["amount"] == charge["amount_cents"] and tx["currency"] == charge["currency"]
            and bool(tx["last4"]) and tx["last4"] == charge["last4"] and -1 <= delta <= DATE_WINDOW)


def make_plan(transactions, charges, categories, classify, consumed=None, start=None, end=None):
    """A one-to-one charge match is required in both directions, even for categorized rows."""
    consumed = consumed or {}
    all_amazon = [t for t in transactions if is_amazon(t)]
    matches = {t["id"]: [c for c in charges if candidate(t, c)] for t in all_amazon}
    reverse = Counter(c["id"] for cs in matches.values() for c in cs)
    output = []
    for tx in all_amazon:
        if tx["category"] or (start and tx["date"] < start) or (end and tx["date"] > end):
            continue
        entry = {"transaction": tx, "before_hash": fingerprint(tx), "status": "review"}
        output.append(entry)
        cs = matches[tx["id"]]
        if tx.get("missing_id") or tx["duplicate_id"]:
            entry["reason"] = "Missing or duplicate transaction ID"
            continue
        if len(cs) != 1:
            entry["reason"] = "No matching charge" if not cs else "Multiple matching charges"
            continue
        c = cs[0]
        entry.update(charge_id=c["id"], charge_hash=digest(c), source_url=c["source_url"], order_ids=c["order_ids"])
        if reverse[c["id"]] != 1 or (c["id"] in consumed and consumed[c["id"]] != tx["id"]):
            entry["reason"] = "Charge matches or was assigned to another transaction"
            continue
        if not c["complete"]:
            entry["reason"] = "Charge-level item evidence is incomplete"
            continue
        totals = defaultdict(int)
        decisions = []
        for item, amount in zip(c["items"], allocate(c)):
            decision = classify(item, categories)
            decisions.append({"title": item["title"], "allocated_cents": amount, **decision})
            category = decision.get("category")
            if category not in categories or decision.get("confidence", 0) < MIN_CONFIDENCE:
                continue
            totals[category] += amount
        entry["items"] = decisions
        entry["category_totals"] = dict(totals)
        if sum(totals.values()) != abs(c["amount_cents"]):
            entry["reason"] = "An item needs category review"
            continue
        ranked = sorted(totals, key=lambda key: (-totals[key], key))
        if len(ranked) > 1 and totals[ranked[0]] == totals[ranked[1]]:
            entry["reason"] = "Categories tie for largest spending share"
            continue
        entry.update(status="ready", category=ranked[0], reason="Unique charge match; largest category by spending")
    return output
