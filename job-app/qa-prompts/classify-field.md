# Prompt: Classify Form Field

## Inputs
- Field label text (cleaned: lowercased, punctuation stripped, whitespace collapsed)
- Input type (text, email, tel, select, radio, checkbox, file, textarea, date)
- `aria-required` / `required` attribute
- (Optional) Placeholder text
- Reference: `profile.public.yml` keys, `profile.private.yml` keys, `qa-bank.yml` entry IDs with pattern_keywords

## Classification categories

- **profile-direct**: Label matches a known profile key directly (e.g., "first name" → `identity.first_name`, "email" → `identity.email`). Produce the exact YAML path to read.
- **profile-derived**: Can be computed from profile/resume data (e.g., "total years of experience" → calculate from resume dates, "current company" → parse from resume).
- **qa-bank**: Label text matches `pattern_keywords` of any `qa-bank.yml` entry with ≥ 2 keyword matches OR ≥ 1 multi-word phrase match (e.g., "describe a failure"). Produce the entry `id`.
- **unknown**: No confident match.

## Confidence scoring

- Exact label match to a known key → 0.95
- Synonym match (from the dictionary in `ats-generic.md`) → 0.90
- Fuzzy phrase match to qa-bank pattern (≥ 2 keywords) → 0.80
- Derived (requires computation) → 0.75
- Unknown / low match → 0.0

## Decision rule

- If confidence ≥ 0.80 → fill without asking.
- If 0.50 ≤ confidence < 0.80 → ask user to confirm the mapping before filling.
- If confidence < 0.50 → classify as `unknown` and ask user directly.

## Output

For each field, return:
```yaml
label: "<cleaned label>"
selector: "<CSS or XPath selector>"
input_type: "<type>"
required: <bool>
classification: "<profile-direct | profile-derived | qa-bank | unknown>"
source_path: "<YAML path | qa-bank entry id | null>"
confidence: <0.0 - 1.0>
```
