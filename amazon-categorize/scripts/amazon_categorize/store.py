"""Private local ledger, cached decisions, and write-ahead journal."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import uuid


def now():
    return datetime.now(timezone.utc).isoformat()


def data_dir():
    path = Path(os.environ.get("AMAZON_CATEGORIZE_DATA", "~/.local/share/amazon-categorize")).expanduser()
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)
    return path


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w") as file:
        os.chmod(temporary, 0o600)
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")
    temporary.replace(path)


@contextmanager
def lock(path):
    with (Path(path) / "workflow.lock").open("a") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another amazon-categorize command is running") from None
        try:
            yield
        finally:
            fcntl.flock(file, fcntl.LOCK_UN)


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.path / "ledger.sqlite3")
        os.chmod(self.path / "ledger.sqlite3", 0o600)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS charges(id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS operations(
                run_id TEXT, tx_id TEXT, charge_id TEXT, state TEXT, body TEXT,
                PRIMARY KEY(run_id, tx_id));
            CREATE TABLE IF NOT EXISTS rules(key TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, body TEXT NOT NULL);
        """)

    def close(self):
        self.db.close()

    def put(self, table, key, body):
        if table not in ("charges", "runs", "rules", "cache"):
            raise ValueError("Unknown ledger table")
        column = "key" if table in ("rules", "cache") else "id"
        with self.db:
            self.db.execute(f"INSERT OR REPLACE INTO {table} ({column},body) VALUES (?,?)", (key, json.dumps(body)))

    def get(self, table, key):
        if table not in ("charges", "runs", "rules", "cache"):
            raise ValueError("Unknown ledger table")
        column = "key" if table in ("rules", "cache") else "id"
        row = self.db.execute(f"SELECT body FROM {table} WHERE {column}=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def charges(self):
        return [json.loads(r[0]) for r in self.db.execute("SELECT body FROM charges ORDER BY id")]

    def new_run(self, sheet_id, plan):
        run = {"id": uuid.uuid4().hex[:16], "created_at": now(), "spreadsheet_id": sheet_id, "plan": plan}
        self.put("runs", run["id"], run)
        return run

    def journal(self, run_id, tx_id, charge_id, state, body):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO operations VALUES (?,?,?,?,?)", (run_id, tx_id, charge_id, state, json.dumps(body)))

    def operations(self, run_id=None):
        sql = "SELECT run_id,tx_id,charge_id,state,body FROM operations"
        params = ()
        if run_id:
            sql += " WHERE run_id=?"
            params = (run_id,)
        return [{"run_id": r[0], "tx_id": r[1], "charge_id": r[2], "state": r[3], "body": json.loads(r[4])} for r in self.db.execute(sql, params)]

    def consumed(self):
        return {op["charge_id"]: op["tx_id"] for op in self.operations() if op["state"] != "undone"}
