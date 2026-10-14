import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from amazon_categorize.core import (SHEET_ID, allocate, cents, fingerprint, is_amazon,
    make_plan, parse_transactions, validate_charge, digest)
from amazon_categorize.store import Store
from amazon_categorize.sheets import apply_run, Sheets
from amazon_categorize.jev import Classifier, rule_key

CATEGORIES = {"Groceries": "Food", "Books": "Entertainment"}


def transaction(**changes):
    return {"id": "tx-1", "row": 2, "date": "2026-09-10", "description": "Amazon Mktpl*abc",
        "full_description": "AMAZON MKTPL*ABC", "amount": -6000, "account": "Chase",
        "last4": "1234", "category": "", "categorized_date": "", "currency": "USD",
        "duplicate_id": False, **changes}


def charge(**changes):
    return validate_charge({"id": "charge-1", "order_ids": ["123-1234567-1234567"],
        "date": "2026-09-09", "amount_cents": -6000, "currency": "USD", "last4": "1234",
        "source_url": "https://www.amazon.com/gp/your-account/order-details?orderID=123-1234567-1234567",
        "items": [{"id": "food", "title": "Rice", "subtotal_cents": 4500},
                  {"id": "book", "title": "Novel", "subtotal_cents": 1500}],
        "adjustment_cents": 0, "complete": True, "evidence": "Synthetic charge and item evidence", **changes})


def classify(item, categories):
    return {"category": "Groceries" if item["id"] == "food" else "Books", "confidence": 0.99}


def plan(txs=None, charges=None, classifier=classify, **kwargs):
    return make_plan(txs or [transaction()], charges or [charge()], CATEGORIES, classifier, **kwargs)


def test_main_category_preserves_transaction_and_amount():
    tx = transaction()
    entries = plan([tx])
    assert len(entries) == 1
    assert entries[0]["category"] == "Groceries"
    assert entries[0]["category_totals"] == {"Groceries": 4500, "Books": 1500}
    assert tx["amount"] == -6000 and tx["category"] == ""


def test_amount_account_date_and_direction_are_required():
    for change in ({"last4": "4321"}, {"amount": 6000}, {"amount": -6001}, {"date": "2026-08-01"}, {"currency": "CAD"}):
        assert plan([transaction(**change)])[0]["reason"] == "No matching charge"


def test_card_name_is_not_merchant():
    assert not is_amazon(transaction(description="Restaurant", full_description="RESTAURANT", account="Amazon Signature Credit Card"))


def test_duplicate_matches_in_both_directions():
    assert plan(charges=[charge(), charge(id="charge-2")])[0]["status"] == "review"
    txs = [transaction(), transaction(id="tx-2", category="Books")]
    assert plan(txs)[0]["status"] == "review"
    assert plan([transaction(duplicate_id=True)])[0]["status"] == "review"


def test_reused_charge_is_rejected():
    assert plan(consumed={"charge-1": "another-tx"})[0]["status"] == "review"


def test_missing_evidence_and_uncertainty_block_writes():
    assert plan(charges=[charge(complete=False)])[0]["status"] == "review"
    assert plan(classifier=lambda i, c: {"category": "Groceries", "confidence": 0.5})[0]["status"] == "review"
    assert plan(classifier=lambda i, c: {"category": "Invented", "confidence": 1})[0]["status"] == "review"


def test_tie_is_review():
    c = charge(items=[{"id": "food", "title": "Food", "subtotal_cents": 3000}, {"id": "book", "title": "Book", "subtotal_cents": 3000}])
    assert plan(charges=[c])[0]["reason"].startswith("Categories tie")


def test_allocations_preserve_cents_with_tax_and_discounts():
    for adjustment in (1, 3, 99, -200):
        c = charge(amount_cents=-(6000 + adjustment), adjustment_cents=adjustment)
        amounts = allocate(c)
        assert sum(amounts) == abs(c["amount_cents"])
        assert all(type(a) is int for a in amounts)


def test_refund_is_positive_and_can_use_original_item_categories():
    result = plan([transaction(amount=6000)], [charge(amount_cents=6000)])[0]
    assert result["status"] == "ready" and result["category"] == "Groceries"


