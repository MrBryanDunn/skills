# Apply, recovery, and undo

`preview` is read-only with respect to Google and Amazon. It stores a plan in SQLite and exports a private JSON report. The SQLite run is the apply source; editing the JSON report does not change the approved plan. Change rules/evidence and generate a new preview instead.

`apply RUN_ID` operates only on ready entries. For each:

1. Resolve the unique live Transaction ID, refresh column headers, category names, and values.
2. Check the preview fingerprint, blank category, unchanged receipt evidence, and prior charge assignments.
3. Persist the before/after values in a write-ahead journal.
4. Create temporary row metadata, read the anchored row back, and check identity/values again.
5. Update only Category and Categorized Date through a metadata data filter (null leaves every other cell alone).
6. Delete temporary metadata, re-read the transaction, and mark the operation applied only after verification.

Timestamps are native Sheets date/time numbers in the workbook's timezone, preserving the cell's existing format. The current workbook is USD; other currencies are rejected at charge import. Google Sheets has no atomic conditional value update: avoid concurrent manual edits/sorts or other categorization jobs during apply/undo. The metadata anchor handles row insertions; rechecks and readback catch conflicts but cannot provide a distributed transaction against arbitrary simultaneous writers.

If any check fails, the command stops. Previous successful rows remain journaled; it does not claim that the whole run was atomic. To recover an interrupted run, rerun the same command and run ID. If the desired values already landed, it records completion without writing again; if an unrelated change occurred, it stops for review. Do not blindly clear the ledger or retry a whole run with altered evidence.

`undo RUN_ID` restores the original category/timestamp only when current values still match the recorded after-image. Already-undone rows are skipped; subsequent user edits cause a conflict. The total amount never changes. After undo, make a new preview to categorize again; rerunning the old applied run does not reapply undone changes.

Commands acquire a local exclusive lock, preventing overlapping scheduled/interactive processes using the same data directory. Do not run separate copies against the same workbook with different ledgers. A hard process termination may leave temporary developer metadata; it does not contain secrets or change cell values. Recovery can proceed with a fresh anchor; remove orphan `amazon-categorize-*` metadata only after checking no run is active.

This initial release uses an agent to normalize captured Amazon evidence. It is ready for conversational use once credentials and the live Amazon layout are verified. Do not enable unattended scheduling until that extraction step has been validated and automated for the account's actual page layouts.
