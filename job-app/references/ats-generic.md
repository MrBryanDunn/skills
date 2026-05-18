# ATS: Generic Fallback

Use this when no specific ATS vendor is detected. Lower accuracy expected — confidence threshold should be stricter (90%+ to auto-fill without asking).

## Detection

Fallback. Use when URL and DOM don't match any known vendor.

## Common field labels to look for

- First Name / Given Name
- Last Name / Family Name / Surname
- Email / Email Address
- Phone / Phone Number / Mobile
- LinkedIn / LinkedIn URL / LinkedIn Profile
- Website / Portfolio / Personal Site
- Address / Street / City / State / Zip / Postal Code
- Education — school, degree, field, graduation year
- Work Experience — company, title, start/end dates, description
- Current Employer / Current Title
- Desired Salary / Salary Expectations / Compensation Expectations
- Years of Experience
- Earliest Start Date / Available From
- Work Authorization / Visa Status / Require Sponsorship
- Referral — Who Referred You / How Did You Hear About Us
- EEOC / Self-Identification section — Gender, Race, Veteran Status, Disability

## Field matching heuristics

1. Check `<label for="...">` text first.
2. Fall back to `aria-label`, `placeholder`, `name`, then surrounding `<div>` text.
3. Normalize: lowercase, strip punctuation, collapse whitespace.
4. Match against a small dictionary of synonyms:
   - `first name` = `given name` = `fname`
   - `last name` = `surname` = `family name` = `lname`
   - `email` = `email address` = `e-mail`
   - `phone` = `phone number` = `mobile` = `telephone` = `cell`

## Fill strategy

- Text inputs: `mcp__claude-in-chrome__form_input` with `value` parameter.
- Selects/dropdowns: use `mcp__claude-in-chrome__find` to locate options, then click.
- Radio buttons: same — find the label, click the associated input.
- Checkboxes: find label, click.
- File uploads (resume): use `mcp__claude-in-chrome__upload_image` with `bryan-dunn-resume.pdf`. Note: despite the name, this tool uploads any file type.
- Textareas: `form_input` works for most.
- Date pickers: try `form_input` with ISO format first; if it fails, fall back to `javascript_tool` to set the input's value directly.

## Quirks

- Some generic forms use custom JS components (e.g., `<div role="combobox">`) that don't accept native form events. Fall back to `javascript_tool` that finds the element and dispatches `InputEvent` + `ChangeEvent` manually.
- Multi-step forms: detect "Next" / "Continue" buttons but DO NOT click them without user approval — filling is per-page, user advances manually.