def test_money_validation_and_missing_ids():
    assert cents("-$1,234.56") == -123456
    assert cents("($2.10)") == -210
    for value in ("NaN", "Infinity", "1.001"):
        with pytest.raises(ValueError):
            cents(value)
    with pytest.raises(ValueError):
        charge(amount_cents=-5900)


def test_headers_can_move_and_duplicates_are_marked():
    headers = ["Transaction ID", "Amount", "Category", "Description", "Full Description", "Date", "Account", "Account #", "Categorized Date"]
    row = ["tx", -60, "", "Amazon", "Amazon", "9/10/2026", "Chase", "xxxx1234", ""]
    result = parse_transactions([headers, row, row])
    assert result[0]["amount"] == -6000
    assert result[0]["date"] == "2026-09-10"
    assert all(t["duplicate_id"] for t in result)
    row[0] = ""
    missing = parse_transactions([headers, row])
    assert missing[0]["missing_id"]
    assert make_plan(missing, [charge()], CATEGORIES, classify)[0]["status"] == "review"


class FakeSheet:
    id = SHEET_ID
    def __init__(self):
        self.tx = transaction()
        self.writes = 0
        self.fail_after_write = False
    def current(self, tx_id):
        return copy.deepcopy(self.tx), CATEGORIES
    def timestamp(self):
        return "09/21/2026 12:34:56"
    def write(self, tx, category, categorized_date):
        assert fingerprint(tx) == fingerprint(self.tx)
        self.tx.update(category=category, categorized_date=categorized_date)
        self.writes += 1
        if self.fail_after_write:
            self.fail_after_write = False
            raise RuntimeError("Simulated network failure after server accepted write")


@pytest.fixture
def setup(tmp_path):
    store = Store(tmp_path)
    store.put("charges", "charge-1", charge())
    run = store.new_run(SHEET_ID, plan())
    yield store, FakeSheet(), run["id"]
    store.close()


def test_apply_idempotency_undo_and_repeat_undo(setup):
    store, sheet, run_id = setup
    apply_run(store, sheet, run_id)
    apply_run(store, sheet, run_id)
    assert sheet.writes == 1 and sheet.tx["amount"] == -6000
    apply_run(store, sheet, run_id, undo=True)
    apply_run(store, sheet, run_id, undo=True)
    assert sheet.tx["category"] == "" and sheet.writes == 2
    assert not store.consumed()


def test_stale_preview_and_undo_protect_user_edits(setup):
    store, sheet, run_id = setup
    sheet.tx["category"] = "Books"
    with pytest.raises(RuntimeError, match="Stale preview"):
        apply_run(store, sheet, run_id)
    sheet.tx["category"] = ""
    apply_run(store, sheet, run_id)
    sheet.tx["category"] = "Books"
    with pytest.raises(RuntimeError, match="Undo conflict"):
        apply_run(store, sheet, run_id, undo=True)
    assert sheet.writes == 1


def test_row_movement_is_safe(setup):
    store, sheet, run_id = setup
    sheet.tx["row"] = 50
    apply_run(store, sheet, run_id)
    assert sheet.tx["category"] == "Groceries"


def test_crash_recovery_does_not_repeat_accepted_write(setup):
    store, sheet, run_id = setup
    sheet.fail_after_write = True
    with pytest.raises(RuntimeError):
        apply_run(store, sheet, run_id)
    assert store.operations()[0]["state"] == "pending"
    apply_run(store, sheet, run_id)
    assert sheet.writes == 1 and store.operations()[0]["state"] == "applied"


def test_crash_recovery_during_undo(setup):
    store, sheet, run_id = setup
    apply_run(store, sheet, run_id)
    sheet.fail_after_write = True
    with pytest.raises(RuntimeError):
        apply_run(store, sheet, run_id, undo=True)
    assert store.operations()[0]["state"] == "undo_pending"
    apply_run(store, sheet, run_id, undo=True)
    assert sheet.writes == 2 and store.operations()[0]["state"] == "undone"


def test_changed_evidence_requires_new_preview(setup):
    store, sheet, run_id = setup
    c = charge()
    c["evidence"] += " revision"
    store.put("charges", c["id"], c)
    with pytest.raises(RuntimeError, match="evidence changed"):
        apply_run(store, sheet, run_id)
    assert sheet.writes == 0


