"""CLI used by the conversational skill and directly from a terminal."""
import argparse
from collections import Counter
import importlib.util
import json
import os
import re
from pathlib import Path
import sys
from .core import SHEET_ID, iso_date, make_plan, parse_categories, parse_transactions, validate_charge
from .store import Store, data_dir, lock, save_json


def parser():
    p = argparse.ArgumentParser(description="Categorize Amazon charges in Tiller using Jev; preview is read-only.")
    p.add_argument("--data-dir", type=Path)
    p.add_argument("--spreadsheet-id", default=SHEET_ID)
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    commands.add_parser("check-jev")
    configure = commands.add_parser("configure-env")
    configure.add_argument("--file", type=Path, required=True)
    login = commands.add_parser("login")
    login.add_argument("--profile", default="primary")
    auth = commands.add_parser("auth-google")
    auth.add_argument("--client-secret", type=Path, required=True)
    collect = commands.add_parser("collect")
    collect.add_argument("--year", type=int, required=True)
    collect.add_argument("--max-pages", type=int, default=100)
    collect.add_argument("--resume", action="store_true")
    collect.add_argument("--profile", default="primary")
    capture = commands.add_parser("capture")
    capture.add_argument("--url", required=True)
    capture.add_argument("--profile", default="primary")
    imp = commands.add_parser("import-charges")
    imp.add_argument("file", type=Path)
    snapshot = commands.add_parser("snapshot")
    snapshot.add_argument("--output", type=Path)
    preview = commands.add_parser("preview")
    preview.add_argument("--snapshot", type=Path, help="Connector-exported values; otherwise reads live Sheets")
    preview.add_argument("--from", dest="start", type=iso_date)
    preview.add_argument("--through", dest="end", type=iso_date)
    for name in ("apply", "undo", "show"):
        sub = commands.add_parser(name)
        sub.add_argument("run_id")
    rule = commands.add_parser("rule")
    rule.add_argument("--title", required=True)
    rule.add_argument("--category", required=True)
    rule.add_argument("--reason", required=True)
    confirm = commands.add_parser("confirm-item")
    confirm.add_argument("--charge-id", required=True)
    confirm.add_argument("--item-id", required=True)
    confirm.add_argument("--category", required=True)
    confirm.add_argument("--reason", required=True)
    return p


