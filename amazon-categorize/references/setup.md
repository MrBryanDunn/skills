# Setup and credentials

Canonical source: `~/git/personal/personal-skills/amazon-categorize`.
Global links: `~/.codex/skills/amazon-categorize` and `~/.claude/skills/amazon-categorize`.

From the skill directory:

```sh
scripts/setup.sh
scripts/run.sh doctor
```

Python 3.10+ is required. Setup creates an isolated venv, installs pinned direct dependencies, and installs Playwright Chromium. The private data directory is `~/.local/share/amazon-categorize` (override with `AMAZON_CATEGORIZE_DATA`). Browser state, Google tokens, SQLite, receipt captures, and reports stay there, outside git. Direct Python calls also accept `--data-dir` before the command.

## TypeSafe Jev

Obtain API access from https://console.typesafe.ai/. Set `TYPESAFE_API_KEY` in the environment used to invoke the program, or create a **generic password** in macOS Keychain Access with service/name `amazon-categorize.typesafe`. The program reads that exact Keychain service; it never enumerates other secrets. Restarted GUI apps may not inherit shell environment variables, so Keychain is preferable for the Codex Mac app. Do not paste keys into chat, skill files, command arguments, or checked-in `.env` files.

`doctor` checks presence, not validity. Live classification uses the official `typesafe-sdk`, explicit official API base URL, a pinned `jev-1.13.0` model, a 30-second timeout, and at most two retries. Only item title, explicit purpose, and category definitions are sent—no bank accounts, order IDs, browser cookies, addresses, or entire workbook.

An existing `.env` can be referenced without copying its key:

```sh
scripts/run.sh configure-env --file /absolute/path/to/.env
scripts/run.sh check-jev
```

Both `TYPESAFE_API_KEY` and `TYPESAFE_JEV_API_KEY` are accepted. Only those values are read; the file is parsed as data, never executed as shell code. A private `config.json` stores the file path. The default fallback is the private data directory's `.env`; `AMAZON_CATEGORIZE_ENV_FILE` overrides it. Keep the file mode 0600 and excluded from git. `check-jev` classifies a synthetic bag of rice, with no real purchase data. Decisions are cached, so a repeated check may use the cache.

## Google Sheets

The standalone writer uses its own OAuth token; a connected ChatGPT/Codex Google Drive account does not automatically grant the Python process credentials.

1. In a Google Cloud project, enable the Google Sheets API and configure OAuth consent.
2. Create an OAuth client of type **Desktop app**. Save the downloaded client JSON outside the repository.
3. Run:

```sh
scripts/run.sh auth-google --client-secret /absolute/path/to/client-secret.json
```

Complete the browser consent flow with the account that can edit Finances v2. The token is saved with mode 0600; it requests the Sheets scope. No Drive scope is required. Reference: https://developers.google.com/workspace/sheets/api/quickstart/python.

### Connected Sheets preview without local OAuth

An agent with a Google Sheets connector can prepare a local snapshot without setting up OAuth yet:

1. Read metadata and exact tab bounds.
2. Read the header and bounded row chunks of `Transactions`, retaining the original row positions and padding omitted trailing rows within each chunk. Include all rows to detect duplicate candidate charges, even if previewing one month. Read `Categories`' Category/Group/Type fields.
3. Save raw value arrays in this shape outside the repository:

```json
{
  "spreadsheet_id": "1pMjt8P1MtUWdB3Pdi7jLfCTBlO_aEk3W9Hg5o_B6n3I",
  "transactions": [["Date", "Description", "Category", "Amount", "Account", "Account #", "Transaction ID", "Full Description", "Categorized Date"]],
  "categories": [["Category", "Group", "Type"]]
}
```

Use `preview --snapshot /absolute/path/to/snapshot.json`. Formatted USD amounts and dates or raw numeric values/Sheets serial dates are supported. Snapshot previews cannot apply without live OAuth; the live writer always re-reads the real sheet. The empty arrays above illustrate headers, not a usable dataset. Do not bypass the journal by manually applying a preview through connector writes.

## Amazon

Run `scripts/run.sh login` from an interactive terminal. The user signs in and completes MFA/CAPTCHA in the separate Chromium profile, then presses Enter in that terminal. The collector does not read the normal Chrome profile or handle passwords itself. Run `collect --year YYYY` afterward. Amazon may ask for a fresh login later.

If another Amazon account uses the same bank card, preserve both sessions with a named profile: `login --profile household`, then `collect --profile household --year YYYY` or `capture --profile household --url URL`. The primary session remains under the default path; named sessions and their captures live under `amazon-accounts/NAME/` in the private data directory. Import their verified charges into the same shared ledger so matching detects competing charges across accounts. Do not claim full card coverage from one Amazon account alone.

## Test

```sh
~/.local/share/amazon-categorize/venv/bin/python -m pip install pytest
~/.local/share/amazon-categorize/venv/bin/python -m pytest tests -q
```

Tests use synthetic finances and a mocked official Jev transport. They do not log into Amazon, call live Jev, or write the real workbook.