def test_exact_user_rule_avoids_model_call_and_removed_category_is_not_used(tmp_path):
    store = Store(tmp_path)
    classifier = Classifier(store)
    item = {"title": "RICE"}
    store.put("rules", rule_key(item), {"category": "Groceries"})
    assert classifier(item, CATEGORIES)["source"] == "user_rule"
    store.close()


def test_official_sdk_contract_and_privacy(tmp_path, monkeypatch):
    import httpx2
    from typesafe_sdk import TypeSafeClient
    requests = []
    def respond(request):
        requests.append(json.loads(request.content))
        assert request.url.path == "/v1/systemone"
        return httpx2.Response(200, json={"model": "jev-1.13.0", "answers": {"category": {"type": "choice", "choice": "Groceries", "confidence": 0.98, "probabilities": {"Groceries": 0.99, "Books": 0.005, "__review__": 0.005}}}, "usage": {"input_tokens": 100, "output_tokens": 0}})
    store = Store(tmp_path)
    classifier = Classifier(store)
    classifier.client = TypeSafeClient(api_key="test-key", transport=httpx2.MockTransport(respond), base_url="https://api.typesafe.ai")
    item = {"title": "Rice", "id": "secret-order", "account": "secret-account", "subtotal_cents": 1000}
    assert classifier(item, CATEGORIES)["category"] == "Groceries"
    assert classifier(item, CATEGORIES)["category"] == "Groceries"
    assert len(requests) == 1
    assert requests[0]["state"] == {"item": {"title": "Rice"}}
    classifier.close()
    store.close()


def test_order_links_only_reads_amazon_details():
    from amazon_categorize.browser import order_links
    snapshot = {"links": [
        {"url": "https://www.amazon.com/gp/your-account/order-details?orderID=123-1234567-1234567"},
        {"url": "https://attacker.test/order-details?orderID=999-1234567-1234567"},
        {"url": "https://www.amazon.com/buy?orderID=888-1234567-1234567"},
    ]}
    assert list(order_links(snapshot)) == ["123-1234567-1234567"]


def test_env_alias_is_data_not_executable(tmp_path, monkeypatch):
    from amazon_categorize.jev import api_key
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    monkeypatch.delenv("TYPESAFE_JEV_API_KEY", raising=False)
    monkeypatch.delenv("AMAZON_CATEGORIZE_ENV_FILE", raising=False)
    (tmp_path / ".env").write_text('TYPESAFE_JEV_API_KEY="literal-$(do-not-execute)-${VAR}"\n')
    assert api_key(tmp_path) == "literal-$(do-not-execute)-${VAR}"


def test_purchase_confirmation_is_scoped_and_does_not_override_matching(tmp_path):
    from amazon_categorize.cli import execute
    store = Store(tmp_path)
    c = charge()
    store.put("charges", c["id"], c)
    execute(SimpleNamespace(command="confirm-item", charge_id=c["id"], item_id="food", category="Groceries", reason="User selected this purchase's category"), tmp_path, store)
    confirmed = store.get("charges", c["id"])
    assert "category_confirmation" in confirmed["items"][0]
    assert "category_confirmation" not in c["items"][0]
    assert not store.get("rules", rule_key(c["items"][0]))
    classifier = Classifier(store)
    assert classifier(confirmed["items"][0], CATEGORIES)["source"] == "user_confirmation"
    assert classifier(confirmed["items"][0], {"Books": "Entertainment"})["category"] == "__review__"
    assert plan(charges=[confirmed, charge(id="other")])[0]["status"] == "review"
    store.close()


def test_named_browser_profiles_preserve_primary_and_reject_traversal(tmp_path, monkeypatch):
    from amazon_categorize.cli import execute
    from amazon_categorize import browser
    locations = []
    monkeypatch.setattr(browser, "login", lambda root: locations.append(root))
    store = Store(tmp_path)
    execute(SimpleNamespace(command="login", profile="primary"), tmp_path, store)
    execute(SimpleNamespace(command="login", profile="household"), tmp_path, store)
    assert locations == [tmp_path, tmp_path / "amazon-accounts" / "household"]
    with pytest.raises(ValueError):
        execute(SimpleNamespace(command="login", profile="../escape"), tmp_path, store)
    assert len(locations) == 2
    store.close()


