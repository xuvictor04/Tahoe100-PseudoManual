# 00 - Index of the spec

The spec of the rebuild after the critique revision. `01-contract.md` (contract 2.0.0, revised) binds every package;
each area file specifies the packages named below and disposes the audit items routed to it; `90-critique-changes.md`
records how each critique finding and each contract change was applied. Counts below were computed by scripts over
the files as written (method stated per count).

## 1. Files

| file | what it holds | packages (round) |
|---|---|---|
| `01-contract.md` | rules A1-A6 / D1-D5 as tests; stage order, output layout, stamps, CLI, options, preflight; APIs of `common`, `flags`, `keys`, `schema`, `xref_registry`, `cli`; flag registry format and test modes; schema dataclasses, roles, axes, `compare_outputs` procedure and statuses, variants, READMEs, parameters; parts (schema, surface and other part files); packages, rounds, owned files, ownership rules; protocol (steps, order in a round, requests, deliveries, land checks, statuses, retire files); acceptance; dispositions routed to the contract; `test_contract` summary | contract (1) |
| `10-core.md` | stages build (`stream.py`), effects (`atlas_core.py`), tensor (`tensor.py`); `tlib.py`; core flag registry part and schema part; analysis text; acceptance; requests, retire entries, plants; dispositions | core (2) |
| `20-tables.md` | stage tables: inputs, FileSpecs and algorithms, memory and disk, flags, legacy compatibility (`tables_legacy.py`), the surface part `surface_parts/tables.py`; analysis text; tests; dispositions | tables (3) |
| `30-space.md` | stages embed, relations, graph; flags; schema part, legacy units (`space_legacy.py`); `surface_parts/space.py`; analysis text; tests; dispositions | space (4) |
| `40-comparisons.md` | stage comparisons (replaces direction): FileSpecs and algorithms, memory, flags, `comparisons_view`; analysis text; tests; dispositions | comparisons (5) |
| `50-reference-xref.md` | stage reference (sources, matching rules, `sources.json["suite_rules"]`), stage xref parts effects and crossref, `mechanisms.py`, suite lists and suite name rules, flags, schema parts, surface parts `reference.py` / `xref.py`; analysis text; tests; dispositions | reference (3), xref (5) |
| `60-validate-genotype.md` | stage validate and the xref part genotype (`xref_parts/genotype.py`); flags; the surface part `surface_parts/validate_genotype.py`; analysis text; tests; requests and spec inputs; dispositions | validate-genotype (6) |
| `70-surfaces.md` | shared surface rules R1-R19, `surfaces.py` and the part dispatch; the numeric dossier; vault, map, look-ups; explorer data format (paths, volumes, parts, meta) and pages; export; tests and acceptance; retire entries; dispositions | surfaces-base (2), vault (6), map (7), lookups (7), explorer-data (8, lands first), explorer-app (8) |
| `80-harness-docs.md` | harness: helpers, `compare_outputs`, relabel variants, generator and plug-ins, invariance, inert, scale, test runner and retire runner, Windows tests, `test_harness`; package docs; the method description; integration and the real-size figures; PC steps; defaults in force; dependencies and requests; dispositions | harness (1), docs (4), integration (9) |
| `90-critique-changes.md` | one line per critique finding (40) and per contract change asked by the area specs (59): id, status, where, what | - |
| `audit/*.md` | the 10 audits of the e1e107c code (items with id, class, file:lines, summary, rule, routed disposition) | - |
| `critique/*.md` | the three critiques (completeness, feasibility, objectivity) | - |

## 2. Section map

