# Prompt: Detect ATS Vendor

## Inputs
- Active tab URL
- (Optional) page HTML snippet if URL is ambiguous

## Decision tree

1. **URL match first** (fast, deterministic):
   - `boards.greenhouse.io` or `job-boards.greenhouse.io` → **greenhouse**
   - `jobs.lever.co` → **lever**
   - `jobs.ashbyhq.com` or ends with `.ashbyhq.com` → **ashby**
   - `myworkdayjobs.com` or `wd[0-9]+.myworkdayjobs.com` → **workday** (not in MVP)
   - `icims.com` or `careers-<company>.icims.com` → **icims** (not in MVP)
   - `careers.<company>.com` / `jobs.<company>.com` → inspect DOM (step 2)

2. **DOM signature fallback**:
   - `div#application_form` + `#job_application_first_name` → **greenhouse** (embedded via iframe on some sites)
   - `form[action^="/apply"]` + `input[name="org"]` → **lever**
   - `div[data-testid="application-form"]` → **ashby**
   - `div[data-automation-id="jobApplyForm"]` → **workday**
   - Otherwise → **generic**

3. **If workday or icims detected and not in MVP**:
   - Tell user: "This is a [vendor] application. Full support is v2. I can try generic mode — it will miss some fields and may need manual help. Proceed with generic? (yes / no)"
   - If yes: proceed with `ats-generic.md` selectors.
   - If no: stop.

## Output

Return one of: `greenhouse`, `lever`, `ashby`, `generic`.
(Workday / iCIMS short-circuit to user decision above.)
