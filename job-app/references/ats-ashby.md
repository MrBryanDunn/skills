# ATS: Ashby

Modern ATS used by AI-native startups (e.g., Anthropic, Vercel, Linear). React-based, component library with accessible labels.

## Detection

- URL contains `jobs.ashbyhq.com` or `*.ashbyhq.com`
- DOM: `div[data-testid="application-form"]`, components have `data-testid` attributes throughout

## Field identification

Ashby uses `data-testid` and `aria-label` as primary selectors:

- `input[data-testid="application-form-field-NAME"]` — Name (single field)
- `input[data-testid="application-form-field-EMAIL"]` — Email
- `input[data-testid="application-form-field-PHONE_NUMBER"]` — Phone
- `input[data-testid="application-form-field-LINKEDIN_URL"]` — LinkedIn
- `input[data-testid="application-form-field-RESUME"]` — Resume upload (type="file", hidden)
- `input[data-testid="application-form-field-COVER_LETTER"]` — Cover letter (optional)

Custom questions have `data-testid="application-form-custom-question-<UUID>"` with the label in an associated `<label>` element.

## Fill strategy

- Text fields: standard `form_input`. Ashby uses controlled React components — `onChange` fires correctly, form state updates cleanly.
- Resume upload: `mcp__claude-in-chrome__upload_image` targeting the hidden file input inside the drop zone. The visible button is a sibling; click it only if direct file input upload fails.
- Dropdowns: Ashby uses custom combobox components (not native `<select>`). Click to open, then click the matching option. Use `mcp__claude-in-chrome__find` with query like "dropdown option [value]" and click.
- Multi-select: similar combobox pattern, but click multiple options then click outside to close.
- Radios: `<input type="radio">` with accessible labels — click the label.

## Required attribute

Ashby marks required with a red asterisk in the label. DOM-level check: `[aria-required="true"]`.

## Quirks

- Ashby's demographics section often uses a "decline" toggle per question — honor `profile.private.yml` values; if a field is set to empty string, click "decline".
- Ashby sometimes splits the application into multiple steps with a progress bar. Detect multi-step by looking for `[data-testid="application-form-next-button"]`. Do NOT auto-click next — tell user which section is done and wait for them to advance.
- Custom questions often include competitive "What are you looking for in your next role?" style prompts. These should match qa-bank `why_this_role` or `why_leaving_current`.
