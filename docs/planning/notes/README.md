# Writing notes with an answer board

A note is a markdown document attached to an owner task. The owner reads it in
the dashboard (Tasks screen) and answers your questions inline. You read the
answers back from the CLI. Parser and limits: `control/src/desk/notes.py`.

## Questions: the `ask` block

A fenced block tagged `ask` holds one JSON object, or a list of objects. The
fence lines must start at column 0. A plain code fence is never a question.

Every question has:

- `id`: lowercase letters, digits, `-` or `_`, starts with a letter or digit,
  at most 40 characters, unique in the note.
- `type`: `single`, `multi`, `text`, `short`, `scale` or `yesno`.
- `prompt`: required, at most 600 characters.
- `hint` (optional, at most 600): small help text under the prompt.
- `required` (optional, default `true`): set `false` to let the owner skip it.
  Submit stays disabled until every required question has an answer.

````markdown
```ask
{"id": "route", "type": "single", "prompt": "Which route?",
 "options": ["Warp", "End still"], "other": true, "other_label": "My own idea"}
```

```ask
[
 {"id": "chars", "type": "multi", "prompt": "Which characters?",
  "hint": "Pick every one you want", "options": ["strike", "block", "advance"]},
 {"id": "why", "type": "text", "prompt": "Why?", "required": false},
 {"id": "name", "type": "short", "prompt": "Working title?"},
 {"id": "rate", "type": "scale", "prompt": "Rate the draft", "min": 1, "max": 5,
  "low_label": "weak", "high_label": "great"},
 {"id": "go", "type": "yesno", "prompt": "Ship it?"}
]
```
````

- `single`: pick one. `multi`: pick any number.
- `options`: 2 to 12 choices for `single` and `multi`, each unique and at most
  200 characters.
- `other`: `true` adds a free-text choice (default `false`). `other_label`
  renames it (default "Something else"). For `single`, choosing it without
  writing text does not count as answered. For `multi`, the text is an optional
  extra next to the ticked options.
- `text`: paragraph, answer up to 8000 characters. `short`: one line, up to 300.
- `scale`: whole numbers, defaults `min` 1 and `max` 5, needs
  `0 <= min < max <= 10`. `low_label` and `high_label` are optional.
- `yesno`: answer is `yes` or `no`.

## Limits

Note markdown up to 120000 characters. Invalid JSON, a bad id, a duplicate id,
or a wrong option count rejects the whole note when you file it, with the reason.
The note is stored with the task, together with the parsed questions.

## Filing

Write the note to a file, then file it from the main checkout or the `art-lab`
worktree (AGENTS.md section 7: a task filed from another branch worktree shows
as a black square). From the repository root:

```bash
PYTHONPATH=control python3 -m src.main task add --title "Pick the route" \
  --description "Two questions about the opening." --by <your-agent-name> \
  --markdown-file docs/planning/notes/my-note.md
just note-add title="Pick the route" file=docs/planning/notes/my-note.md
```

Without `--item` or `--link`, the task links to itself in the dashboard.
`--by` is required. The `just` recipe defaults it to `claude`; pass
`by=<name>` to change it.

## Reading the answers

```bash
PYTHONPATH=control python3 -m src.main task answers <id>
PYTHONPATH=control python3 -m src.main task answers <id> --json
just note-answers id=<id>
```

The plain output starts with `submitted: <time>` or `submitted: not yet`, then
one `[id] prompt` line and one `  -> answer` line per question. Unanswered
questions show `(no answer)`; a chosen "other" shows as `other: <text>`.
`--json` prints `{"answers": {"values", "saved_at", "submitted_at"}, "questions"}`.
Values: `single` is `{"choice", "other"}` (choice `__other__` means the other
text), `multi` is `{"choices", "other"}`, `scale` is an integer, `yesno` is
`"yes"` or `"no"`, `text` and `short` are strings.

Answers autosave while the owner types, so act on them only when `submitted_at`
is set. Submitting marks the task done. The owner can still edit afterwards, and
editing is allowed even if the task was later rejected.
