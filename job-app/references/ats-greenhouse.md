# ATS: Greenhouse

Modern React-based ATS used by many tech startups (e.g., Gitlab, Coinbase, Webflow). Single-page application form, usually one long scroll.

## Detection

- URL contains `boards.greenhouse.io` or `job-boards.greenhouse.io`
- DOM: `div#application_form`, `form#s3_upload_for_resume`, fields have IDs like `job_application_first_name`

## Field ID convention

Greenhouse uses predictable field IDs:

- `#first_name` or `#job_application_first_name` — First Name
- `#last_name` or `#job_application_last_name` — Last Name
- `#email` — Email
- `#phone` — Phone
- `#resume` — Resume upload (file input, hidden; parent is a drop zone)
- `#cover_letter` — Cover letter upload (file input, hidden)

For each question the company added, IDs follow the pattern:
- `#job_application_answers_attributes_<N>_text_value` — for text answers
- `#job_application_answers_attributes_<N>_boolean_value_true` / `_false` — for yes/no
- `select#job_application_answers_attributes_<N>_answer_option_id` — for dropdowns

Custom question labels appear in `<label for="...">` just above the input.

## Fill strategy

- Text/email/phone fields: `mcp__claude-in-chrome__form_input` — standard React controlled inputs, `onChange` handler fires correctly.
- Resume upload: the visible drop zone is a `<div>`, but there's a hidden `<input type="file" id="resume">`. Use `mcp__claude-in-chrome__upload_image` targeting the file input directly. Greenhouse reads the file name/size from the input and displays it.
- Dropdowns: standard `<select>` elements — `form_input` with the visible text.
- Yes/No radios: click the matching `<label>`.
- Demographics section: typically at the bottom under `<div id="demographic_questions">`. Fill from `profile.private.yml` demographics. Every field has a "Decline to self-identify" option — respect `profile.private.yml` value.

## Required attribute

Fields with `aria-required="true"` or a `<span class="required">*</span>` in the label must be filled. Skipping them prevents submit.

## Quirks

- The resume drop zone shows parsing progress ("Parsing your resume...") after upload. Wait ~3s before filling the name/email fields — Greenhouse auto-fills these from the resume, and writing before parsing finishes causes a race. If the skill's values differ from the resume-parsed values, overwrite (profile is truth).
- "How did you hear about us?" (`referral_source`) is a common custom field. If `qa-bank` has no entry, ask user once and save.

## Sample page URL for testing

Any open Greenhouse board works. Use a real active posting when smoke-testing the skill — closed postings still load the form but sometimes strip certain custom fields.