def execute(args, root, store):
    from . import browser
    from .sheets import Sheets, authenticate, apply_run
    browser_root = root
    if hasattr(args, "profile"):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", args.profile):
            raise ValueError("Profile must use 1–40 lowercase letters, numbers, or hyphens")
        if args.profile != "primary":
            browser_root = root / "amazon-accounts" / args.profile
            browser_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.command == "doctor":
        from .jev import api_key
        return {
            "data_dir": str(root), "spreadsheet_id": args.spreadsheet_id,
            "dependencies": {name: importlib.util.find_spec(name) is not None for name in ("typesafe_sdk", "playwright", "googleapiclient", "google_auth_oauthlib", "dotenv")},
            "jev_key_present": bool(api_key(root)), "google_token_present": (root / "google-token.json").exists(),
            "amazon_profile_present": (root / "amazon-browser").exists(),
            "charges": len(store.charges()),
            "note": "Presence checks do not verify credentials or an active Amazon session.",
        }
    if args.command == "configure-env":
        from dotenv import dotenv_values
        path = args.file.expanduser().resolve(strict=True)
        values = dotenv_values(path, interpolate=False)
        if not (values.get("TYPESAFE_API_KEY") or values.get("TYPESAFE_JEV_API_KEY")):
            raise ValueError("File needs TYPESAFE_API_KEY or TYPESAFE_JEV_API_KEY")
        config_path = root / "config.json"
        config = json.loads(config_path.read_text()) if config_path.exists() else {}
        config["env_file"] = str(path)
        save_json(config_path, config)
        return {"status": "Configured env-file reference; no key copied or displayed", "env_file": str(path)}
    if args.command == "check-jev":
        from .jev import Classifier
        classifier = Classifier(store)
        try:
            answer = classifier({"title": "Dry white rice, 5 lb bag", "purpose": "Synthetic test: food for my own household, not a gift or business purchase"}, {"Groceries": "Food for household meals", "Books": "Printed books for personal reading"})
            if answer["category"] != "Groceries":
                raise RuntimeError("Synthetic classification did not produce the expected category")
            return {"status": "Synthetic Jev check passed", "answer": answer}
        finally:
            classifier.close()
    if args.command == "login":
        browser.login(browser_root)
        return {"status": "Amazon session saved locally"}
    if args.command == "auth-google":
        authenticate(root, args.client_secret)
        return {"status": "Google token saved locally"}
    if args.command == "collect":
        if not 1995 <= args.year <= 2100 or not 1 <= args.max_pages <= 1000:
            raise ValueError("Invalid year or page limit")
        return browser.collect(browser_root, args.year, args.max_pages, args.resume)
    if args.command == "capture":
        return browser.capture(browser_root, args.url)
    if args.command == "import-charges":
        bundle = json.loads(args.file.read_text())
        if bundle.get("schema_version") != 1 or not isinstance(bundle.get("charges"), list):
            raise ValueError("Expected schema_version 1 and charges array")
        charges = [validate_charge(c) for c in bundle["charges"]]
        if len({c["id"] for c in charges}) != len(charges):
            raise ValueError("Duplicate charge IDs in import")
        # Validate all records and conflicts before mutating the ledger.
        for c in charges:
            old = store.get("charges", c["id"])
            if old and old != c and c["id"] in store.consumed():
                raise ValueError("Cannot replace evidence used by a write; undo it first")
        with store.db:
            for c in charges:
                store.db.execute("INSERT OR REPLACE INTO charges VALUES (?,?)", (c["id"], json.dumps(c)))
        return {"imported": len(charges), "total_charges": len(store.charges())}
    if args.command == "snapshot":
        snapshot = Sheets(root, args.spreadsheet_id).snapshot()
        path = args.output or root / "snapshot.json"
        save_json(path, snapshot)
        return {"snapshot": str(path)}
    if args.command == "preview":
        from .jev import Classifier
        if args.start and args.end and args.start > args.end:
            raise ValueError("Start date is after end date")
        snapshot = json.loads(args.snapshot.read_text()) if args.snapshot else Sheets(root, args.spreadsheet_id).snapshot()
        if snapshot.get("spreadsheet_id") != args.spreadsheet_id:
            raise ValueError("Snapshot belongs to a different workbook")
        definitions_file = root / "category-definitions.json"
        definitions = json.loads(definitions_file.read_text()) if definitions_file.exists() else {}
        classifier = Classifier(store, definitions)
        try:
            plan = make_plan(parse_transactions(snapshot["transactions"]), store.charges(), parse_categories(snapshot["categories"]), classifier, store.consumed(), args.start, args.end)
        finally:
            classifier.close()
        run = store.new_run(args.spreadsheet_id, plan)
        path = root / "runs" / (run["id"] + ".json")
        save_json(path, run)
        return {"run_id": run["id"], "counts": dict(Counter(e["status"] for e in plan)), "review_reasons": dict(Counter(e["reason"] for e in plan if e["status"] == "review")), "report": str(path)}
    if args.command == "show":
        result = store.get("runs", args.run_id)
        if not result:
            raise ValueError("Run not found")
        return result
    if args.command in ("apply", "undo"):
        return apply_run(store, Sheets(root, args.spreadsheet_id), args.run_id, undo=args.command == "undo")
    if args.command == "rule":
        from .jev import rule_key
        store.put("rules", rule_key({"title": args.title}), {"category": args.category, "reason": args.reason})
        return {"status": "Saved exact-title rule; it applies only while category remains valid"}
    if args.command == "confirm-item":
        from .store import now
        charge = store.get("charges", args.charge_id)
        if not charge:
            raise ValueError("Charge not found")
        if args.charge_id in store.consumed():
            raise ValueError("Charge already used by a write; undo before changing its categorization")
        items = [i for i in charge["items"] if i["id"] == args.item_id]
        if len(items) != 1:
            raise ValueError("Item ID missing or ambiguous")
        items[0]["category_confirmation"] = {"category": args.category, "reason": args.reason, "at": now()}
        store.put("charges", args.charge_id, charge)
        return {"status": "Saved purchase-specific category confirmation; generate a fresh preview"}


def main():
    os.umask(0o077)
    args = parser().parse_args()
    root = args.data_dir.expanduser() if args.data_dir else data_dir()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        with lock(root):
            store = Store(root)
            try:
                result = execute(args, root, store)
                print(json.dumps(result, indent=2, ensure_ascii=False))
            finally:
                store.close()
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        # SDK exceptions can contain request bodies; do not echo financial data or tokens.
        print(f"Error: {type(exc).__name__}. Check authentication/network access. No further actions attempted; rerun to recover journaled writes.", file=sys.stderr)
        return 1
    return 0
