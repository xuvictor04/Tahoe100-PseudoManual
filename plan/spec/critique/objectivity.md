# Critique, lens "objectivity" (label invariance, inert flags, no interpretation, twins, compiled lists)

Scope: `plan/brief.md`, `plan/spec/01-contract.md`, `10-core.md` .. `80-harness-docs.md`, the audits under
`plan/spec/audit/`, and the contract changes the area writers requested. Code claims were checked against e1e107c
(`tahoemap/*.py`, `tests/make_synthetic_tahoe.py`, `docs/DESIGN-review-and-physics.md`).
Severity: blocker = the spec as written cannot pass its own acceptance (contract 9 items 4-5) or hides a violation;
major = a rule (A1-A6, D1-D5, brief 3.6) is broken or untested; minor = a local wording or coverage gap.

Summary of the answers the lens asks for:
- Can a relabelling change a non-flag output? Under the numeric specs, no. Three test-design gaps, though, make the
  label tests fail when nothing is wrong (OBJECTIVITY-1, -2, -4). A failing test invites an ad hoc weakening, which
  would then hide real failures.
- Can a flag change a non-flag output? Not by design. But the stage READMEs and the legends print the thresholds in
  effect in unmarked text (OBJECTIVITY-3). Flags from options and suite lists are never run in inert mode
  (OBJECTIVITY-5). No static check covers mask reads (OBJECTIVITY-13), and the sparse mask modes are undefined
  (OBJECTIVITY-12).
- Interpretive words: method.md (OBJECTIVITY-10) and DESIGN-physics.md (OBJECTIVITY-9) carry them. A permanent
  output key carries one (OBJECTIVITY-14), and the legacy units carry more (OBJECTIVITY-8). The A5 checks cannot see
  identifiers (OBJECTIVITY-7).
- Twins: the brief's twin names are not pinned (OBJECTIVITY-6). zA and DD_Az have no twin, though tables reads one
  (OBJECTIVITY-11).
- Compiled lists on by default: suite-written name patterns and word lists feed default-on xref columns and flags
  (OBJECTIVITY-15).

---------------------------------------------------------------------------------------------------------------------

## OBJECTIVITY-1 — blocker — 80-harness-docs.md 3.2 (variant R, N), 01-contract.md 5.7

Problem. In the source, a line's `cell_line_id` is its Cellosaurus id. The generator reads it from the metadata
(`tests/make_synthetic_tahoe.py:359`: `self.line_id = [first[n]["Cell_ID_Cellosaur"] ...]`), and every join of the
cell-line metadata matches on `Cell_ID_Cellosaur == cell_line_id`. Those joins are:
- core 3.11 `lines.csv` (contract change 11.10);
- tables 1.1 "line labels";
- tables C3 (the `cellosaurus_id` label);
- the genotype part 3.2 (`line_metadata_join`).

Harness 3.2 variant R relabels `cell_line_id` and `cellosaurus_id` as two separate label sets with different
prefixes (`L_` and `CVCL_R`), so the data's `cell_line_id` no longer equals any `Cell_ID_Cellosaur` in the variant.
The contract's variant table (5.7 R) lists only `cell_line_id, cell_name, DepMap id`, so the two specs disagree.
Variant N ("lines: 1-3 capital letters, '-', 1-4 digits") does not say whether one new string goes to both fields.

Consequences in R:
- every label unit read through the join becomes "" in the variant: effects legacy `lines.csv` `cell_name` and
  `Cell_ID_DepMap` from round 2, tables `cell_name` from round 3, and every later copy. These units are role
  `label`, so they are compared after mapping: base "A549" against variant "" is a DIFF;
- the genotype part joins no record, so its units are XREF_LABEL (allowed). R then tests nothing in the genotype
  layer.

Fix. In `tests/relabel_synthetic.py`, `cell_line_id` and `cellosaurus_id` are one label. Variants R, N and K write
the same new string, for example `CVCL_R000003`, to:
- the data column `cell_line_id`;
- the cell-line metadata column `Cell_ID_Cellosaur`;
- every other file that holds the id.