| file | sections |
|---|---|
| `01-contract.md` | 1 The rules as tests; 2 Stages, layout, stamps, versions, CLI; 3 Contract module APIs; 4 The flag registry; 5 The schema; 6 Parts; 7 Packages, rounds and owned files; 8 Protocol; 9 Common acceptance expectations; 10 Dispositions routed to the contract; 11 `test_contract` checks |
| `10-core.md` | 0 Scope; 1 Conventions; 2 Stage build; 3 Stage effects; 4 Stage tensor; 5 `tlib.py`; 6 Flag registry part; 7 Schema part; 8 Dispositions; 9 Analysis description; 10 Acceptance; 11 Dependencies, requests, contract changes (11.1-11.11 applied); 12 Retire entries and plants |
| `20-tables.md` | 0 Summary; 1 Inputs and stage plan; 2 Output files; 3 Memory, disk, `need()`; 4 Windows hazards; 5 Flags; 6 Legacy compatibility; 7 `mechanisms.py`; 8 Analysis description; 9 Tests; 10 Dependencies; 11 Contract changes C1-C6 (applied) and the surface part; 12 Dispositions |
| `30-space.md` | 0 Scope; 1 Conventions; 2 embed; 3 relations; 4 graph; 5 Flags; 6 Schema part, legacy units, deprecated names; 7 Analysis description; 8 Tests; 9 Dependencies; 10 Retire file and plants; 11 Contract changes CS1-CS7 (applied) and the surface part; 12 Dispositions |
| `40-comparisons.md` | 0 Summary; 1 Inputs and stage plan; 2 Output files; 3 Memory, disk, `need()`; 4 Windows hazards; 5 Flags; 6 `comparisons_view` and the legacy direction modules; 7 Analysis description; 8 Tests; 9 Dependencies; 10 Contract changes C1-C2 (applied); 11 Dispositions |
| `50-reference-xref.md` | 0 Scope; 1 Conventions (keys, label rules, suite lists, source text, writes, run facts); 2 Stage reference; 3 Stage xref; 4 Part effects; 5 Part crossref; 6 `mechanisms.py` and data files; 7 Flags; 8 Schema parts, legacy units, deprecated names, requests, surface parts (8.7); 9 Analysis description; 10 Tests; 11 Dependencies; 12 Retire files and plants; 13 Contract changes RX-C1-RX-C10 (applied); 14 Dispositions |
| `60-validate-genotype.md` | 0 Summary; 1 Inputs, interfaces, parameters, options; 2 Stage validate; 3 Part genotype; 4 Memory, disk, `need()`; 5 Windows hazards; 6 Flags; 7 Analysis description; 8 Tests; 9 Dependencies, requests, spec inputs; 10 Contract changes CV1-CV5 (applied); 11 Dispositions |
| `70-surfaces.md` | 0 Summary and owned files; 1 Shared rules R1-R19, `surfaces.py`, converted and legacy sources; 2 surfaces-base; 3 vault; 4 map; 5 lookups; 6 explorer-data and explorer-app; 7 Analysis description; 8 Tests and acceptance; 9 Lessons; 10 Retired legacy test blocks; 11 Flags; 12 Schema parts, parameters, deprecated names, standing request; 13 Dependencies, requests, contract changes S1-S6 (applied); 14 Dispositions (14.9: items disposed in 60 and designed here) |
| `80-harness-docs.md` | 0 Scope; 1 `_helpers.py`; 2 `compare_outputs.py`; 3 `relabel_synthetic.py`; 4 generator and plug-ins; 5 `test_invariance.py`; 6 `test_inert.py`; 7 `test_scale.py`; 8 `run_tests.py` and retire runner; 9 Windows tests; 10 `test_harness.py` and other harness files; 11 Package docs; 12 Method description; 13 Integration and scale; 14 PC steps; 15 Defaults in force; 16 Flags; 17 Acceptance per package; 18 Dependencies, requests, contract changes HD-C1-HD-C12 (applied); 19 Dispositions; 20 New items |

## 3. Audit items per area (audits in `audit/`; distinct `### <ID> — ` headings)

| audit | items |
|---|---|
| core | 145 |
| direction | 160 |
| lookups-explorer | 242 |
| map | 151 |
| review-data-docs | 380 |
| space | 119 |
| tables | 135 |
| tests | 238 |
| validate-reference | 147 |
| vault | 192 |
| total | 1,909 |

## 4. Dispositions per area file (headings `#### <ID> — <KIND> — package \`<p>\``)

Every one of the 1,909 audit ids has exactly one disposition heading in exactly one area file (checked: no id twice,
none missing). New items are ids with `-N<nn>` found while writing the specs.

| file | routed audit items | new items | total headings |
|---|---|---|---|
| `01-contract.md` | 49 | 0 | 49 |
| `10-core.md` | 126 | 13 | 139 |
| `20-tables.md` | 160 | 14 | 174 |
| `30-space.md` | 182 | 16 | 198 |
| `40-comparisons.md` | 143 | 12 | 155 |
| `50-reference-xref.md` | 174 | 15 | 189 |
| `60-validate-genotype.md` | 197 | 11 | 208 |
| `70-surfaces.md` | 690 | 12 | 702 |
| `80-harness-docs.md` | 188 | 13 | 201 |
| total | 1,909 | 106 | 2,015 |

`70-surfaces.md` 14.9 also lists 18 ids disposed in `60-validate-genotype.md` with the place their surface side is
designed; they are not headings there and are not counted twice.

## 5. Items per disposition kind (all 2,015 headings; a combined kind such as `KEEP + TEST` counted under its first kind)

