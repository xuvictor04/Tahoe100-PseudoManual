FROM: xref
TARGET FILE: tahoemap/reference.py (`SUITE_RULES`, written to `reference/sources.json["suite_rules"]`)
OWNER PACKAGE: reference
STATUS: applied in amend-r5
ROUND: 5
ITEM: 50-reference-xref 1.2 (every default-on matching rule written for this suite is listed in
  `reference/sources.json["suite_rules"]` with `name`, `kind`, `value`, `e1e107c_source`); review XR-7 of obj/xref
CHANGE: add the record of the default-on rule `pseudogene_name_stem` that xref applies (crossref read-sharing pairs,
  `gene_pairs.pseudogene_name_rule` codes 1 and 3):
  `{"name": "pseudogene_name_stem", "kind": "regex", "value": ["^(.+?)P[0-9]*$", "^(\\S+) pseudogene\\b"],
  "e1e107c_source": "tahoemap/relations.py:374, 376, 428-439, 446-448"}` (the first expression on the HGNC symbol,
  the second on the HGNC name, case ignored; tokens of HGNC locus type 'pseudogene'). The same two expressions are
  `tahoemap.xref_parts.crossref.PSEUDOGENE_NAME_STEM` (registered parameter, written to
  `xref/info.json["parts"]["crossref"]["parameters"]["PSEUDOGENE_NAME_STEM"]` meanwhile); the record's `value` must
  equal that tuple.
TEST: `python3 tests/test_xref.py --out <fixture OUT>` check `suite_rules_listed`: its detail reads
  "pseudogene_name_stem listed in reference/sources.json" (until then it reads "... in xref/info.json parameters only").
ANSWER: amend-r5 (a change with the same effect): tahoemap/reference.py `PSEUDOGENE_RULE` (name, kind regex,
  e1e107c_source as requested, and where the value is defined) and `suite_rules()`, which returns `SUITE_RULES` and the
  record `pseudogene_name_stem` with `value` = the two expressions of `xref_parts.crossref.PSEUDOGENE_NAME_STEM`, read
  when `reference/sources.json["suite_rules"]` is written. The value is not copied into reference.py: a second
  module-level PSEUDOGENE_NAME_STEM failed `test_contract::one_definition` (re-declares the parameter of crossref),
  and reference cannot import crossref at module level (crossref imports reference). Reference VERSION stays 4 (a
  metadata record; an OUT made before shows it after its next reference run). Check: plan/deliveries/amendments.md,
  amend-r5.