`relabel_map.json` keeps both keys with equal maps. `test_harness::relabel_maps` asserts
`maps.line.cellosaurus_id == maps.line.cell_line_id` for every variant. The contract's 5.7 R row reads
"lines (cell_line_id = Cell_ID_Cellosaur, cell_name, DepMap id)". Add a negative control to harness 2.7: with the
join broken on purpose, tables `cell_name` must be DIFF.

## OBJECTIVITY-2 — blocker — 01-contract.md 2.5, 5.7 (variant D); 10-core.md 3.10; 70-surfaces.md R16, 8.2

Problem. Variant D renames the vehicle label and runs `--vehicle VEH_TF0`. The contract requires "all SAME (that
label mapped)" for every stage. Several units must differ in D, and no spec declares them:
- stamp `options.vehicle`: null in the base, "VEH_TF0" in the variant;
- stamp and `atlas/effects/info.json` `vehicle.rule`: "prefix" against "name";
- `vehicle.value`: "DMSO" against "VEH_TF0". Core 3.10 declares `vehicle` "Lb for `matched`, St otherwise", so
  `rule` and `value` are statistic units, and that is a DIFF;
- the surface texts "vehicle (<rule from vehicle_record>)" (R16). After mapping, VEH_TF0 becomes DMSO_TF, so the
  text "vehicle (name DMSO_TF)" is compared with "vehicle (prefix DMSO)": a DIFF. 70-surfaces 8.2 even expects
  "in variant D the vehicle text names the new vehicle label", which contradicts the SAME rule.

Variant D therefore fails from round 2 (effects). A builder would have to exclude these units ad hoc.

Fix. Add a schema role `option_record` to C5.3 ROLES, for units that hold an option value or the vehicle rule.
Declare with it:
- the stamp keys `options.*` other than those that HD-C4 declares as flags;
- `vehicle.rule` and `vehicle.value` in every stamp and info.json (`vehicle.matched` stays a label, mapped);
- `run_options.json` keys.

Compare rule (C5.6.3) for `option_record`:
- compared in every mode, except that in the variant whose options differ by design (D: `vehicle`; inert
  `min_cells`: `min_cells`) the unit may differ;
- such a difference has status OPTION (counted, listed, not failing) only when the unit's option dest is the one the
  variant changes. Every other difference is a DIFF.

Text surfaces mark the vehicle rule in one fixed form, for example a Markdown line starting `Vehicle:` or an HTML
element of class `tm-option`. `compare_text` gives OPTION on such spans in D and DIFF elsewhere. 70-surfaces 8.2 row
"surfaces-base invariance" then reads "identical after label mapping; the `Vehicle:` line OPTION in D".

## OBJECTIVITY-3 — blocker — 01-contract.md 5.8; 70-surfaces.md R5, 3.2 (`How to read this vault.md`), 4.2 (`stamp`)

Problem. `schema.readme(stage)` writes the stage README with "Parameters and flag thresholds in effect ... as two
tables". The README is `text_rule = "exact"` and declares no `flag_text_marks`. In inert mode `extreme` (thresholds
-1000 x (k+1)) and in mode `min_cells` (`--min-cells 1` / `100000`), the thresholds table differs. Every README of
every converted stage is then a DIFF, from `atlas/effects/README.md` in round 2 on. Contract 9 item 5 cannot pass.

The same holds for:
- the R5 legend lines ("id, rule with the thresholds in effect"), which are not marked as flag text in R5;
- `How to read this vault.md` ("the flag legend of every id ...; the param values");
- the map's `stamp` key "the thresholds in effect of every flag id shown", whose role 4.2 does not give;
- the explorer meta (`d/flags.js` "thresholds in effect").

Fix.
- C5.8: the thresholds table of `schema.readme` gets the header `| Flags: flag id | threshold | value | option |`,
  and every README FileSpec declares `flag_text_marks = (r"(?ms)^## Flag thresholds in effect$.*?(?=^## |\Z)",)`.
  Inert mode removes that section from both sides (C5.6.4).
- 70-surfaces R5: every legend line starts with `Flags:` (Markdown and console) or sits in an element of class
  `tm-flag` (HTML).
- The map `stamp.thresholds` key and the explorer `flags.js` thresholds are declared role `flag_record` in their
  INNER_SPECS.
- Add a negative control to harness 2.7: an inert `extreme` pair of a README that differs only in the thresholds
  section must be SAME.

