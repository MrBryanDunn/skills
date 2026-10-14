"""Bounded Sheets reads; guarded category-only writes and recoverable undo."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from .core import SHEET_ID, fingerprint, parse_categories, parse_transactions, digest
from .store import save_json

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def authenticate(root, client_secret):
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
    creds = flow.run_local_server(port=0, authorization_prompt_message="Complete Google authorization in the opened browser.")
    import json
    save_json(root / "google-token.json", json.loads(creds.to_json()))


def column(number):
    result = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(65 + remainder) + result
    return result


class Sheets:
    def __init__(self, root, spreadsheet_id=SHEET_ID):
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        import json
        token = Path(root) / "google-token.json"
        if not token.exists():
            raise RuntimeError("Google authorization needed: run auth-google --client-secret PATH")
        creds = Credentials.from_authorized_user_file(token, SCOPES)
        if not creds.valid:
            if not creds.refresh_token:
                raise RuntimeError("Google token expired; rerun auth-google")
            creds.refresh(Request())
            save_json(token, json.loads(creds.to_json()))
        self.api = build("sheets", "v4", credentials=creds, cache_discovery=False).spreadsheets()
        self.id = spreadsheet_id

    def metadata(self):
        return self.api.get(spreadsheetId=self.id, fields="spreadsheetId,properties(timeZone),sheets(properties)").execute()

    def read_values(self, name, properties):
        grid = properties["gridProperties"]
        width = min(grid["columnCount"], 100)
        head = self.api.values().get(spreadsheetId=self.id, range=f"'{name}'!A1:{column(width)}1").execute().get("values", [[]])[0]
        if not head:
            raise ValueError(f"{name} has no headers")
        width = len(head)
        rows = [head]
        for start in range(2, grid["rowCount"] + 1, 2000):
            end = min(start + 1999, grid["rowCount"])
            page = self.api.values().get(spreadsheetId=self.id, range=f"'{name}'!A{start}:{column(width)}{end}", valueRenderOption="UNFORMATTED_VALUE").execute().get("values", [])
            rows.extend(page + [[]] * (end - start + 1 - len(page)))
        return rows

    def snapshot(self):
        meta = self.metadata()
        tabs = {s["properties"]["title"]: s["properties"] for s in meta["sheets"]}
        if not {"Transactions", "Categories"} <= tabs.keys():
            raise ValueError("Workbook is missing Transactions or Categories")
        self.properties = tabs["Transactions"]
        self.timezone = meta["properties"]["timeZone"]
        values = self.read_values("Transactions", tabs["Transactions"])
        self.headers = values[0]
        return {"spreadsheet_id": self.id, "transactions": values, "categories": self.read_values("Categories", tabs["Categories"])}

    def current(self, tx_id):
        # Refresh identity and headers every time; Tiller inserts rows at the top.
        meta = self.metadata()
        tabs = {s["properties"]["title"]: s["properties"] for s in meta["sheets"]}
        self.properties = tabs["Transactions"]
        self.timezone = meta["properties"]["timeZone"]
        grid = self.properties["gridProperties"]
        self.headers = self.api.values().get(spreadsheetId=self.id, range=f"'Transactions'!A1:{column(grid['columnCount'])}1").execute()["values"][0]
        id_col = column(self.headers.index("Transaction ID") + 1)
        ids = self.api.values().get(spreadsheetId=self.id, range=f"'Transactions'!{id_col}2:{id_col}{grid['rowCount']}").execute().get("values", [])
        row_numbers = [n for n, row in enumerate(ids, 2) if row and str(row[0]) == tx_id]
        if len(row_numbers) != 1:
            raise RuntimeError("Transaction ID disappeared or is duplicated")
        row_number = row_numbers[0]
        raw = self.api.values().get(spreadsheetId=self.id, range=f"'Transactions'!A{row_number}:{column(len(self.headers))}{row_number}", valueRenderOption="UNFORMATTED_VALUE").execute().get("values", [])
        txs = parse_transactions([self.headers] + raw)
        if len(txs) != 1 or txs[0]["id"] != tx_id:
            raise RuntimeError("Transactions moved during lookup; retry")
        txs[0]["row"] = row_number
        return txs[0], parse_categories(self.read_values("Categories", tabs["Categories"]))

    def write(self, tx, category, categorized_date):
        # Anchor to the row before the write so inserts cannot redirect the update.
        # Recheck the anchored row before mutation. Sheets has no value compare-and-swap.
        import uuid
        key = "amazon-categorize-" + uuid.uuid4().hex
        response = self.api.batchUpdate(spreadsheetId=self.id, body={"requests": [{"createDeveloperMetadata": {"developerMetadata": {
            "metadataKey": key, "metadataValue": tx["id"], "visibility": "DOCUMENT",
            "location": {"dimensionRange": {"sheetId": self.properties["sheetId"], "dimension": "ROWS", "startIndex": tx["row"] - 1, "endIndex": tx["row"]}},
        }}}]}).execute()
        metadata_id = response["replies"][0]["createDeveloperMetadata"]["developerMetadata"]["metadataId"]
        lookup = {"developerMetadataLookup": {"metadataId": metadata_id}}
        try:
            found = self.api.values().batchGetByDataFilter(spreadsheetId=self.id, body={"dataFilters": [lookup], "valueRenderOption": "UNFORMATTED_VALUE"}).execute()
            groups = found.get("valueRanges", [])
            if len(groups) != 1:
                raise RuntimeError("Anchored transaction missing")
            raw = groups[0]["valueRange"]["values"]
            parsed = parse_transactions([self.headers] + raw)
            if len(parsed) != 1 or fingerprint(parsed[0]) != fingerprint(tx):
                raise RuntimeError("Transaction changed while preparing write")
            values = [None] * len(self.headers)
            values[self.headers.index("Category")] = category
            values[self.headers.index("Categorized Date")] = categorized_date
            # null skips a cell; empty string explicitly clears it on undo.
            self.api.values().batchUpdateByDataFilter(spreadsheetId=self.id, body={"valueInputOption": "RAW", "data": [{"dataFilter": lookup, "majorDimension": "ROWS", "values": [values]}]}).execute()
        finally:
            self.api.batchUpdate(spreadsheetId=self.id, body={"requests": [{"deleteDeveloperMetadata": {"dataFilter": lookup}}]}).execute()

    def timestamp(self):
        local = datetime.now(ZoneInfo(self.timezone)).replace(tzinfo=None, microsecond=0)
        return (local - datetime(1899, 12, 30)).total_seconds() / 86400


def apply_run(store, sheet, run_id, undo=False):
    run = store.get("runs", run_id)
    if not run or run["spreadsheet_id"] != sheet.id:
        raise ValueError("Run not found or belongs to a different spreadsheet")
    ops = {op["tx_id"]: op for op in store.operations(run_id)}
    results = []
    for entry in run["plan"]:
        if entry["status"] != "ready":
            continue
        tx_id = entry["transaction"]["id"]
        op = ops.get(tx_id)
        if undo and not op:
            continue
        if op and op["state"] == "undone":
            results.append({"id": tx_id, "status": "already_undone"})
            continue
        current, categories = sheet.current(tx_id)
        if undo:
            body = op["body"]
            if fingerprint(current) == fingerprint(body["before"]):
                store.journal(run_id, tx_id, entry["charge_id"], "undone", body)
                results.append({"id": tx_id, "status": "undone"})
                continue
            if fingerprint(current) != fingerprint(body["after"]):
                raise RuntimeError(f"Undo conflict for {tx_id}: transaction changed")
            if body["before"]["category"] and body["before"]["category"] not in categories:
                raise RuntimeError("Original category was removed from the workbook")
            store.journal(run_id, tx_id, entry["charge_id"], "undo_pending", body)
            target = body["before"]
        else:
            if op:
                body = op["body"]
                if op["state"] == "undo_pending":
                    raise RuntimeError("Interrupted undo; finish undo before applying")
                if fingerprint(current) == fingerprint(body["after"]):
                    store.journal(run_id, tx_id, entry["charge_id"], "applied", body)
                    results.append({"id": tx_id, "status": "already_applied"})
                    continue
                if op["state"] == "applied":
                    raise RuntimeError("Previously applied transaction changed; preview again")
            if fingerprint(current) != entry["before_hash"] or current["category"]:
                raise RuntimeError(f"Stale preview for {tx_id}; transaction changed")
            if entry["category"] not in categories:
                raise RuntimeError("Proposed category no longer exists")
            if digest(store.get("charges", entry["charge_id"])) != entry["charge_hash"]:
                raise RuntimeError("Charge evidence changed; preview again")
            if entry["charge_id"] in store.consumed() and store.consumed()[entry["charge_id"]] != tx_id:
                raise RuntimeError("Charge already used by another transaction")
            # Do not change the desired timestamp when recovering an interrupted write.
            target = op["body"]["after"] if op else {**current, "category": entry["category"], "categorized_date": sheet.timestamp()}
            body = {"before": current, "after": target}
            store.journal(run_id, tx_id, entry["charge_id"], "pending", body)
        sheet.write(current, target["category"], target["categorized_date"])
        actual, _ = sheet.current(tx_id)
        if fingerprint(actual) != fingerprint(target):
            raise RuntimeError("Write verification failed; journal retained for recovery")
        status = "undone" if undo else "applied"
        store.journal(run_id, tx_id, entry["charge_id"], status, body)
        results.append({"id": tx_id, "status": status})
    return results
