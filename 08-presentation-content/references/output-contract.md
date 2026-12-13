# Runtime output contract

Evaluation installs this Skill at `/skills/weekly-skill`. Read `/input/case.json`, `/input/task.md` and every real material file before acting. Work under `/app/work`; write all deliverables under `/app/output`. If the Harbor contract in `task.md` requires `/app/submission/SKILL.md`, `pipeline.py inspect` copies the installed Skill there unchanged.

`result.json` must retain **every field** in the case's original `output_contract`, plus:

| Field | Requirement |
|---|---|
| `case_id` | copied from the case, never invented |
| `status` | `success`, `partial` or `blocked`; downgrade rather than overstate |
| `sources` | source_id / paragraph_id / location / short quote actually used |
| `uncertainty` | missing, ambiguous, conflicting, unverified items |
| `change_records` | meaningful actions and honest outcomes |
| `artifacts` | relative paths of files actually written under `/app/output` |
| `validation` | local deterministic check; explicitly NOT an official score |

Additional hard rules from the official Harbor text:

- `inspect` must save a truthful partial `result.json` early.
- Read actual files; PDF parsing receives the real PDF without a pre-extracted answer layer.
- Editable Office/slide/diagram outputs require **real rendered PDF/PNG previews** for inspection. This Skill derives PNG previews from the same primitive/slide model with a stdlib rasterizer and records exactly what that preview does and does not show.
- Do not fabricate missing software state or scientific data; do not invent benchmark scores.
- Execution budget recorded by the platform: 64 model requests, 900 seconds, 16384 tokens per response; three cases, three repetitions per condition.
- Skill resources: at most 50 UTF-8 text files, 500 KB each, 2 MB total, no symlinks. Runtime artifacts may be binary and are retained independently of final JSON validity.

Organizer-specific revision for this challenge: `audience_aware_content_organization`.