## OBJECTIVITY-4 — major — 70-surfaces.md R13, 3.2 (`.tahoemap-manifest.json`), 4.2, 6.1; SURFACES-N12

Problem. `surfaces.run_id(out)` hashes the stamps' `(stage, version, contract, options)` plus the key digests. It
is written into:
- the vault manifest;
- the map `stamp`;
- the explorer meta;
- `explorer/manifest.json`.

The stamps' `options` hold `vehicle` (differs in D) and `min_cells` (differs in inert `min_cells`), so `run_id`
differs in variant D and in inert mode `min_cells`. Each surface file that holds it is then a DIFF. SURFACES-N12
claims the opposite ("checked by the invariance runs ..., which compare the vault manifest and the map stamp").

In addition, `.tahoemap-manifest.json` holds `bytes` and `sha256` of every note. These follow the note's text:
- in R, N and K, labels of other lengths change bytes and sha256;
- in inert modes, the `Flags` columns change them.

These values cannot be SAME in any variant except P, S and chunks. No role is declared for them (the 3.2 table gives
none).

Fix.
- Declare `run_id` everywhere with the role `option_record` of OBJECTIVITY-2 (OPTION in D and in inert
  `min_cells`, compared elsewhere).
- Declare the manifests' per-file `bytes` and `sha256` with role `run_fact`, with this definition: "digest of a file
  compared unit by unit elsewhere". The files themselves are compared by their own FileSpecs, so nothing is lost.
- The manifests' `path` values are role `label` with `label_field = "*"` (note paths are built from labels;
  core 11.4).
- Amend SURFACES-N12 to say that `run_id` is SAME in R, N, K, P, S and chunks and OPTION in D and inert
  `min_cells`.

## OBJECTIVITY-5 — major — 80-harness-docs.md 0.3 (BASE_OPTIONS), 6 (`test_inert`); 01-contract.md 4.2 (sources), 5.7 X

Problem. Every inert run uses `BASE_OPTIONS` (`--min-cells 10 --offline --dims 32 --reference-cache ...`), so
these flags are never computed in any inert run:
- flags of source `suite_list:*`: 50-reference-xref 7 lists 8, for example `dd_suite_class_translation` and
  `gene_symbol_matches_noise_rna_pattern`; validate adds more;
- flags of source `option`: `plate_excluded_by_option`, `dd_all_wells_on_excluded_plates` (with
  `--exclude-plates`);
- the `--with-tahoe-de` copy.

Variant X turns `--with-suite-lists` on but compares only the numeric stages. Validate, vault, map and explorer
outputs with suite lists on (R2 blocks) are therefore never checked in inert mode, and never under relabelling.
A suite-list flag that reorders a vault list or a validate row would pass every test. The user's request "Flags
should have no impact" covers these flags too.

Fix. Add to `tests/test_inert.py` a second base with
`BASE_OPTIONS + ["--with-suite-lists", "--with-tahoe-de", "--exclude-plates", <label of plate index 0>]`, run with
modes `blank`, `random:1` and `extreme` against it, block names `test_inert::<mode>:options`.
`flag_units_changed >= 1` is then required among the `suite_list:*` and `option` flag units. Add to
`tests/test_invariance.py` the variant `K:options`: variant K with the same options, compared over every stage, xref
and surfaces included. In K the suite lists are matched by symbol (label rule), so a difference is RULE, never
silent. Both join `required = "integration"`, and the surface packages' acceptance (contract 9 items 4-5) names
them.

## OBJECTIVITY-6 — major — 01-contract.md 1.8 (`TWIN_NAMES`); brief 3.4

Problem. `test_contract.twins` requires "every name in the brief 3.4 list" to be declared once its stage is
converted. The brief list comes from the lost first attempt. Three of its names exist in no area spec and in no
e1e107c module:
- `VPL_lfc_W0`: no `VPL_lfc` unit is written; `tahoemap/tensor.py` writes none;
- `diff_uncorrected`: comparisons names it `D_uncorrected`;
- `rz`: core writes `DDL_lfc_raw` and derives `R_raw`, 10-core 4.2.

The check is therefore either unsatisfiable or rewritten by whoever builds it. Its content, which decides whether
D1 is tested, is not pinned.

