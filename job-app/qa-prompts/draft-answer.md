# Prompt: Draft Free-Text Answer

## Inputs
- The question text (as it appears on the form)
- The matched `qa-bank.yml` entry (stance + templates)
- Job context (company name, role title, job description excerpt — pull from the active tab via `mcp__claude-in-chrome__get_page_text` if not already in state)
- Bryan's LinkedIn voice guide from auto memory (`feedback_linkedin_voice.md`)

## Drafting rules

1. **Open with the strongest sentence.** No throat-clearing ("I'm excited to...", "I believe that..."). Lead with a thesis.
2. **Apply the `stance` exactly.** The stance is a durable rule Bryan has validated. Do not ignore it.
3. **Use the closest matching template as style reference, not content.** Read it for rhythm and sentence shape. Don't copy sentences verbatim — this is a new answer.
4. **Ground one specific claim in the current company.** Pull one product detail, market positioning, or recent announcement from the job description. Short. Concrete.
5. **First person. Active voice. No hedging.** No "I'd like to", "I would love to", "it would be great if".
6. **Word count discipline.** Match the question's apparent expectation. "A sentence" = one or two. "A paragraph" = 60-120 words. "A few paragraphs" = 150-250 words. Never exceed 300 unless form explicitly allows more.
7. **Bryan's voice.** Read `feedback_linkedin_voice.md` before drafting. Apply it.

## Banned words / phrases

Never produce: "passionate", "synergy", "world-class" (unless quoting a principle), "cutting-edge", "thought leader", "I believe", "in my humble opinion", "I'd love to", "excited to".

## Output

Show the user, in chat:

```
QUESTION (from form):
[verbatim]

CONTEXT:
Company: [company]
Role: [role]
Drew from: qa-bank:[entry_id]

DRAFT:
[answer text]

Approve / Edit / Regenerate / Skip?
```

Wait for user response. On approve: insert into form field via `form_input`, then append the final text to the `qa-bank.yml` entry's `templates` list with a one-word `context:` label (e.g., `"AI startup"`, `"enterprise SaaS"`). On edit: update the draft, show again, re-ask. On regenerate: discard draft, produce a new one. On skip: leave field empty, move on.