| kind | items |
|---|---|
| FIX | 501 |
| DELETE | 247 |
| NUMBERS-ONLY | 204 |
| XREF | 174 |
| KEEP | 161 |
| UNCAP | 144 |
| FLAG | 143 |
| LABEL-FREE | 135 |
| OPTION-OFF | 111 |
| TEST | 81 |
| SCHEMA | 70 |
| TWIN | 44 |
| total | 2,015 |

## 6. Packages (17; contract 7.1) and the disposition headings that name each

| round | package | spec | headings naming it |
|---|---|---|---|
| 1 | contract | `01-contract.md` | 59 |
| 1 | harness | `80-harness-docs.md` | 74 |
| 2 | core | `10-core.md` | 141 |
| 2 | surfaces-base | `70-surfaces.md` | 121 |
| 3 | tables | `20-tables.md` | 153 |
| 3 | reference | `50-reference-xref.md` | 56 |
| 4 | space | `30-space.md` | 183 |
| 4 | docs | `80-harness-docs.md` | 108 |
| 5 | comparisons | `40-comparisons.md` | 145 |
| 5 | xref | `50-reference-xref.md` | 137 |
| 6 | validate-genotype | `60-validate-genotype.md` | 161 |
| 6 | vault | `70-surfaces.md` | 208 |
| 7 | map | `70-surfaces.md` | 145 |
| 7 | lookups | `70-surfaces.md` | 77 |
| 8 | explorer-data (lands first) | `70-surfaces.md` | 134 |
| 8 | explorer-app | `70-surfaces.md` | 110 |
| 9 | integration | `80-harness-docs.md` | 3 |
| | total | | 2,015 |

A package's spec input is its area file section plus every disposition heading naming it in any area file (contract
8.1 step 1). The first attempt's package explorer-export is split (contract 7.1): its 244 headings now name
explorer-data (134) or explorer-app (110) by the file the finding cites.

## 7. Flag ids (registry parts; distinct ids from the `"id"` entries and the id rows of the flag tables)

| registry part | spec section | flag ids |
|---|---|---|
| `tahoemap/data/flags/core.json` | 10-core 6 | 33 |
| `tahoemap/data/flags/tables.json` | 20-tables 5 | 12 |
| `tahoemap/data/flags/space.json` | 30-space 5 | 4 |
| `tahoemap/data/flags/comparisons.json` | 40-comparisons 5 | 21 |
| `tahoemap/data/flags/reference.json` | 50-reference-xref 7.1 | 10 |
| `tahoemap/data/flags/xref.json` | 50-reference-xref 7.2 | 30 (10 of source `suite_list:*`, written only with `--with-suite-lists`) |
| `tahoemap/data/flags/validate_genotype.json` | 60-validate-genotype 6 | 9 |
| surfaces, harness, docs | 70 11, 80 16 | 0 (they register no flag) |
| total | | 119 |

## 8. Output files named per area (OUT-relative paths and path patterns)

Method: distinct backticked paths in the area file that start with the area's own output folders and end in a file
extension or "/" (legacy units included only where named by path). Arrays listed by name inside a FileSpec table
(for example the `DD_*` arrays of `atlas/effects/`) are counted once with their table's path, so the counts are a
lower bound of the FileSpecs each area declares; `test_contract.schema_complete` checks the exact set on a finished
run (contract 5.2).

| area | output folders | paths named |
|---|---|---|
| contract part | `stages/`, `atlas/effects/keys/`, `run_options.json`, the OUT-top files of COMPLETENESS-6 | 11 |
| core | `hf/`, `atlas/`, `tensor/` | 39 |
| tables | `tables/` | 26 |
| space | `embed/`, `relations/`, `graph/` | 68 |
| comparisons | `comparisons/` | 22 |
| reference, xref | `reference/`, `xref/effects/`, `xref/crossref/`, `xref/info.json`, `xref/README.md` | 45 |
| validate-genotype | `validation/`, `xref/genotype/` | 51 |
| surfaces | `vault/`, `map/`, `explorer/` (declared by pattern: note kinds, data part kinds, meta files) | 6 patterns |
| total | | 268 |

## 9. Real-size figures after the revision (80-harness-docs 13.3)

Sum of final outputs at REAL_DIMS 192.4 GB (+0.25 GB downloads); first-run preflight 192.4 GB (graph bound 198.9 GB;
`--line-dd` 207.6 GB); a rerun needs the old explorer tree (35.4 GB) beside the existing OUT while the swap runs;
largest memory need below 2 GB per stage.
