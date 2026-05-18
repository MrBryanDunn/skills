# ATS: Lever

Used by many mid-stage startups (e.g., Figma, Ramp). Simpler DOM than Greenhouse. Typically non-React native form.

## Detection

- URL contains `jobs.lever.co`
- DOM: `form[action^="/apply"]`, `.application-page`

## Field name convention

Lever uses `name` attributes, not IDs as the primary identifier:

- `input[name="name"]` — Full Name (single field, not first/last split)
- `input[name="email"]` — Email
- `input[name="phone"]` — Phone
- `input[name="org"]` — Current Company
- `input[name="resume"]` — Resume upload (file input)
- `input[name="urls[LinkedIn]"]` — LinkedIn URL
- `input[name="urls[Portfolio]"]` — Portfolio URL
- `textarea[name="comments"]` — Additional info / cover letter combined

Custom questions: `input[name="cards[0][...]"]` or `textarea[name="cards[0][...]"]`, with the label in a preceding `<label>` or `<div class="application-question">`.

## Fill strategy

- Full Name: concatenate `first_name` + " " + `last_name` from profile.
- Text fields: standard `form_input`.
- File upload: `mcp__claude-in-chrome__upload_image` targeting `input[name="resume"]`.
- Demographics: Lever shows an optional EEOC section in a separate `<div class="eeo-wrapper">` or similar. Each field is a `<select>` — fill from `profile.private.yml` demographics.

## Required attribute

Lever uses `required` attribute on inputs. Skippable optional fields have no `required` attribute.

## Quirks

- Some Lever forms split "Additional Information" into a free-text `<textarea name="comments">`. This doubles as a cover letter field. If user has no cover letter, leave empty unless required — DON'T auto-fill with a cover letter; that's out of scope for this skill.
- Lever's resume parser extracts fields AFTER upload and sometimes overwrites what you've typed. Upload resume FIRST, then fill other fields.
