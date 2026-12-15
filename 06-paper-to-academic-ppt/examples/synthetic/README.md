# Synthetic minimal example — not a formal case

This fixture contains a fabricated toy queue study solely to exercise the interface. It is not an organizer case, whiteboard, scientific finding, or prepared competition answer. `paper.md`, `case.json`, `task.md`, and `presentation_spec.json` are UTF-8 text. The editing base deck and template PPTX are created by tests at runtime; no binary files are distributed.

## One-command synthetic verification

From this Skill directory:

```bash
python tests/test_skill.py
```

The three tests use temporary directories and check (1) complete PPTX/PDF/eight-PNG/evidence/version outputs, (2) honest partial status with export disabled plus deterministic PPTX output, and (3) failure on a deliberately false source quote without creating a deck. Editing tests also verify the original base hash and diff; template tests verify exact theme/master/layout XML preservation.

## Direct invocation

Set `PROFILE` as documented in the Skill (`paper`, `editing`, `organization`, or `template`). The following creates only synthetic runtime fixtures:

```bash
T="$(mktemp -d)"; mkdir -p "$T/input" "$T/work" "$T/output"
cp examples/synthetic/case.json examples/synthetic/task.md examples/synthetic/paper.md "$T/input/"
cp examples/synthetic/presentation_spec.json "$T/work/"
python - "$T" "$PROFILE" <<'PY'
import json, pathlib, sys
from pptx import Presentation
root, profile = pathlib.Path(sys.argv[1]), sys.argv[2]
spec_path = root / 'work/presentation_spec.json'
spec = json.loads(spec_path.read_text())
if profile in {'editing', 'template'}:
    name = 'base.pptx' if profile == 'editing' else 'template.pptx'
    p = Presentation()
    for i in range(8 if profile == 'editing' else 2):
        s = p.slides.add_slide(p.slide_layouts[1])
        s.shapes.title.text = f'Original synthetic slide {i+1}'
        s.placeholders[1].text = 'Original editable synthetic body'
    p.save(root / 'input' / name)
    if profile == 'editing':
        spec.update(mode='edit', base_deck=name)
        for i, s in enumerate(spec['slides'] + spec['backup_slides'], 1):
            s['target_slide'] = i
    else:
        spec['template'] = name
spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2))
PY
python scripts/run_case.py --input "$T/input" --work "$T/work" --output "$T/output" \
  --spec "$T/work/presentation_spec.json" --profile "$PROFILE"
```

**Illustrative output only:** a successful synthetic run has `result.json` with `status: "complete"` and the original `case_id`, plus `presentation.pptx`, `presentation.pdf`, eight `previews/slide-*.png`, `evidence_map.json`, `validation_report.json`, `change_log.json`, `changes.diff`, `template_report.json`, and `manifest.json`. The toy content remains synthetic. A missing renderer produces a partial/failed status rather than an illustrative success.
