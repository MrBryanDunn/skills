# Personal Skills

Bryan's personal Claude Code and Codex skills — cross-cutting tools that aren't bound to a specific venture (Markov Labs or ZonedLabs).

## What's inside

Three plugins, each installable independently:

### `personal-content` — Voice + LinkedIn thought leadership

| Skill | What it does |
|---|---|
| `/bryan-voice` | Bryan's authentic writing voice reference (~25 hand-typed samples from Nextiva Obsidian, Personal vault, Notion Principles tree). Loaded by other content skills as the source-of-truth on voice. |
| `/linkedin` | LinkedIn thought leadership posts in Bryan's voice. Three modes: brainstorm, create, review. |

### `personal-career` — Career + consulting tooling

| Skill | What it does |
|---|---|
| `/job-app` | ATS form filler. Drafts free-text answers, never auto-submits, records every application locally. Supports Greenhouse / Lever / Ashby natively with generic fallback. |
| `/check-consulting-runway` | Mobile-friendly consulting runway check-in. Reads the live income-replacement model, reports scenario pace and deadlines, and updates booked revenue or engagement timing when explicitly requested. |

### `personal-finance` — Purchase reconciliation

| Skill | What it does |
|---|---|
| `/amazon-categorize` | Matches Amazon purchase items to Tiller bank charges, uses TypeSafe Jev to choose the main spending category, previews and applies guarded updates, and supports undo. Keeps one transaction per charge. |

## Pattern

Same structure as `~/git/markovlabs/markovlabs-skills` and `~/git/zonedlabs/zonedlabs-skills`:

- Skills live at the repo root as `<skill-name>/SKILL.md` (+ supporting files).
- `.claude-plugin/marketplace.json` declares which skills belong to which plugin.
- Skills are symlinked into `~/.claude/skills/<skill-name>` so they're discoverable globally.
- Codex skills are also symlinked into `~/.codex/skills/<skill-name>` so the CLI and Mac app use the same canonical files.

## Install

```bash
claude plugin marketplace add github.com/MrBryanDunn/skills
claude plugin install personal-content@personal-skills
claude plugin install personal-career@personal-skills
claude plugin install personal-finance@personal-skills
```

## Why these are separate from markovlabs / zonedlabs

- **`bryan-voice`** — loaded by content skills in both ventures. Doesn't belong to either; it's the underlying voice source.
- **`linkedin`** — Bryan's personal thought leadership (distinct from `ml-linkedin-leadgen` which lives in `markovlabs-skills/consulting-content` and is for the consulting practice's lead-gen motion).
- **`job-app`** — personal career tooling, no venture context.

## Repository layout

```
.claude-plugin/
  marketplace.json         # manifest Claude Code reads on install
bryan-voice/
  SKILL.md
job-app/
  SKILL.md
  qa-prompts/              # ATS Q&A templates
  references/              # ATS provider reference
check-consulting-runway/
  SKILL.md
  agents/openai.yaml       # Codex UI metadata
linkedin/
  SKILL.md
amazon-categorize/
  SKILL.md
  agents/openai.yaml
  scripts/                 # Python CLI, browser capture, Jev, Sheets, SQLite
  references/              # setup, receipt schema, apply/recovery workflow
  tests/                   # synthetic workflow and API contract tests
README.md                  # this file
```

## Naming convention

No prefix required — these are personal tools, not venture-scoped. New skills added here should reflect "personal/cross-cutting" identity. If a skill becomes venture-bound (e.g., consulting-specific content tooling), move it to `markovlabs-skills` instead.