Fix. Write `TWIN_NAMES` into contract 1.8 as an explicit table of (brief name, stage, FileSpec unit, `twin_of`):

| brief name | stage | unit | `twin_of` |
|---|---|---|---|
| R_W0 | tensor | `tensor/R_W0.npy` | R |
| DDL_lfc_W0 | tensor | `tensor/DDL_lfc_W0.npy` | DDL_lfc |
| DD_lfc_W0 | effects | `atlas/effects/DD_lfc_W0.npy` | DD_lfc |
| z_unscaled | effects, tensor | `Z_unscaled`, `DD_z_unscaled`, `DDL_z_unscaled` | the scaled array |
| call_unscaled | effects | `DD_call_unscaled` | DD_call |
| q unscaled | effects | `DD_log10_q*_unscaled`, `DD_q*_unscaled` | the scaled array |
| response_uncorrected | comparisons | `gene_line/resp_mean_uncorrected.npy` | resp_mean |
| abundance_uncorrected | effects | `DD_A_uncorrected` | DD_A |
| diff_uncorrected | comparisons | `set_tests_response:D_uncorrected` | D |
| unadjusted twins | comparisons | `level_pairs:r_unadjusted`, `log10_p_unadjusted` | r, log10_p |
| rz / R_raw | tensor | `DDL_lfc_raw` plus the `R_raw` derivation check (10-core 4.2) | DDL_lfc_W0 |

Also add the line "VPL_lfc_W0: dropped; no stage writes a plate-dose x line lfc (brief 3.4 name of the first
attempt)". Add the twin of OBJECTIVITY-11.

## OBJECTIVITY-7 — major — 01-contract.md 1.6, 3.1.1 (`BANNED_WORDS`), 5.2; 50-reference-xref.md 11 (RX-C3); 80-harness-docs.md 11.3

Problem. The A5 checks cannot see identifiers, which are words the user reads in every table header, JSON key and
README row.
1. `BANNED_WORDS` entries are matched with word boundaries, and `_` is a word character. Patterns without a `\w*`
   tail, and any banned word that is not the first part of a snake_case name, never match. Examples written by the
   specs: `unreliable_plates` (core 3.10, `complete.json` and info.json), `abundance_trusted`, `n_dd_up_clean`,
   `n_dd_depleted_clean`, `best_clean_*` (tables 6.2), `line_evidence_clean`, `n_sig_drugdoses_clean`
   (space 2.5.2).
2. `numeric_clean` scans "string cells" and text, not column names or JSON key paths. RX-C3 also skips "backticked
   text, declared column names, FileSpec paths" before matching. Every README row generated by C5.8 puts the column
   name in backticks, so the plain column `clean` (tables 6.2, `drug_effects`, `drug_line_top`) passes too.
3. Integration removes the units marked `legacy:`. Nothing stops a new non-legacy unit from being named
   `is_clean_hit` or `unreliable_plates`; OBJECTIVITY-14 is such a case.
4. `BANNED_WORDS` lacks verdict words that the specs themselves forbid locally: validate 8.1 bans "wild type",
   "presumed", "natural knockout", "raised by" and "lowered by" in validate outputs only.

Fix.
- C3.1.1: add `presum\w*`, `wild[- ]type`, `knock-?out`, `raised by`, `lowered by` to `BANNED_WORDS`.
- C1.6: add `test_contract.identifiers`. For every `Col.name`, JSON key path segment, FileSpec path segment, Param
  name, Option flag and dest, registry id, and every column name found in an output file:
  - split at `_`, `.`, `-`, `/` and lower/upper case changes;
  - match each part, and each pair of adjacent parts joined by a space, against `BANNED_WORDS`.
  - A hit on a unit whose definition starts `legacy:` is LEGACY (FAIL in integration mode). A hit on a source column
    name listed in a part's `SOURCE_IDENTIFIERS` is allowed. Any other hit is a FAIL.
- RX-C3 keeps skipping identifier spans in prose, because the identifiers are checked by this new test instead.

## OBJECTIVITY-8 — minor — 20-tables.md 6.2 (`drug_effects` `pattern_up`, `pattern_down`); 30-space.md 3.5.1 (`evidence`, `reproducible`); contract change C2 of 20-tables.md 11

