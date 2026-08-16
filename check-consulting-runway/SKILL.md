---
name: check-consulting-runway
description: Check and update Bryan Dunn's consulting income-replacement Google Sheet, including annual scenario targets, cash runway, ahead/behind deal deadlines, booked revenue, half-time gig cadence, and the monthly HELOC paydown plan. Use for prompts such as "consulting runway check-in," "am I ahead or behind," "how many gigs do I need," "update my booked revenue," "I booked another engagement," "when do I need the next gig," or /check-consulting-runway from mobile, Codex CLI, Claude Code, or the Mac app.
---

# Check Consulting Runway

Use the live Google Sheet as the source of truth and return a compact, mobile-friendly status report.

## Workbook

- Spreadsheet ID: `12EkqA1ikL5-o8-zCQC2idphVnBE55F23mFgE1_YF1DQ`
- URL: `https://docs.google.com/spreadsheets/d/12EkqA1ikL5-o8-zCQC2idphVnBE55F23mFgE1_YF1DQ/edit`
- Treat the separate Tiller workbook as read-only.
- If the spreadsheet is unavailable, ask the user to connect or switch to the personal Google account that owns it. Do not substitute another workbook.

## Source-of-Truth Boundary

Treat Finances v2/Tiller as the only source of truth for household spending, savings goals, and debt-payment amounts.

- Never create a consulting-only line item for a household expense, repair, subscription, debt payment, savings contribution, or similar cash need that belongs in Finances v2.
- The consulting workbook may contain a sourced snapshot, classification, or scenario treatment of a Tiller category, but it must not introduce an independent amount.
- If the user mentions a new or changed household cash need, verify the live Tiller category first and refresh the consulting model from it. If it is not in Tiller, ask the user to add it there; do not add it directly to the consulting workbook.
- Before changing household assumptions, search for both the Tiller category and any existing consulting input that could duplicate it. Remove or avoid the duplicate.
- When a Tiller category is shown as a separate consulting goal, such as college savings or debt paydown, exclude it from base bills and derive the goal from the same Tiller amount. Document that treatment.
- Consulting-specific assumptions may remain in the consulting workbook: booked revenue, engagement timing, rates, taxes, business operating costs, collection assumptions, and compensation or retirement comparisons.
- Never write to the Tiller source workbook.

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

## Dashboard Wording Contract

Preserve these exact user-approved labels on `Runway Dashboard`:

- `A8`: `My earnings breakdown`
- `C7`: `What I have earned`

Do not restore earlier wording such as `What has counted so far` or `What counts toward my pace`. When refreshing or rebuilding the dashboard, preserve the live user-authored wording unless the user explicitly requests another change.

## Interpretation Rules

- Positive schedule days mean time remains before the planning deadline. Negative days mean the schedule is behind.
- Distinguish the first-gig variance from the next-engagement status. The first gig can have started late while the next milestone is still ahead.
- `Revenue booked` means gross signed contract value, not cash collected.
- Derive half-time engagement value from the live rate, hours, and duration in `Inputs`; do not hard-code $104,000.
- The monthly HELOC principal target is an after-tax cash requirement included in every annual scenario and runway burn. Its amount must reconcile to the Tiller `Debt Paydown` category rather than being independently modeled.
- The HELOC payoff date is a principal-only estimate unless the workbook explicitly models interest.

## Updating the Model

Only write when the user explicitly supplies a change.

- Total signed consulting revenue: update `Inputs!B81`.
- Next engagement start date: update `Inputs!B82`.
- Reliable liquid cash snapshot: update `Inputs!B64` only when the user provides a new balance or explicitly authorizes a refresh from Tiller.
- Household expenses, savings goals, and debt payments: verify or refresh from Finances v2; do not enter an independent amount in the consulting workbook.
- Monthly HELOC principal target: update `Inputs!B66` only as a sourced mirror of the live Tiller `Debt Paydown` amount.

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