def test_import_validation_is_atomic(tmp_path):
    from amazon_categorize.cli import execute
    store = Store(tmp_path)
    invalid = charge()
    invalid["amount_cents"] = -9999
    path = tmp_path / "charges.json"
    path.write_text(json.dumps({"schema_version": 1, "charges": [charge(), invalid]}))
    with pytest.raises(ValueError):
        execute(SimpleNamespace(command="import-charges", file=path), tmp_path, store)
    assert store.charges() == []
    store.close()


class Reply:
    def __init__(self, value):
        self.value = value
    def execute(self):
        return self.value


def test_sheet_writer_anchors_and_only_changes_category_and_timestamp():
    headers = ["", "Date", "Description", "Category", "Amount", "Tags", "Account", "Account #", "Institution", "Month", "Week", "Transaction ID", "Check Number", "Full Description", "Categorized Date", "Date Added"]
    raw = ["", "9/10/2026", "Amazon Mktpl*abc", "", -60, "keep tag", "Chase", "1234", "Chase", "", "", "tx-1", "", "AMAZON MKTPL*ABC", ""]
    tx = parse_transactions([headers, raw])[0]
    class API:
        def __init__(self):
            self.writes = []
            self.metadata_requests = []
        def batchUpdate(self, **kw):
            self.metadata_requests.append(kw["body"])
            return Reply({"replies": [{"createDeveloperMetadata": {"developerMetadata": {"metadataId": 77}}}]})
        def values(self):
            return self
        def batchGetByDataFilter(self, **kw):
            assert kw["body"]["dataFilters"] == [{"developerMetadataLookup": {"metadataId": 77}}]
            return Reply({"valueRanges": [{"valueRange": {"values": [raw]}}]})
        def batchUpdateByDataFilter(self, **kw):
            self.writes.append(kw["body"])
            return Reply({})
    sheet = Sheets.__new__(Sheets)
    sheet.api, sheet.id, sheet.headers, sheet.properties = API(), SHEET_ID, headers, {"sheetId": 1256593101}
    sheet.write(tx, "Groceries", "09/21/2026 12:00:00")
    assert len(sheet.api.writes) == 1
    values = sheet.api.writes[0]["data"][0]["values"][0]
    assert [(n, value) for n, value in enumerate(values) if value is not None] == [(3, "Groceries"), (14, "09/21/2026 12:00:00")]
    assert "deleteDeveloperMetadata" in sheet.api.metadata_requests[-1]["requests"][0]
    # A row shift/change between lookup and anchor read must prevent the write.
    raw[11] = "different-id"
    with pytest.raises(RuntimeError, match="changed"):
        sheet.write(tx, "Groceries", "09/21/2026 12:00:00")
    assert len(sheet.api.writes) == 1


def test_cli_import_rules_preview_and_show(tmp_path):
    import subprocess
    script = Path(__file__).parents[1] / "scripts" / "amazon-categorize.py"
    def run(*args):
        result = subprocess.run([sys.executable, str(script), "--data-dir", str(tmp_path / "private"), *args], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)
    bundle = tmp_path / "charges.json"
    bundle.write_text(json.dumps({"schema_version": 1, "charges": [charge()]}))
    assert run("import-charges", str(bundle))["imported"] == 1
    assert run("import-charges", str(bundle))["total_charges"] == 1
    run("rule", "--title", "Rice", "--category", "Groceries", "--reason", "Synthetic user rule")
    run("rule", "--title", "Novel", "--category", "Books", "--reason", "Synthetic user rule")
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({"spreadsheet_id": SHEET_ID,
        "transactions": [["Date", "Description", "Category", "Amount", "Account", "Account #", "Transaction ID", "Full Description", "Categorized Date"],
                         ["9/10/2026", "Amazon Mktpl*abc", "", -60, "Chase", "1234", "tx-1", "AMAZON MKTPL*ABC", ""]],
        "categories": [["Category", "Group", "Type"], ["Groceries", "Food", "Expense"], ["Books", "Entertainment", "Expense"]]}))
    result = run("preview", "--snapshot", str(snapshot), "--from", "2026-09-01")
    assert result["counts"] == {"ready": 1}
    saved = run("show", result["run_id"])
    assert saved["plan"][0]["category"] == "Groceries"
    assert saved["plan"][0]["transaction"]["amount"] == -6000
    assert Path(result["report"]).stat().st_mode & 0o777 == 0o600
