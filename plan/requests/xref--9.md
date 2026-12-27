FROM: xref
TARGET FILE: tahoemap/reference.py (`SUITE_RULES`, written to `reference/sources.json["suite_rules"]`)
OWNER PACKAGE: reference
STATUS: open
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
ANSWER:
