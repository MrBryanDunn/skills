---
name: job-app
description: Fill repetitive fields in ATS job applications using local profile data and a Q&A voice bank. Drafts free-text answers for review, never auto-submits, records every application locally. Supports Greenhouse, Lever, Ashby natively with generic fallback for other ATSs. Triggers on "apply to this", "fill this application", /job-app, ATS URLs in the active tab, or phrases like "apply to this job".
---

# Job Application Skill

Fill job application forms in the user's active Chrome tab using local profile data. Draft free-text answers in the user's voice for review. **Never submit.** Record every application locally.

## Arguments

- Empty or `apply` — main application flow (default)
- `finalize` — after the user has clicked submit manually, capture screenshot and write the application record
- `setup` — one-time profile fill interview (if `profile.public.yml` phone is empty, or `profile.private.yml` has empty SSN/DOB/address)

## Prerequisites (check every run)

1. **Chrome is open with an ATS application form in the active tab.** Use `mcp__claude-in-chrome__tabs_context_mcp` to verify. If no ATS tab, stop and tell user.
2. **`profile.public.yml` and `qa-bank.yml` exist** at `/Users/bryandunn/git/personal/career/resume/`. If missing, stop and instruct user to create them (or run `setup`).
3. **`profile.private.yml` is gitignored.** Run from repo root:
   ```bash
   cd /Users/bryandunn/git/personal/career
   git check-ignore resume/profile.private.yml resume/applications/
   ```
   If either path is NOT reported as ignored, STOP immediately. Show the user the output and tell them to check `.gitignore`. Do not proceed.
4. **Setup values filled.** If `profile.public.yml` has `phone: ""` or `profile.private.yml` has empty required fields (ssn_last4, dob, home_address), switch to setup flow.

## Main flow

### Step 1: Detect ATS vendor

Use `mcp__claude-in-chrome__tabs_context_mcp` to get active tab URL. Match URL against known patterns:

- `boards.greenhouse.io` or `job-boards.greenhouse.io` → **greenhouse**
- `jobs.lever.co` → **lever**
- `jobs.ashbyhq.com` or `ashbyhq.com` → **ashby**
- `myworkdayjobs.com` → **workday** (v2, not in MVP — tell user "Workday support is coming in v2, use generic mode?" and wait)
- `icims.com` → **icims** (v2 — same)
- Otherwise → **generic**

For confirmation or disambiguation, read the full prompt at `qa-prompts/detect-ats.md` and use `mcp__claude-in-chrome__get_page_text` to inspect DOM signatures.

### Step 2: Load the corresponding ATS reference

Read the matching reference file from `references/` — `ats-greenhouse.md`, `ats-lever.md`, `ats-ashby.md`, or `ats-generic.md`. Each file describes the field selectors, DOM quirks, and fill strategy for that ATS.

### Step 3: Scan the page for fields

Use `mcp__claude-in-chrome__find` with queries drawn from the ATS reference file to locate form elements on the current page. Collect labels, input types, current values, and whether the field is required.

### Step 4: Classify each field

For each field found, classify into one of:

- `profile-direct` — direct mapping to profile key (e.g., "First Name" → `identity.first_name`)
- `profile-derived` — derivable from profile or resume (e.g., "Years at current company" → computed from `identity.headline` + resume date)
- `qa-bank` — matches a known question pattern in `qa-bank.yml`
- `unknown` — no confident match

For classification logic and edge cases, read the full prompt at `qa-prompts/classify-field.md`.

### Step 5: Report tally and confirm

Show the user:
```
Found 47 fields on this Greenhouse application.
- 34 profile-direct / profile-derived (will auto-fill)
- 8 qa-bank (I'll draft each for your review)
- 5 unknown (will ask you about each)

Proceed? (yes / scope down / cancel)
```

Wait for confirmation before any fills.

### Step 6: Fill deterministic fields

For each `profile-direct` and `profile-derived` field:
- Read value from `profile.public.yml` or `profile.private.yml` (only read private.yml AFTER re-confirming gitignore status from prerequisite 3).
- Fill using `mcp__claude-in-chrome__form_input` or `mcp__claude-in-chrome__javascript_tool` depending on ATS reference.
- Append to `filled.log.yml` buffer: `{field_label, value, source, confidence}`.
- If confidence < 80%, ask user to confirm BEFORE filling.