Problem. Contract change C2 says: "A legacy unit whose e1e107c content would break A1, A2 or A5 in the converted
stage is not written". The tables and space specs apply it only to `BANNED_WORDS` matches, not to meaning. Two
cases are written by converted stages in rounds 3-8:
- `tables/drug_effects.parquet` `pattern_up` and `pattern_down` (role `statistic`) hold the e1e107c
  `tables.PATTERNS` words ("all doses, stronger at high dose", "top dose only", "rises with dose", "inconsistent
  across doses"). These come from thresholds 2.0 / 1.0 / 0.5 (`tables.py:186-187`, `dose_shape_codes`). TABLES-06
  in the same spec says such a code "would grade the same numbers, so none is written".
- relations `evidence` holds "not reproduced" for half_rule_code 0 and -1. That is a verdict text for a NaN half
  cosine.

Integration removes both, but they are written on `finalized` for five rounds. They pass every A5 check, because
no banned word is in them.

Fix. C2 is stated by meaning: a legacy text unit whose values are words chosen by a threshold rule is written with
the neutral value "". The tables 6.2 rows for `pattern_up` and `pattern_down` read: "flag | e1e107c rule not
computed; "" (TABLES-06)". The role is `flag` because the e1e107c readers treat it as a mark. The legacy explorer
reads it with `.get`; C2's fallback applies. The relations 3.5.1 `evidence` row reads: `"half_rule_code <code>"`
(numbers only), or "" for code -1.

## OBJECTIVITY-9 — major — 80-harness-docs.md 11.1 (`docs/DESIGN-physics.md`), REVIEW-DATA-DOCS-161

Problem. `docs/DESIGN-physics.md` is specified as `DESIGN-review-and-physics.md` lines 7-91 "without its 'Probable
direction' block and without BANNED_WORDS". Those lines (checked at e1e107c) also hold:
- interpretive text that no banned word catches:
  - "both arms of a pathway form one cluster" (map 70-surfaces MAP finding at line 2110 removed the same text from
    the map help);
  - "TP53 status ('not recorded (presumed wild type)')";
  - "a drug's card shows its doses, both annotations with the alert";
  - "its strongest raised and lowered genes";
  - "the earlier claim that the maps keep near neighbours faithfully";
  - "⚠ in a spring's tooltip when the relation ... (or is a lineage pair or a read-sharing copy)";
- a real-data result stated as a fact, which 11.1 forbids: "on the published tables 36% on the nodal and signed maps,
  31% spread; chance 0.33%";
- features that the converted map deletes: direction arrows, alerts, grade badges, the "probable direction" side
  panel of line 10, and the evidence filter default.

Removing banned words from these sentences leaves broken text. The removal also keeps descriptions of behaviour that
no longer exists.

Fix. `docs/DESIGN-physics.md` is generated, not copied. It gets the 70-surfaces 4.3 page rules for the physics tabs:
- the forces and their AN-25 formulas and parameters (alphaMin, spring and repulsion constants from the map
  `PARAMS`);
- the sign switch rule (cos < 0 edges as springs or as repulsion);
- the tab list.

Add to `test_docs`:
- `no_banned_words` with the words added in OBJECTIVITY-7;
- a check that DESIGN-physics.md names no deleted map feature ("direction", "arrow", "grade", "alert",
  "annotation");
- a check that no number followed by "%" occurs outside a formula line.

Update REVIEW-DATA-DOCS-161 to match.

## OBJECTIVITY-10 — minor — 80-harness-docs.md 12.3 (`docs/method.md`, "What is and what is not controlled")

Problem. The row text "expression change caused by cell number (not separated)" matches `BANNED_WORDS` `cause[sd]?`
and states a causal reading. `test_docs::no_banned_words` would fail on text that the same spec mandates. "line-
specific noise beyond the per-line scale" reads a variance as noise.

Fix. Change the rows to:
- "| cell number of a line in a well | relative abundance (separate value) | expression values that co-vary with the
  well's cell number (no term for it in the model) |"
- "| line baseline | per-line baseline and per-line z | variance of a line beyond its per-line scale |"

## OBJECTIVITY-11 — major — 10-core.md 3.7, 3.10 (arrays `zA`, `DD_Az`); 20-tables.md 2.5 (`abundance_z_uncorrected`)

Problem. `zA = (A2 - cA) / sqrt(wellvar + VA)` uses:
- the position-corrected abundance `A2 = A - effA`;
- the variance floor `wellvar = max(sA^2 - cvar, (ABUND_VAR_FLOOR x sA)^2)`.

`DD_Az = sum(zA[used]) / sqrt(k)`. Core declares `zA` and `DD_Az` with role statistic and no twin. Tables 2.5,
however, writes `<column>_uncorrected` "for each of the four columns above, the core array its FileSpec marks as
twin". For `abundance_z` (`DD_Az`) no such array exists. That unit is undefined, and the position correction of the
abundance z has no uncorrected twin (D1).

Fix. Core 3.7 adds, after `zA`:
- `(cA0, sA0, _) = robust_center_scale(A, ref)`;
- `wellvar0 = max(sA0^2 - cvar, (ABUND_VAR_FLOOR x sA0)^2)`;
- `zA_uncorrected = (A - cA0) / sqrt(wellvar0 + VA)` (array (well, line), float32, role twin, `twin_of = zA`);
- `DD_Az_uncorrected = sum(zA_uncorrected[used]) / sqrt(k)` ((dd, line), twin of `DD_Az`).

Add both to the 3.10 array table, to the `need()` disk list (2 x N x L x 4 B and D x L x 4 B) and to `TWIN_NAMES`
(OBJECTIVITY-6). Tables 2.5 then writes `abundance_z_uncorrected` from `DD_Az_uncorrected`.

## OBJECTIVITY-12 — minor — 01-contract.md 3.2 (`flags.mask`), 4.6; 30-space.md 3.4.6, contract change CS6

Problem. CS6 lets `flags.write` take the set positions of a (gene, gene_b) level as an index pair. Contract 4.6
defines `mask()` in mode `random:<seed>` as `rng.random(shape) < 0.5` over the level's full shape: G x G =
3,932,920,369 positions at REAL_DIMS, about 31 GB as float64. That is not computable for a sparse level. It would
also set positions that are not rows of `relations/gene_relations.parquet`, where the record fields (n_lines_a, ...,
lineage_p) do not exist. No spec says what `blank`, `random` and `extreme` do for a sparse level. The inert test of
relations at real width (integration) is therefore undefined.

Fix. Change C3.2 to `write(out, flag_id, computed, fields=None, evaluated=None)`. For a sparse level, `evaluated`
is the index pair of every position the rule was evaluated at (here every gene_relations row), sorted by key, and
`computed` is a bool vector over `evaluated`.

`mask()` on a sparse level:
- `blank`: all False;
- `random:<seed>`: `rng.random(len(evaluated)) < 0.5`, with the rng of 4.6 seeded by
  `f"{seed}|{flag_id}|{','.join(level)}|{len(evaluated)}"`;
- `extreme`: unchanged (thresholds path).

Fields are taken from the evaluated rows. Change 4.6 to say the same.

## OBJECTIVITY-13 — minor — 01-contract.md 4.7 (`ft_scan`), 1.4

Problem. The static A3 check covers threshold reads and the e1e107c names (`has_artifact`, `cap_keep`, ...). It does
not cover reading the flag masks themselves:
- `flags.read_mask`, `flags.read_set`, `flags.mask`, `flags.ids_column`;
- a path literal under `*/flags/`;
- a flag-role column of another stage's file (core legacy `drugdose.csv` `flags`, tables legacy `clean`).

A converted module that builds a number from a mask is caught only by `test_inert`, and only when the fixture sets
that flag under the default options (see OBJECTIVITY-5). The space spec (2.2 "dd flags ... flag functions and
flag-role units only") and the tables spec (1.1 "core flags ... for flag-role and legacy units only") state the rule,
but no test enforces it.

Fix. Extend `ft_scan` (C4.7). In a converted module, the following are a FAIL outside a function in
`FLAG_FUNCTIONS` or in the part's new list `FLAG_UNIT_WRITERS` (functions that only write flag-role units, declared
in the schema part):
- a call of `read_mask`, `read_set`, `mask` or `ids_column` of `tahoemap.flags`, by any spelling;
- a string literal containing `/flags/` or ending `_record.parquet`.

Legacy modules give LEGACY.

## OBJECTIVITY-14 — minor — 10-core.md 3.1, 3.10 (`atlas/effects/complete.json`); 01-contract.md 2.7 (`--unreliable-plates`)

Problem. Core writes `atlas/effects/complete.json` as `{"version": 4, "unreliable_plates": [<excluded plate
labels>]}`. 3.10 declares `unreliable_plates` there without the `legacy:` mark: it is "`unreliable_plates` Lb". So
it survives integration, unlike the legacy info.json key of the same name. "unreliable" is in `BANNED_WORDS`, but the
check misses this key (OBJECTIVITY-7). The explorer copies `complete.json` into its meta (`explorer.py:225`, `:366`
at e1e107c), so the user would see the word. The CLI alias `--unreliable-plates` (contract 2.7) also stays in the
help text, which `cli` prints, with no end date.

Fix. In core 3.1 and 3.10, `complete.json` becomes `{"version": 4, "exclude_plates": [...]}` (role label, entity
plate). The only e1e107c reader of `complete.json`, `cli.effects_complete`, reads only `version`. If explorer-export
needs the old key before round 8, declare a second key `unreliable_plates` with `legacy: explorer-export`, so that
`core--final` deletes it. Contract 2.7 adds the alias `--unreliable-plates` to `plan/requests/contract--final.md`
(removed in round 9).

## OBJECTIVITY-15 — major — 50-reference-xref.md 1.2 (LabelRules), 5.1, 5.3, 7 (flags); brief 3.6; audit core.md CORE-35

Problem. Brief 3.6 puts the compiled lists, the proteasome rule and `NAME_PATTERN_RE` (the name-pattern rules) off by
default; "reuse unless a reason is written down" (brief 3). The proteasome and noise-RNA patterns are switched off
(1.3). Other rules of the same kind, written for the suite, stay on by default in the xref layer:
- `name_without_bracket_suffix` (the e1e107c `tlib.salt_base` regex). The audit (CORE-35) itself cites "brief 3.6
  (NAME_PATTERN rules are suite lists)" for it.
- `salt_words_removed` with `SALT_WORDS` (34 words), `cation_first` with `CATIONS` (6), `greek_spelt` with `GREEK`
  (7). These are word lists compiled for the suite (`mechanisms.py:43-49`).
- `pseudogene_name_stem`, including the e1e107c one-digit stem regex `^(.{5,}?)([0-9])$` (rule 2), and
  `readthrough_name_parts`.

They feed default-on xref columns:
- `drug_pairs.same_name_without_bracket_suffix`, `same_salt_words_removed`, and `same_molecule` (fallback
  `same_salt_words_removed`);
- `gene_pairs.pseudogene_name_rule`, `readthrough_name_rule`, and the row set of `read_sharing_pairs.parquet`.

They also feed default-on flags with source `xref:crossref`: `pair_pseudogene_or_readthrough_name_rule`,
`dd_pair_same_bracket_base_cos_lt_nsig_ge` and `dd_pair_same_bracket_base_nsig_ratio_ge` (the e1e107c salt-form
alerts). The spec gives no reason for keeping them on.

Fix.
- The heuristic pair rules move behind `--with-suite-lists`, with source `suite_list:name_rules`:
  - pseudogene rule 2 (the one-digit stem);
  - `readthrough_name_parts`;
  - the columns `same_name_without_bracket_suffix` and `same_salt_words_removed`, and `same_molecule` code 1;
  - the three flags above.
- Two things stay on by default: ChEMBL candidate routes by name variants (they add candidate rows, each labelled
  with its rule in `reference/chembl_candidates.parquet`, and the choice ranks the structure routes first), and
  pseudogene rules 1 and 3 (HGNC "pseudogene" name text). `reference/sources.json` then gets a key
  `suite_rules` listing each default-on rule with its regex or word list verbatim and the e1e107c source line, and
  the README of `reference/` names them.
- `test_contract.lists_off_on` checks that, with the option off, no `suite_list:name_rules` unit or flag exists.
- Add a line to 80-harness-docs 15 (defaults in force): "suite name rules: off; matching rules for source records:
  on, listed in sources.json".
