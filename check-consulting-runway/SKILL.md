---
name: check-consulting-runway
description: Check and update Bryan Dunn's consulting income-replacement Google Sheet, including annual scenario targets, cash runway, ahead/behind deal deadlines, booked revenue, half-time gig cadence, and the monthly HELOC paydown plan. Use for prompts such as "consulting runway check-in," "am I ahead or behind," "how many gigs do I need," "update my booked revenue," "I booked another engagement," "when do I need the next gig," or /check-consulting-runway from mobile, Codex CLI, Claude Code, or the Mac app.
---

# Check Consulting Runway

Use the live Google Sheet as the source of truth and return a compact, mobile-friendly status report.

## Workbook

- Spreadsheet ID: `1-FpuKS00c4DKApzc3zBffKZQqm_5NurZLxO6g57idw0`
- URL: `https://docs.google.com/spreadsheets/d/1-FpuKS00c4DKApzc3zBffKZQqm_5NurZLxO6g57idw0/edit`
- Treat the separate Tiller workbook as read-only.
- Owner: `mrbryandunn@gmail.com`. In Claude Code, use the `google-workspace` MCP with `user_google_email="mrbryandunn@gmail.com"`; other clients use their Google Sheets connector signed in to that account.
- If the spreadsheet is unavailable, ask the user to connect the mrbryandunn@gmail.com Google account. Do not substitute another workbook (older MarkovLabs copies are obsolete).

## Standard Check-In

1. Use the Google Sheets connector and read spreadsheet metadata first.
2. Confirm the visible tabs `Summary`, `Inputs`, `Runway & Pacing`, and `Checks & Sources`.
3. Read these bounded ranges:
   - `Checks & Sources!A1:B21`
   - `Summary!A11:I17`
   - `Summary!A48:H70`
   - `Inputs!A64:D89`
   - `Runway & Pacing!A26:N31`
   - `Runway & Pacing!A35:L52`
   - `Runway Dashboard!A46:H52` (if the pipeline closes)
   - `Pipeline!A5:L12` and `Pipeline!L18:M33` (deals and cash-runs-out dates)
4. Trust live formulas. Recalculate independently only to diagnose an error.
5. If model status is `FAIL`, lead with the failed checks and stop treating the outputs as reliable.

## Mobile-Friendly Output

Lead with one sentence stating whether the user is ahead or behind and name the tightest scenario.

Then provide:

- booked consulting revenue and next engagement status;
- the closest next-engagement deadline and days ahead or behind;
- a compact scenario list containing annual target, average half-time gigs per quarter, next deadline, and current status;
- HELOC monthly principal target, 12-month reduction, remaining principal after 12 months, and estimated payoff date;
- one concrete action, such as the date by which another engagement should start.

Avoid wide tables on mobile. Use one short bullet per scenario unless the user asks for detail.

## Interpretation Rules

- Positive schedule days mean time remains before the planning deadline. Negative days mean the schedule is behind.
- Distinguish the first-gig variance from the next-engagement status. The first gig can have started late while the next milestone is still ahead.
- `Revenue booked` means gross signed contract value, not cash collected.
- Derive half-time engagement value from the live rate, hours, and duration in `Inputs`; do not hard-code $104,000.
- The monthly HELOC principal target is an after-tax cash requirement included in every annual scenario and runway burn.
- The HELOC payoff date is a principal-only estimate unless the workbook explicitly models interest.

## Updating the Model

Only write when the user explicitly supplies a change.

- New or changed deals: edit the `Pipeline` tab (rows 6–12). Set status to Signed when a deal signs; `Inputs!B81` (booked revenue) is a formula that sums Signed/Collected rows, so never type into it. Set status to Collected once the cash is in the bank and the cash snapshot is refreshed.
- Next engagement start date: update `Inputs!B82`.
- Monthly HELOC principal target: update `Inputs!B66`.
- Reliable liquid cash snapshot: update `Inputs!B64` only when the user provides a new balance or explicitly authorizes a refresh from Tiller.

If the user says a new contract is worth an amount, clarify whether it replaces the total or should be added unless the wording is unambiguous. Never write to the Tiller source workbook.

After any write:

1. Re-read the edited input.
2. Re-read `Checks & Sources!A1:B21` and require `PASS`.
3. Re-read `Summary!A11:I17`, `Summary!A54:E70`, and `Runway & Pacing!A47:L52`.
4. Report the updated tightest deadline and scenario cadence.

## Useful Invocations

- “Use $check-consulting-runway for a quick status.”
- “Run /check-consulting-runway for a quick status.”
- “I signed another $80k engagement starting October 1. Update my consulting runway.”
- “Tell me how many half-time gigs I need per quarter.”
