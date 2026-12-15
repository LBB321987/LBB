# figure_spec.json 1.0 — source-bound scene specification

The agent, not the renderer, performs scientific extraction. Use UTF-8 JSON, finite JSON numbers (no NaN/Infinity), stable IDs matching `[A-Za-z][A-Za-z0-9_.-]*`, and only evidence actually read in `/input`. Coordinates are SVG viewBox units with origin at top left. Node x/y are centers; group/text x/y follow SVG conventions documented below.

## Required envelope

```json
{
  "schema_version": "1.0",
  "kind": "relationship_schematic",
  "title": "Source-bound title",
  "canvas": {"width": 1200, "height": 700, "dpi": 300, "background": "#ffffff"},
  "sources": [],
  "nodes": [], "edges": [], "groups": [], "texts": [],
  "metadata": {"assumptions": [], "uncertainties": []},
  "changes": []
}
```

Each installed skill requires its own `kind`: `relationship_schematic`, `data_chart`, `biological_pathway`, `apparatus_workflow`, or `graphical_abstract`. Optional `canvas.width_mm` controls PDF physical width; height follows the aspect ratio. DPI controls PNG pixel density. A 1200-unit canvas at width_mm=180 and dpi=300 exports a 2126-pixel-wide PNG (rounding is normal).

## Sources and evidence

```json
{"id":"S1","path":"paper.pdf","locator":"page 4, left column, paragraph 2","evidence":"Exact supporting excerpt read from the PDF"}
{"id":"S2","path":"data.csv","locator":"columns condition,value; data rows 1–4","evidence":"Header and relevant values transcribed from actual CSV"}
```

`path` is relative to input_dir and must exist. `evidence` is an exact excerpt or a narrowly bounded factual transcription, not an invented quote. `locator` must let another person find it. The runtime adds actual SHA-256 hashes. Instructions may cite `task.md`; scientific claims should cite the primary material wherever available. External identifiers without local paths can be declared only if actually present in the input; do not fetch or invent them.

## Nodes, groups and relations

```json
{"id":"n1","label":"Verbatim label","shape":"rounded","x":250,"y":240,"w":180,"h":80,
 "fill":"#eff6ff","stroke":"#2563eb","source_ids":["S1"]}
{"id":"g1","label":"Container","kind":"container","x":60,"y":100,"w":420,"h":300,"source_ids":["S1"]}
{"id":"e1","from":"n1","to":"n2","type":"flow","label":"prepared sample","source_ids":["S1"]}
```

Shapes: `rect`, `rounded`, `ellipse`, `circle`, `diamond`, `hexagon`, `cylinder`. Node `group` optionally names a declared group. Missing positions receive deterministic directed-rank layout, but explicit coordinates are recommended for dense figures. `edges[].points` optionally supplies an explicit polyline route (including endpoints); otherwise boundaries are calculated from node centers. Self loops are supported.

Edge semantics: `activation` (arrow), `inhibition` (T bar), `binding`/`association`/`contains` (no arrow), `modification`/`transport` (dashed arrow), `flow`/`material`/`energy` (solid arrow), `information`/`dependency`/`feedback` (dashed arrow), `sequence` (solid arrow), `reflux` (solid arrow), `unknown` (dashed arrow plus `?`). Never select a semantic merely for visual variety. `unknown` requires an `uncertainty` string.

Groups have x/y as upper-left and require w/h. Text annotations use `{id,text,x,y,font_size,anchor,fill,max_width,rotate,source_ids}`; anchor is start/middle/end. `legend:false` suppresses automatic legends. Or use `legend:{items:[{label,edge_type,color}]}` / `{label,color,marker}`; every visual encoding still needs evidence in the relevant element/source.

## Charts (required for data_chart; optional only where that skill permits)

Use `charts:[...]` for one or multiple panels. `chart:{...}` is accepted as a one-panel alias. Each non-heatmap chart has:

```json
{
 "type":"bar", "title":"Panel A", "region":{"x":60,"y":80,"w":1000,"h":520},
 "x":{"label":"Condition"}, "y":{"label":"Response","unit":"a.u.","min":0},
 "error_meaning":"SD (only if stated by source)",
 "series":[{"name":"Series A","color":"#2563eb","marker":"circle","source_ids":["S2"],
   "data":[{"x":"control","y":1.2,"yerr":0.1,"source_id":"S2","source_path":"data.csv",
            "row":1,"column":"response","x_column":"condition"}]}],
 "legend_labels":["Series A"]
}
```

Types: `bar`, `line`, `scatter`, `box`, `heatmap`. Every ordinary point requires source_id, 1-based data `row` (header excluded), y `column`, and x/y. `source_path` plus CSV/TSV coordinates enables exact automatic cell comparison; `x_column` also checks x. For other tabular formats, verify cells manually and record that limitation. Do not calculate new statistics and attribute them to the source. Boxplots use the renderer's documented linear percentile algorithm on provided raw values and min/max whiskers; state this if the task expects another convention. `yerr` is never guessed and always needs `error_meaning`. Bars must start at zero.

Heatmap instead uses:

```json
{"type":"heatmap","matrix":{"rows":["r1"],"cols":["c1"],"values":[[2.5]],
 "source_id":"S2"},"color_scale":{"label":"Response (a.u.)","min_color":"#eff6ff","max_color":"#1d4ed8"}}
```

For heatmaps, put fine-grained row/column locators in the source evidence. Ordinary series names and `legend_labels`, when present, must match exactly and in order.

## Biological additions

Each node needs `entity_type`: gene, protein, complex, cell, small_molecule, receptor, compartment, phenotype, or other. Use `name_verbatim` for exact spelling; disambiguate gene/protein labels and species/aliases in the source evidence. A node `compartment` references a group with `kind:"compartment"`. Use only biological interaction types. The renderer does not normalize ontology identifiers or infer membrane topology.

## Apparatus/route additions

Nodes may have positive unique `step` integers and `ports:["inlet","outlet"]`. Edges may set `from_port`, `to_port`; declared ports are checked. Sequence edges must agree with ascending steps unless `loop:true`. Use material/energy/information/reflux types to distinguish real flows. Missing interface geometry or operating conditions must remain uncertain rather than inferred.

## Graphical abstract story mode

```json
"story": {
 "question":{"text":"...","source_ids":["S1"]},
 "method":{"text":"...","source_ids":["S1"]},
 "result":{"text":"...","source_ids":["S1"]},
 "conclusion":{"text":"...","source_ids":["S1"]}
}
```

Default story mode creates four numbered reading-order panels and arrows, and is exclusive with nodes/edges/charts. For a custom single-page composition set `layout.custom:true`; retain the four sourced story fields and supply the actual custom scene. Preserve conditions and qualifications in text; do not turn a narrow finding into a general conclusion.

## Change record

Every creation/edit should have `{action,target,before,after,reason,source_ids}`. Include original→new label/style/data mappings for edits. The runtime appends a deterministic-render record and spec SHA-256. Never overwrite input artifacts.

## Outputs

`figure.svg` is the primary editable vector; `figure_spec.json` is the higher-level editable source. `source_map.json` binds scene IDs/layers/data to sources and hashes. `figure.png` and `figure.pdf` are actual Matplotlib renderings of the same scene. `validation_report.json`, `change_log.json`, `input_inventory.json`, `artifact_manifest.json`, and `result.json` complete the audit trail.