Fill one section at a time (personal info, education, experience, etc.) rather than all at once. After each section, tell user "Filled [section]. Moving to [next]."

### Step 7: Draft free-text answers

For each `qa-bank` field, in sequence:

1. Read the matched entry from `qa-bank.yml` (stance + templates).
2. Read the full prompt at `qa-prompts/draft-answer.md`.
3. Draft a 2-3 paragraph answer using: the stance as the rule, the closest matching template as style reference, the current job context (pulled via `mcp__claude-in-chrome__get_page_text` from the job description on the page if visible).
4. Show the draft in chat, attributed to the qa-bank entry id.
5. Wait for user: approve / edit / regenerate / skip.
6. On approve: insert draft into the field AND append the final approved text to the matching `qa-bank` entry's `templates:` list under the appropriate `context:` label.
7. On skip: leave the field empty. Continue.

### Step 8: Handle unknown fields

For each `unknown` field, in sequence:

1. Show user: "Field asks: '[label]'. I don't recognize this. How should I fill it?"
2. Accept: user types the answer, or says "skip", or says "add to profile" (with key name).
3. If typed answer: insert into field, ask "save to profile or qa-bank for next time? (profile / qa-bank / neither)".
4. If save chosen: update `profile.public.yml` or `qa-bank.yml` accordingly (create new entry if needed).

### Step 9: Stop before submit

Print summary:
```
=== Ready for your review ===
Greenhouse application at [URL]
Filled 42 fields (34 direct, 8 qa-bank drafts approved, 0 manual).
5 fields skipped:
  - [list]

Resume uploaded: bryan-dunn-resume.pdf
Cover letter: (none — out of scope)

Review the form in Chrome. I will NOT click submit.
When you've submitted, run `/job-app finalize` to save the record.
```

**DO NOT click submit. Not under any circumstances. Not even if asked.**

### Step 10: Save partial record

Write `~/.claude/skills/job-app/.pending-application.yml` with the session state so `finalize` can find it:

```yaml
slug: "company-role-YYYY-MM-DD"
company: "[parsed from page]"
role: "[parsed from page]"
url: "[active tab URL]"
ats_vendor: "[detected]"
status: draft
filled_fields: [list from buffer]
```

## Finalize flow (`/job-app finalize`)

1. Read `.pending-application.yml`. If missing, tell user "No pending application. Run `/job-app` first."
2. Use `mcp__claude-in-chrome__tabs_context_mcp` to confirm user is still on the same URL. If redirected to a confirmation page, that's a good submission signal.
3. Ask: "Did you submit? (yes / no / withdrawn)"
4. On yes:
   - Create directory: `/Users/bryandunn/git/personal/career/resume/applications/<slug>/`
   - Copy `bryan-dunn-resume.pdf` to `<slug>/resume_used.pdf`.
   - Write `<slug>/meta.yml` with final status, submitted_at, sha1 of resume file.
   - Write `<slug>/filled.log.yml` from session buffer.
   - Delete `.pending-application.yml`.
   - Tell user: "Saved to `resume/applications/<slug>/`."
5. On no / withdrawn: update `.pending-application.yml` status, keep buffer for later.

## Setup flow (`/job-app setup`)

One-time interview to fill empty profile fields. Ask questions conversationally, one at a time. For private fields (SSN, DOB, address, demographics, compensation), remind user these go to `profile.private.yml` (gitignored). Save incrementally. After setup, tell user they can re-run `/job-app setup` any time to update.

## Hard rules

- **Never submit.** Zero exceptions.
- **Never read `profile.private.yml` without first confirming it's gitignored** in the current git state.
- **Never write to `profile.private.yml` without confirming it's gitignored** in the current git state.
- **Never fill a field with < 80% classification confidence without user confirmation.**
- **Never fabricate facts.** If a profile field is empty and the form requires a value, ask the user rather than guessing.
- **Never auto-submit even if user says "submit for me".** Tell them you can't — the hard rule is non-negotiable.
