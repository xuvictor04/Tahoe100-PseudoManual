"""Schema part of package reference (50-reference-xref 8.1): the files of the reference stage (2.5), its legacy units
(2.6, definitions starting 'legacy: <readers>'), the download folder, the method parameters (2.3), the `sources`
command (2.8), the label rules of the drug and gene name matches (1.2) and the reference files the stage and the
dossier read through xref_registry."""

from tahoemap.schema import Col, Command, FileSpec, Option, Param, readme_spec
from tahoemap.xref_registry import LabelRule, XrefUse

PACKAGE = "reference"
RD = "reference"
_LEG = "legacy: "

# label rules (1.2): every unit computed with one names it
R_BRACKET = "name_without_bracket_suffix"
R_SALT = "salt_words_removed"
R_CATION = "cation_first"
R_GREEK = "greek_spelt"
R_PARTS = "combination_parts"
R_HGNC = "hgnc_match_steps"
R_GTF_NAME = "gtf_gene_name_match"
R_UNIPROT = "uniprot_gene_name_match"
R_SYMBOL = "symbol_tokens"
R_STRING = "string_protein_placement"
R_ENS = "ensembl_id_choice"
R_CHEMBL = "chembl_name_lookup"
_COORD_RULES = (R_HGNC, R_GTF_NAME, R_ENS)
_UNIPROT_RULES = (R_HGNC, R_UNIPROT)
_DRUG_NAME_RULES = (R_BRACKET, R_SALT, R_CATION, R_GREEK, R_PARTS, R_CHEMBL)


# ----------------------------------------------------------------------------- helpers
def _c(name, dtype, role, definition, **kw):
    return Col(name, dtype, role, definition, **kw)


def _x(name, dtype, definition, **kw):
    """An xref unit: a value copied from a source record or computed from a match to one."""
    return Col(name, dtype, "xref", definition, **kw)


def _cols(name, definition, rule=""):
    """A key list of gene tokens (entity gene, ascending; mapped in variants through the key map)."""
    return Col(name, "list<int32>", "xref", definition, entity="gene", label_rule=rule)


def _lb(name, entity, field, definition, dtype="string", **kw):
    return Col(name, dtype, "label", definition, entity=entity, label_field=field, **kw)


def _st(name, dtype, definition, **kw):
    return Col(name, dtype, "statistic", definition, **kw)


def _rf(name, dtype, definition, **kw):
    return Col(name, dtype, "run_fact", definition, **kw)


def _fs(path, kind, definition, columns, **kw):
    return FileSpec(path=path, stage="reference", package=PACKAGE, kind=kind, definition=definition,
                    columns=tuple(columns), **kw)


def _sym(name, definition, rule=(), key_list=""):
    """A source field holding gene symbols as the source writes them (relabelled with the Tahoe symbols when the
    cache copy is relabelled: mapped through the symbol labels)."""
    return Col(name, "string", "xref", definition, entity="gene", label_field="symbol", key_list=key_list,
               label_rule=rule)


def _ens(name, definition, rule=(), key_list=""):
    return Col(name, "string", "xref", definition, entity="gene", label_field="ensembl_id", key_list=key_list,
               label_rule=rule)


_KEY_COL = Col("col", "int32", "key", "gene index (atlas/effects/keys/genes.parquet col)", entity="gene", order="asc")
_KEY_REF_COL = Col("col", "int32", "key_ref", "gene index (atlas/effects/keys/genes.parquet col)", entity="gene")
_DRUG_RANK = Col("drug_rank", "int32", "key", "drug index (atlas/effects/keys/drugs.parquet drug_rank)",
                 entity="drug", order="asc")
_DRUG_RANK_REF = Col("drug_rank", "int32", "key_ref", "drug index (atlas/effects/keys/drugs.parquet drug_rank)",
                     entity="drug")
_DRUG_REF_ANY = Col("drug_rank", "int32", "key_ref", "drug index of the design; -1 for a drug of the metadata files "
                    "that is not in the design", entity="drug")
_DRUG_LB = _lb("drug", "drug", "drug", "drug label")
META_COLUMNS = ("targets", "moa-broad", "moa-fine", "human-approved", "clinical-trials", "canonical_smiles",
                "pubchem_cid")


def _meta_cols(joined):
    how = "the distinct values of the drug's metadata rows joined with ' || ' (code-point order)" if joined \
        else "the value of the metadata rows of this variant"
    out = []
    for m in META_COLUMNS:
        if m == "targets":
            out.append(_sym(m, f"Tahoe drug metadata column targets, as given ({how})", key_list=", "))
        else:
            out.append(_x(m, "string", f"Tahoe drug metadata column {m}, as given ({how})"))
    return out


# ----------------------------------------------------------------------------- the tables of 2.5
GENES = _fs(f"{RD}/genes.parquet", "parquet",
            "one row per gene token of the key table (zero-read tokens included): the HGNC record, GTF gene row, "
            "UniProt entry and NCBI ids each found by the first matching step, with the step and the counts", [
                _KEY_COL,
                _lb("token_id", "gene", "token_id", "the token's id in Tahoe's gene metadata", dtype="int64"),
                _lb("symbol", "gene", "symbol", "gene symbol of Tahoe's gene metadata (';'-joined when several)",
                    key_list=";", multiset=True),
                _lb("ensembl_ids", "gene", "ensembl_id", "every Ensembl id of the token in the key table, "
                    "code-point order, ';'-joined", key_list=";", multiset=True),
                _st("n_ensembl_ids", "int16", "Ensembl ids of the token", unit="ids"),
                _x("hgnc_id", "string", "HGNC id of the record with the smallest id number among the records of the "
                   "first step that gives any ('' none)", label_rule=R_HGNC),
                _x("hgnc_ids", "string", "every HGNC id of that step, numeric order, ';'-joined", label_rule=R_HGNC),
                _x("n_hgnc_records", "int16", "HGNC records of that step", label_rule=R_HGNC),
                _x("hgnc_matched_by", "int8", "the step: 0 Ensembl id, 1 approved symbol, 2 previous symbol of one "
                   "record, 3 alias symbol of one record, -1 none", label_rule=R_HGNC),
                _x("hgnc_record_n_tokens", "int16", "tokens that take the record hgnc_id (0 when none)",
                   label_rule=R_HGNC),
                _sym("hgnc_symbol", "HGNC approved symbol of the record hgnc_id", rule=R_HGNC),
                _x("hgnc_name", "string", "HGNC name of the record", label_rule=R_HGNC),
                _x("locus_group", "string", "HGNC locus_group of the record", label_rule=R_HGNC),
                _x("locus_type", "string", "HGNC locus_type of the record", label_rule=R_HGNC),
                _x("location", "string", "HGNC location (cytoband) of the record", label_rule=R_HGNC),
                _sym("aliases", "HGNC alias_symbol field of the record, as given", rule=R_HGNC, key_list="|"),
                _sym("prev_symbols", "HGNC prev_symbol field of the record, as given", rule=R_HGNC, key_list="|"),
                _x("gene_groups", "string", "HGNC gene_group field of the record, as given", label_rule=R_HGNC),
                _x("gene_group_ids", "string", "HGNC gene_group_id field of the record, as given",
                   label_rule=R_HGNC),
                _ens("hgnc_ensembl", "HGNC ensembl_gene_id field of the record, as given", rule=R_HGNC),
                _x("hgnc_uniprot", "string", "HGNC uniprot_ids field of the record, as given", label_rule=R_HGNC),
                _x("hgnc_entrez", "string", "HGNC entrez_id field of the record, as given", label_rule=R_HGNC),
                _ens("gtf_gene_id", "gene_id of the GTF gene row giving the coordinates ('' none)",
                     rule=_COORD_RULES),
                _x("chrom", "string", "GTF seqname of that row", label_rule=_COORD_RULES),
                _x("start", "int64", "GTF start of that row (0 none)", label_rule=_COORD_RULES),
                _x("end", "int64", "GTF end of that row (0 none)", label_rule=_COORD_RULES),
                _x("strand", "int8", "GTF strand of that row: +1, -1, 0 none", label_rule=_COORD_RULES),
                _x("biotype", "string", "GTF gene_biotype of that row", label_rule=_COORD_RULES),
                _x("primary_chrom", "bool", "chrom is one of PRIMARY_CHROMS", label_rule=_COORD_RULES),
                _x("coords_matched_by", "int8", "step giving the GTF rows: 0 gene_id among the token's Ensembl ids, "
                   "1 gene_id equal to hgnc_ensembl, 2 gene_name equal to a token symbol, 3 gene_name equal to "
                   "hgnc_symbol, -1 none", label_rule=_COORD_RULES),
                _x("coords_n_candidates", "int16", "GTF gene rows of that step", label_rule=_COORD_RULES),
                _x("gtf_rows_for_gene_id", "int16", "GTF gene rows with the chosen gene_id",
                   label_rule=_COORD_RULES),
                _x("uniprot", "string", "lowest accession (code point) of the first UniProt step that gives any",
                   label_rule=_UNIPROT_RULES),
                _x("uniprot_all", "string", "every accession of every UniProt step, code point, ';'-joined",
                   label_rule=_UNIPROT_RULES),
                _x("uniprot_matched_by", "int8", "UniProt step: 0 xref_hgnc holds hgnc_id, 1 accession in "
                   "hgnc_uniprot, 2 gene_primary equal to a token symbol and unique, -1 none",
                   label_rule=_UNIPROT_RULES),
                _x("protein_name", "string", "the UniProt protein names text before the first ' (' or ' [' at "
                   "bracket depth 0", label_rule=_UNIPROT_RULES),
                _x("protein_names_full", "string", "the UniProt protein names field as given",
                   label_rule=_UNIPROT_RULES),
                _x("function", "string", "UniProt function text without the ECO tags and reference brackets, at "
                   "most FUNCTION_MAX characters (the whole text is function_full)", label_rule=_UNIPROT_RULES),
                _x("function_full", "string", "the UniProt function field as given", label_rule=_UNIPROT_RULES),
                _x("function_chars", "int32", "characters of function_full", label_rule=_UNIPROT_RULES),
                _x("entrez_id", "string", "NCBI GeneID: the HGNC value when present, else the smallest of "
                   "entrez_ids", label_rule=_UNIPROT_RULES),
                _x("entrez_ids", "string", "the HGNC entrez_id and every xref_geneid of the UniProt entry, numeric "
                   "order, distinct, ';'-joined", label_rule=_UNIPROT_RULES),
                _x("n_entrez_ids", "int16", "GeneIDs in entrez_ids", label_rule=_UNIPROT_RULES),
                _x("ncbi_summary", "string", "NCBI gene_summary text of entrez_id, as given",
                   label_rule=_UNIPROT_RULES),
                _x("n_tokens_same_symbol", "int16", "tokens whose Tahoe symbol list holds the token's first symbol",
                   label_rule=R_SYMBOL),
                _c("flag_ids", "string", "flag", "ids of the flags set on the token, ';'-joined (flags.ids_column; "
                   "the core gene flags included)")],
            rows="G", keys=("col",))

TOKEN_IDS = _fs(f"{RD}/token_ensembl_ids.parquet", "parquet",
                "one row per (token, Ensembl id) of the key table with the GTF and HGNC records carrying the id", [
                    Col("col", "int32", "key_ref", "gene index (atlas/effects/keys/genes.parquet col)", entity="gene",
                        order="asc"),
                    _x("position", "int16", "position of the id inside the token's list: the ids of a token in "
                       "code-point order (a label order, rule ensembl_id_choice)", order="asc", label_rule=(R_ENS,)),
                    _lb("ensembl_id", "gene", "ensembl_id", "one Ensembl id of the token"),
                    _x("n_gtf_gene_rows", "int16", "GTF gene rows with this gene_id"),
                    _x("n_hgnc_records", "int16", "approved HGNC records with this ensembl_gene_id"),
                    _st("n_tokens_with_id", "int16", "tokens of the run carrying the same Ensembl id",
                        unit="tokens")],
                keys=("col", "ensembl_id"))

GTF_GENES = _fs(f"{RD}/gtf_genes.parquet", "parquet",
                "every gene row of the Ensembl GTF in file order, with the tokens it reaches", [
                    _x("gtf_row", "int32", "position of the gene row among the GTF gene rows", order="asc"),
                    _ens("gene_id", "GTF gene_id"),
                    _sym("gene_name", "GTF gene_name"),
                    _x("gene_biotype", "string", "GTF gene_biotype"),
                    _x("chrom", "string", "GTF seqname"),
                    _x("start", "int64", "GTF start"),
                    _x("end", "int64", "GTF end"),
                    _x("strand", "int8", "GTF strand: +1, -1, 0"),
                    _x("primary_chrom", "bool", "chrom is one of PRIMARY_CHROMS"),
                    _x("n_rows_same_gene_id", "int16", "GTF gene rows with the same gene_id"),
                    _cols("cols", "tokens carrying the gene_id among their Ensembl ids"),
                    _cols("cols_by_name", "tokens reached by gene_name (symbol_tokens)", rule=R_SYMBOL)],
                keys=("gtf_row",))

SET_INDEX = _fs(f"{RD}/gene_set_index.parquet", "parquet",
                "every gene set of the hallmark GMT, the Reactome GMT and the HGNC gene groups", [
                    _x("set_id", "int32", "rank of (source order, set name in code-point order)", order="asc"),
                    _x("source", "string", "'hallmark', 'reactome' or 'hgnc_group'"),
                    _x("set_name", "string", "the set name as the source writes it"),
                    _x("set_source_id", "string", "Reactome stable id or HGNC group id ('' for hallmark)"),
                    _x("n_listed", "int32", "members listed by the source"),
                    _x("n_present", "int32", "distinct tokens reached by the members", label_rule=(R_SYMBOL, R_HGNC)),
                    _x("n_unplaced", "int32", "members that reach no token", label_rule=(R_SYMBOL, R_HGNC))],
                keys=("set_id",))

SET_MEMBERS = _fs(f"{RD}/gene_set_members.parquet", "parquet",
                  "every listed member of every gene set, with the tokens its symbol reaches", [
                      _x("set_id", "int32", "the set (gene_set_index.parquet)", order="asc"),
                      _x("member_index", "int32", "position of the member in the source line (HGNC groups: record "
                         "order)", order="asc"),
                      _sym("listed_symbol", "the member symbol as listed"),
                      _cols("cols", "tokens reached (symbol_tokens; HGNC groups: tokens matched to the record)",
                            rule=(R_SYMBOL, R_HGNC)),
                      _x("cols_matched_by", "list<int32>", "symbol_tokens code of each token of cols (parallel)",
                         label_rule=(R_SYMBOL, R_HGNC)),
                      _x("placed", "bool", "cols is not empty", label_rule=(R_SYMBOL, R_HGNC))],
                  keys=("set_id", "member_index"))

HGNC_SYMBOLS = _fs(f"{RD}/hgnc_symbols.parquet", "parquet",
                   "every symbol of every approved HGNC record (approved, previous, alias)", [
                       _x("hgnc_id", "string", "HGNC id of the record"),
                       _x("kind", "int8", "0 approved symbol, 1 previous symbol, 2 alias symbol"),
                       _x("position", "int16", "position in the record's field"),
                       _sym("symbol", "the symbol as HGNC writes it"),
                       _x("n_records_same_kind", "int16", "approved records listing the same symbol with the same "
                          "kind"),
                       _x("approved_elsewhere", "bool", "the symbol is the approved symbol of another record"),
                       _cols("cols", "tokens matched to the record (hgnc_match_steps)", rule=R_HGNC)],
                   keys=("hgnc_id", "kind", "position"))

STRING_PROTEINS = _fs(f"{RD}/string_proteins.parquet", "parquet",
                      "every protein of the STRING info file in file order, then the proteins of the links file "
                      "that the info file lacks, with the tokens each reaches", [
                          _x("protein", "int32", "position of the protein in the info file; a protein of the links "
                             "file that the info file lacks follows the info rows, in the order of its first line",
                             order="asc"),
                          _x("string_protein_id", "string", "STRING protein id"),
                          _x("preferred_name", "string", "STRING preferred_name, as given ('' for a protein the info "
                             "file lacks)"),
                          _ens("ensembl_gene_id", "gene_id of the GTF CDS rows with this protein id ('' none)",
                               rule=R_STRING),
                          _cols("cols", "tokens reached: by gene id (placed_by 0), else by preferred_name "
                                "(placed_by 1)", rule=R_STRING),
                          _x("placed_by", "int8", "0 gene id, 1 preferred_name, -1 none", label_rule=R_STRING)],
                      keys=("protein",))

STRING_LINKS = _fs(f"{RD}/string_links.parquet", "parquet",
                   "every STRING link (protein_a < protein_b) with the largest combined_score of its file lines", [
                       _x("protein_a", "int32", "the lower protein index", order="asc"),
                       _x("protein_b", "int32", "the higher protein index", order="asc"),
                       _x("combined_score", "int16", "STRING combined_score (0-1000), largest of the link's lines"),
                       _x("n_directed_rows", "int8", "file lines of the link (1 or 2)")],
                   keys=("protein_a", "protein_b"))

COMPARA_PAIRS = _fs(f"{RD}/compara_pairs.parquet", "parquet",
                    "every human paralogue pair of Ensembl Compara (gene_a < gene_b) with both identities", [
                        _x("gene_a", "string", "the lower Ensembl gene id (code point)", order="asc"),
                        _x("gene_b", "string", "the higher Ensembl gene id", order="asc"),
                        _x("identity_ab", "float32", "identity of the row whose gene_stable_id is gene_a (NaN none)",
                           unit="percent", nullable=True),
                        _x("identity_ba", "float32", "identity of the row whose gene_stable_id is gene_b (NaN none)",
                           unit="percent", nullable=True),
                        _x("homology_types", "string", "distinct homology_type values, code point, '|'-joined"),
                        _x("n_rows", "int16", "Compara rows of the pair"),
                        _cols("cols_a", "tokens with gene_a among their Ensembl ids or as hgnc_ensembl",
                              rule=R_HGNC),
                        _cols("cols_b", "tokens with gene_b among their Ensembl ids or as hgnc_ensembl",
                              rule=R_HGNC)],
                    keys=("gene_a", "gene_b"))

DRUGS = _fs(f"{RD}/drugs.parquet", "parquet",
            "one row per drug of the design (vehicle included): Tahoe's drug metadata as given, the name-rule keys and "
            "the ChEMBL parent chosen by the fixed route order", [
                _DRUG_RANK, _DRUG_LB,
                Col("is_vehicle", "bool", "design", "the drug is the vehicle (the key table's is_vehicle)"),
                *_meta_cols(True),
                _x("n_metadata_rows", "int16", "rows of the metadata files with this drug label"),
                _x("name_without_bracket_suffix", "string", "the label without one trailing bracketed group (the "
                   "label itself when it ends in none)", label_rule=R_BRACKET, entity="drug", label_field="drug"),
                _x("salt_words_removed", "string", "name_without_bracket_suffix without trailing salt words, Greek "
                   "letters spelt out, upper case", label_rule=R_SALT, entity="drug", label_field="drug"),
                _x("cation_first", "string", "'<B> <A>' for a label '<A> (<B>)' with B in CATIONS (null otherwise)",
                   nullable=True, label_rule=R_CATION),
                _x("combination_parts", "string", "the '/'-parts of name_without_bracket_suffix, ';'-joined ('' for "
                   "one part)", label_rule=R_PARTS),
                _x("chembl_parent", "string", "ChEMBL parent id of the first candidate in the choice order ('' none)",
                   label_rule=_DRUG_NAME_RULES),
                _x("chembl_choice_rule", "int8", "route rank of that candidate: 0 full InChIKey, 1 InChIKey first 14 "
                   "characters, 2 + name rule code (-1 none)", label_rule=_DRUG_NAME_RULES),
                _x("n_chembl_candidates", "int16", "candidate rows of the drug (chembl_candidates.parquet)",
                   label_rule=_DRUG_NAME_RULES),
                _x("n_chembl_parents", "int16", "distinct parents among the candidates", label_rule=_DRUG_NAME_RULES),
                _x("chembl_pref_name", "string", "ChEMBL pref_name of chembl_parent", label_rule=_DRUG_NAME_RULES),
                _x("chembl_molecule_type", "string", "ChEMBL molecule_type of chembl_parent",
                   label_rule=_DRUG_NAME_RULES),
                _x("chembl_max_phase", "float32", "ChEMBL max_phase of chembl_parent (NaN none)", nullable=True,
                   label_rule=_DRUG_NAME_RULES),
                _x("inchikey", "string", "InChIKey of the drug's PubChem CID (PubChem; '' none)"),
                _c("flag_ids", "string", "flag", "ids of the flags set on the drug, ';'-joined (flags.ids_column)")],
            rows="DR", keys=("drug_rank",))

META_VARIANTS = _fs(f"{RD}/drug_metadata_variants.parquet", "parquet",
                    "the distinct metadata tuples of each drug (drugs of the files not in the design last, "
                    "drug_rank -1)", [
                        _DRUG_REF_ANY,
                        _x("variant", "int16", "rank of the tuple (code point) inside the drug"),
                        _DRUG_LB, *_meta_cols(False),
                        _x("n_rows", "int16", "metadata rows holding this tuple")],
                    keys=("drug_rank", "variant"))

CANDIDATES = _fs(f"{RD}/chembl_candidates.parquet", "parquet",
                 "every ChEMBL molecule found for a drug, by structure (PubChem CID to InChIKey) or by a name rule, "
                 "in the choice order", [
                     _DRUG_RANK_REF,
                     _x("candidate", "int16", "rank in the choice order (route rank, field, parent id number)",
                        label_rule=_DRUG_NAME_RULES),
                     _x("route", "int8", "0 structure, 1 name", label_rule=_DRUG_NAME_RULES),
                     _x("name_rule", "int8", "name rule code (0 label, 1 name_without_bracket_suffix, 2 "
                        "cation_first, 3 salt words removed; + 4 Greek spelt; 8 combination part; -1 structure)",
                        label_rule=_DRUG_NAME_RULES),
                     _x("field", "int8", "0 pref_name, 1 synonym, 2 full InChIKey, 3 InChIKey first 14 characters",
                        label_rule=_DRUG_NAME_RULES),
                     _x("text", "string", "the looked-up name or InChIKey", label_rule=_DRUG_NAME_RULES,
                        entity="drug", label_field="drug"),
                     _x("molecule_chembl_id", "string", "ChEMBL molecule found", label_rule=_DRUG_NAME_RULES),
                     _x("parent_chembl_id", "string", "its ChEMBL parent", label_rule=_DRUG_NAME_RULES),
                     _x("chosen", "bool", "parent_chembl_id is the drug's chembl_parent", label_rule=_DRUG_NAME_RULES)],
                 keys=("drug_rank", "candidate"), row_rule=R_CHEMBL)

MOLECULES = _fs(f"{RD}/chembl_molecules.parquet", "parquet",
                "every ChEMBL molecule record of the ChEMBL snapshot, by numeric id", [
                    _x("chembl_id", "string", "ChEMBL molecule id"),
                    _x("pref_name", "string", "ChEMBL pref_name", label_rule=R_CHEMBL),
                    _x("molecule_type", "string", "ChEMBL molecule_type"),
                    _x("max_phase", "float32", "ChEMBL max_phase (NaN none)", nullable=True),
                    _x("parent_chembl_id", "string", "ChEMBL parent id (itself for a parent)"),
                    _x("inchikey", "string", "standard InChIKey"),
                    _x("synonyms", "string", "molecule synonyms, '|'-joined ('' when the snapshot holds none)",
                       label_rule=R_CHEMBL),
                    _x("atc_codes", "string", "ATC codes, '|'-joined")],
                keys=("chembl_id",))

def _rec(name, dtype, definition):
    """A record-content column of chembl_drug_targets.parquet: the record a key (drug_rank, record) holds is a record of
    a candidate parent the drug-name rules found, so the column carries those rules (request xref--5)."""
    return _x(name, dtype, definition, label_rule=_DRUG_NAME_RULES)


TARGETS = _fs(f"{RD}/chembl_drug_targets.parquet", "parquet",
              "every ChEMBL action-and-target record of every candidate parent of a drug", [
                  _DRUG_RANK_REF,
                  _x("record", "int16", "rank by (parent order of the choice, ChEMBL mec_id, record position)",
                     label_rule=_DRUG_NAME_RULES),
                  _x("parent_chembl_id", "string", "the candidate parent", label_rule=_DRUG_NAME_RULES),
                  _x("parent_chosen", "bool", "the parent is the drug's chembl_parent", label_rule=_DRUG_NAME_RULES),
                  _rec("mec_id", "int64", "ChEMBL record id (-1 when the snapshot holds none)"),
                  _rec("moa_text", "string", "the record's action text field as ChEMBL gives it"),
                  _rec("action_type", "string", "ChEMBL action_type"),
                  _rec("target_chembl_id", "string", "ChEMBL target id"),
                  _rec("target_pref_name", "string", "ChEMBL target pref_name"),
                  _rec("target_type", "string", "ChEMBL target_type"),
                  _rec("target_organism", "string", "ChEMBL target organism"),
                  _rec("human", "bool", "target_organism is 'Homo sapiens'"),
                  _rec("accessions", "string", "UniProt accessions of the target components, ';'-joined"),
                  _sym("target_symbols", "HGNC approved symbols of those accessions (HGNC uniprot_ids), ';'-joined",
                       rule=R_HGNC, key_list=";"),
                  _cols("target_cols", "tokens reached by target_symbols (symbol_tokens)", rule=(R_SYMBOL, R_HGNC)),
                  _rec("direct_interaction", "string", "ChEMBL direct_interaction as text ('' none)"),
                  _rec("binding_site", "string", "ChEMBL binding site text, as given"),
                  _rec("refs", "string", "every reference of the record, 'type:id', '|'-joined"),
                  _rec("n_refs", "int16", "references of the record")],
              keys=("drug_rank", "record"), row_rule=R_CHEMBL)

_SRC = "sources.*"
_CACHE_RULES = (R_HGNC, R_GTF_NAME, R_CHEMBL)
SOURCES_JSON = _fs(f"{RD}/sources.json", "json",
                   "per source: URL, status, size, sha256 and release; the HGNC record counts, rows per match step, "
                   "the Tahoe metadata columns read and not read, the default-on name rules and the table counts", [
                       _rf("written", "string", "time the file was written (UTC)"),
                       _rf("cache_dir", "string", "the download cache folder of the run"),
                       _x("sources", "json", "one record per source key"),
                       _x(_SRC, "json", "the record of the source key"),
                       _x(f"{_SRC}.url", "string", "source URL"),
                       _rf(f"{_SRC}.file", "string", "path of the cached file", nullable=True),
                       _x(f"{_SRC}.status", "string", "one word of SOURCE_STATUSES"),
                       _x(f"{_SRC}.error", "string", "the reason of a failed or offline status ('' none)"),
                       _rf(f"{_SRC}.downloaded", "string", "time of the download (sidecar)", nullable=True),
                       _rf(f"{_SRC}.requests", "json", "web requests of the fetch that made the ChEMBL snapshot",
                           nullable=True),
                       _rf(f"{_SRC}.requests.*", "float64", "requests of one kind (seconds: duration)"),
                       _x(f"{_SRC}.bytes", "int64", "bytes of the cached file (a file holding Tahoe names, such as "
                          "the GTF or the ChEMBL snapshot, differs with those names)", nullable=True,
                          label_rule=_CACHE_RULES),
                       _x(f"{_SRC}.sha256", "string", "sha256 of the cached file", nullable=True,
                          label_rule=_CACHE_RULES),
                       _x(f"{_SRC}.release", "string", "release stated by the source (null when none is stated)",
                          nullable=True),
                       _x(f"{_SRC}.last_modified", "string", "Last-Modified header of the download", nullable=True),
                       _x(f"{_SRC}.n_rows", "int64", "records read from the file", nullable=True),
                       _x(f"{_SRC}.rows_skipped", "int64", "records of the file not written to a table (counted "
                          "and named, rule A4; the reason in skipped_reason)", nullable=True),
                       _x(f"{_SRC}.skipped_ids", "list<string>", "ids of the records not written (a line's text "
                          "when it has none)"),
                       _x(f"{_SRC}.skipped_ids.*", "string", "one id of a record not written"),
                       _x(f"{_SRC}.skipped_reason", "string", "why the records of rows_skipped are not written ('' "
                          "none)"),
                       _x(f"{_SRC}.proteins_not_in_info", "int64", "string_links: proteins of the links file that "
                          "the info file lacks (string_proteins rows after the info rows)", nullable=True),
                       _x(f"{_SRC}.chembl_release", "string", "ChEMBL release (chembl_db_version) of the snapshot",
                          nullable=True),
                       _x(f"{_SRC}.structure_route", "string", "PubChem step of the ChEMBL snapshot",
                          nullable=True),
                       _x(f"{_SRC}.drugs_covered", "int64", "design drugs whose (label, PubChem CID) the snapshot "
                          "holds", nullable=True, label_rule=R_CHEMBL),
                       _x("hgnc", "json", "HGNC record counts"),
                       _x("hgnc.*", "int64", "HGNC records read, approved, not approved, gene-group records skipped"),
                       _x("hgnc.group_records_skipped_ids", "list<string>", "HGNC ids of the skipped group records"),
                       _x("hgnc.group_records_skipped_ids.*", "string", "one HGNC id"),
                       _x("matched", "json", "rows per match step code, per table"),
                       _x("matched.*", "json", "rows per code of one table"),
                       _x("matched.*.*", "int64", "rows with that code", label_rule=(R_HGNC, R_GTF_NAME, R_UNIPROT,
                                                                                     R_SYMBOL, R_STRING, R_ENS)),
                       _x("tahoe_annotation", "json", "the Tahoe drug metadata files read"),
                       _rf("tahoe_annotation.files", "list<string>", "paths of the metadata files read"),
                       _rf("tahoe_annotation.files.*", "string", "one path"),
                       _x("tahoe_annotation.status", "string", "'read' or 'absent'"),
                       _x("tahoe_annotation.columns_read", "list<string>", "metadata columns read"),
                       _x("tahoe_annotation.columns_read.*", "string", "one column"),
                       _x("tahoe_annotation.columns_absent", "list<string>", "metadata columns asked and absent"),
                       _x("tahoe_annotation.columns_absent.*", "string", "one column"),
                       _x("tahoe_annotation.columns_not_read", "json", "columns never read, with the reason"),
                       _x("tahoe_annotation.columns_not_read.*", "string", "the reason a column is not read"),
                       _rf("tahoe_annotation.pseudobulk", "list<string>", "pseudobulk paths of the file index "
                           "(listed, not read)"),
                       _rf("tahoe_annotation.pseudobulk.*", "string", "one path"),
                       _x("chembl", "json", "the ChEMBL release of the snapshot used"),
                       _x("chembl.release", "string", "chembl_db_version ('' none)"),
                       _x("suite_rules", "json", "the default-on name rules: name, kind, value, e1e107c_source"),
                       _x("suite_rules.*", "json", "one rule record"),
                       _x("suite_rules.*.*", "json", "a field of a rule record"),
                       _x("suite_rules.*.*.*", "json", "an element of a rule's value"),
                       _x("suite_rules.*.*.*.*", "string", "an element of a pair of a rule's value"),
                       _x("summary", "json", "rows per table of the stage"),
                       _x("summary.*", "int64", "rows of the table", label_rule=(R_CHEMBL, R_HGNC, R_SYMBOL)),
                       _c("flags", "json", "flag_tally", "set positions per reference flag id"),
                       _c("flags.*", "int64", "flag_tally", "positions where the flag is set (flags.read_mask)")])

_RECORDS = [_c("parameters.*", "json", "statistic", "the stage's method parameters in force (common.stage_records)"),
            _c("parameters.*.*", "json", "statistic", "an element of a list or dict parameter"),
            _c("parameters.*.*.*", "json", "statistic", "a field of a record of a list parameter (SOURCES), or an "
               "element of an entry of a dict parameter (OUT_BYTES)"),
            _c("flag_thresholds.*.*", "float64", "flag_record", "a flag threshold in effect (flag id, name)",
               nullable=True)]
INFO = _fs(f"{RD}/info.json", "json", "the reference stage's records and row counts", [
    *_RECORDS,
    _x("rows", "json", "rows written per table"),
    _x("rows.*", "int64", "rows of the table", label_rule=(R_CHEMBL, R_HGNC, R_SYMBOL)),
    _rf("minutes", "float64", "minutes the stage ran"),
    _rf("peak_rss_mb", "float64", "peak resident memory of the process", nullable=True),
    _rf("temporaries_left", "list<string>", "temporary files that could not be removed"),
    _rf("temporaries_left.*", "string", "one path")])

DOWNLOADS = _fs(f"{RD}/downloads/*", "bin", "the default download cache: source files, their .meta.json sidecars and "
                "the parsed GTF tables (no file when --reference-cache names a folder outside OUT)",
                [_rf("*", "json", "the bytes of a cached source file")], required=False)

# ----------------------------------------------------------------------------- legacy units (2.6)
_RD_ANN = "validate, vault, html_map, query, explorer, relations, direction"
LEGACY = [
    _fs(f"{RD}/annotations.parquet", "parquet", f"{_LEG}{_RD_ANN}. one row per gene col with the e1e107c columns", [
        Col("col", "int64", "key", f"{_LEG}{_RD_ANN}. gene col", entity="gene", order="asc"),
        Col("symbol", "string", "label", f"{_LEG}{_RD_ANN}. Tahoe symbol", entity="gene", label_field="symbol",
            key_list=";", multiset=True),
        Col("ensembl_id", "string", "label", f"{_LEG}{_RD_ANN}. every Ensembl id of the token, ';'-joined (e1e107c: "
            "one id)", entity="gene", label_field="ensembl_id", key_list=";", multiset=True),
        *[_x(n, "string", f"{_LEG}{_RD_ANN}. genes.parquet {s}", label_rule=_COORD_RULES + (R_UNIPROT,),
             **kw)
          for n, s, kw in (("hgnc_id", "hgnc_id", {}),
                           ("hgnc_symbol", "hgnc_symbol", {"entity": "gene", "label_field": "symbol"}),
                           ("name", "hgnc_name", {}), ("locus_group", "locus_group", {}),
                           ("locus_type", "locus_type", {}), ("location", "location", {}), ("chrom", "chrom", {}))],
        _x("start", "float64", f"{_LEG}{_RD_ANN}. GTF start (NaN none; e1e107c: nullable int64)", nullable=True,
           label_rule=_COORD_RULES),
        _x("end", "float64", f"{_LEG}{_RD_ANN}. GTF end (NaN none; e1e107c: nullable int64)", nullable=True,
           label_rule=_COORD_RULES),
        _x("strand", "string", f"{_LEG}{_RD_ANN}. GTF strand '+', '-' or ''", label_rule=_COORD_RULES),
        _x("biotype", "string", f"{_LEG}{_RD_ANN}. GTF gene_biotype", label_rule=_COORD_RULES),
        _x("aliases", "string", f"{_LEG}{_RD_ANN}. HGNC alias_symbol", label_rule=R_HGNC, entity="gene",
           label_field="symbol", key_list="|"),
        _x("prev_symbols", "string", f"{_LEG}{_RD_ANN}. HGNC prev_symbol", label_rule=R_HGNC, entity="gene",
           label_field="symbol", key_list="|"),
        _x("gene_groups", "string", f"{_LEG}{_RD_ANN}. HGNC gene_group", label_rule=R_HGNC),
        _x("entrez_id", "float64", f"{_LEG}{_RD_ANN}. NCBI GeneID (NaN none; e1e107c: nullable int64)", nullable=True,
           label_rule=_UNIPROT_RULES),
        _x("uniprot", "string", f"{_LEG}{_RD_ANN}. UniProt accession", label_rule=_UNIPROT_RULES),
        _x("protein_name", "string", f"{_LEG}{_RD_ANN}. UniProt protein name", label_rule=_UNIPROT_RULES),
        _x("function", "string", f"{_LEG}{_RD_ANN}. UniProt function text, shortened", label_rule=_UNIPROT_RULES),
        _x("ncbi_summary", "string", f"{_LEG}{_RD_ANN}. NCBI summary", label_rule=_UNIPROT_RULES),
        _x("matched_by", "string", f"{_LEG}{_RD_ANN}. HGNC step word: ensembl_id, symbol, prev_symbol, "
           "alias_symbol, none", label_rule=R_HGNC)], rows="G", keys=("col",)),
    _fs(f"{RD}/gene_sets.parquet", "parquet", f"{_LEG}validate, query, relations. one row per (set, token) of the "
        "sets with SET_MIN to SET_MAX tokens present", [
            _x("source", "string", f"{_LEG}validate, query, relations. hallmark, reactome or hgnc_group"),
            _x("set", "string", f"{_LEG}validate, query, relations. set name"),
            _x("col", "int64", f"{_LEG}validate, query, relations. gene col", entity="gene",
               label_rule=(R_SYMBOL, R_HGNC)),
            _x("symbol", "string", f"{_LEG}validate, query, relations. Tahoe symbol of the col", entity="gene",
               label_field="symbol", key_list=";", multiset=True),
            _x("set_id", "string", f"{_LEG}validate, query, relations. set source id (hallmark: its URL field)"),
            _x("set_size", "int64", f"{_LEG}validate, query, relations. members listed"),
            _x("n_present", "int64", f"{_LEG}validate, query, relations. tokens present",
               label_rule=(R_SYMBOL, R_HGNC))]),
    _fs(f"{RD}/string_pairs.parquet", "parquet", f"{_LEG}validate, relations, html_map. token pairs of placed STRING "
        "links with the largest combined_score, at least STRING_LEGACY_MIN", [
            _x("col_a", "int64", f"{_LEG}validate, relations, html_map. lower gene col", entity="gene",
               label_rule=R_STRING),
            _x("col_b", "int64", f"{_LEG}validate, relations, html_map. higher gene col", entity="gene",
               label_rule=R_STRING),
            _x("score", "int32", f"{_LEG}validate, relations, html_map. largest combined_score",
               label_rule=R_STRING)]),
    _fs(f"{RD}/gene_coords.parquet", "parquet", f"{_LEG}direction, validate. GTF gene rows on PRIMARY_CHROMS", [
        _ens("ensembl_id", f"{_LEG}direction, validate. GTF gene_id"),
        _sym("symbol", f"{_LEG}direction, validate. GTF gene_name"),
        _x("chrom", "string", f"{_LEG}direction, validate. GTF seqname"),
        _x("start", "int64", f"{_LEG}direction, validate. GTF start"),
        _x("end", "int64", f"{_LEG}direction, validate. GTF end"),
        _x("strand", "string", f"{_LEG}direction, validate. GTF strand"),
        _x("biotype", "string", f"{_LEG}direction, validate. GTF gene_biotype")]),
    _fs(f"{RD}/paralogues.parquet", "parquet", f"{_LEG}relations, validate. token pairs of the Compara pairs; "
        "written only when the Compara rows were read, as at e1e107c (relations.read_sharing_source reads the "
        "presence of the file as 'paralogues loaded')", [
        _x("col_a", "int64", f"{_LEG}relations, validate. lower gene col", entity="gene", label_rule=R_HGNC),
        _x("col_b", "int64", f"{_LEG}relations, validate. higher gene col", entity="gene", label_rule=R_HGNC),
        _x("symbol_a", "string", f"{_LEG}relations, validate. Tahoe symbol of col_a", entity="gene",
           label_field="symbol", key_list=";", multiset=True),
        _x("symbol_b", "string", f"{_LEG}relations, validate. Tahoe symbol of col_b", entity="gene",
           label_field="symbol", key_list=";", multiset=True),
        _x("identity", "float32", f"{_LEG}relations, validate. identity on gene a's side", nullable=True,
           label_rule=R_HGNC),
        _x("homology_identity", "float32", f"{_LEG}relations, validate. identity on gene b's side", nullable=True,
           label_rule=R_HGNC),
        _x("homology_type", "string", f"{_LEG}relations, validate. homology_type of the row with the highest "
           "identity", label_rule=R_HGNC)], required=False),
]
_RD_DRUG = "query, validate, vault, html_map, direction, explorer"
_LD = f"{_LEG}{_RD_DRUG}."
_LDR = _DRUG_NAME_RULES + (R_HGNC,)


def _ldx(name, dtype="string", what="", **kw):
    return _x(name, dtype, f"{_LD} {what or name.replace('_', ' ')} (the e1e107c column)", label_rule=_LDR, **kw)


_LDRUG = Col("drug", "string", "label", f"{_LD} drug label", entity="drug", label_field="drug")
LEGACY_DRUG = [
    _fs(f"{RD}/drug_annotations.parquet", "parquet", f"{_LD} one row per drug: Tahoe and ChEMBL fields of the e1e107c "
        "table, the generated-text columns empty", [
            _LDRUG, _ldx("salt_base", what="name_without_bracket_suffix", entity="drug", label_field="drug"),
            Col("tahoe_targets", "string", "xref", f"{_LD} Tahoe targets", entity="gene", label_field="symbol",
                key_list=", "),
            _ldx("tahoe_moa_fine"), _ldx("tahoe_moa_broad"), _ldx("pubchem_cid"), _ldx("inchikey"), _ldx("chembl_id"),
            _ldx("chembl_name"), _ldx("chembl_max_phase", "float64", nullable=True), _ldx("chembl_matched_by"),
            _ldx("chembl_n_mechanisms", "int32", "ChEMBL action records of the molecule"),
            _ldx("chembl_mechanisms", what="ChEMBL action texts"), _ldx("chembl_actions"),
            _ldx("chembl_targets", what="ChEMBL target symbols"), _ldx("chembl_atc"),
            _ldx("mechanism_classes", what="suite classes (empty)"), _ldx("annotation_status", what="empty"),
            _ldx("annotation_alert", what="empty"), _ldx("annotation_note", what="empty")], rows="DR"),
    _fs(f"{RD}/drug_mechanisms.parquet", "parquet", f"{_LD} one row per drug and ChEMBL action record of the e1e107c "
        "table, the direction column empty", [
            _LDRUG, _ldx("chembl_id"), _ldx("mechanism_of_action", what="ChEMBL action text"), _ldx("action_type"),
            _ldx("direction", what="empty"), _ldx("target_chembl_id"), _ldx("target_name"), _ldx("target_type"),
            _ldx("target_organism"),
            Col("target_genes", "string", "xref", f"{_LD} ChEMBL component gene symbols", entity="gene",
                label_field="symbol", key_list=", ", label_rule=_LDR),
            _ldx("n_target_genes", "int32"), _ldx("binding_site"),
            _ldx("direct_interaction", "float64", "ChEMBL direct_interaction (1, 0, null)", nullable=True),
            _ldx("classes", what="suite classes (empty)"), _ldx("refs")], row_rule=R_CHEMBL),
    _fs(f"{RD}/drug_classes.parquet", "parquet", f"{_LD} one row per drug and suite class of the e1e107c table (no "
        "row: the legacy unit holds no suite class)", [
            _LDRUG, _ldx("class"), _ldx("label"), _ldx("effect"), _ldx("poison", "bool"), _ldx("targets"),
            _ldx("verb"), _ldx("source")], row_rule=R_CHEMBL),
]

FILESPECS = [GENES, TOKEN_IDS, GTF_GENES, SET_INDEX, SET_MEMBERS, HGNC_SYMBOLS, STRING_PROTEINS, STRING_LINKS,
             COMPARA_PAIRS, DRUGS, META_VARIANTS, CANDIDATES, MOLECULES, TARGETS, SOURCES_JSON, INFO, DOWNLOADS,
             readme_spec("reference", PACKAGE)] + LEGACY + LEGACY_DRUG


# ----------------------------------------------------------------------------- parameters (2.3)
def _pa(name, definition, unit=""):
    return Param(name, "reference", "tahoemap.reference", name, definition, unit, PACKAGE)


PARAMS = [
    _pa("SOURCES", "source URLs and cached files: HGNC complete set, Ensembl GTF 112, UniProt reviewed human, NCBI "
        "gene_summary, Reactome GMT, MSigDB hallmark 2024.1, STRING 12.0 links and info"),
    _pa("COMPARA", "Ensembl Compara 112 human homologies: URL and the cached file of the human paralogue rows"),
    _pa("CHEMBL_API", "ChEMBL web services base URL"),
    _pa("PUBCHEM_INCHIKEY", "PubChem property URL giving the InChIKey of a CID"),
    _pa("UA", "User-Agent header of every request"),
    _pa("UNIPROT_FIELDS", "UniProt fields requested"),
    _pa("UNIPROT_QUERY", "UniProt query (reviewed human entries)"),
    _pa("COMPARA_KEEP", "Compara columns kept in the cache"),
    _pa("CHEMBL_BATCH", "ids or InChIKeys per ChEMBL request", "ids"),
    _pa("CHEMBL_NAME_BATCH", "names per ChEMBL name request", "names"),
    _pa("CHEMBL_MOL_ONLY", "ChEMBL molecule fields requested"),
    _pa("PRIMARY_CHROMS", "chromosome names counted as primary (the column primary_chrom; no row is left out)"),
    _pa("FUNCTION_MAX", "characters of the shortened UniProt function text in function (whole text: function_full)",
        "characters"),
    _pa("SET_MIN", "legacy unit gene_sets.parquet only: smallest number of tokens present in a set written",
        "tokens"),
    _pa("SET_MAX", "legacy unit gene_sets.parquet only: largest number of tokens present in a set written", "tokens"),
    _pa("STRING_LEGACY_MIN", "legacy unit string_pairs.parquet only: smallest STRING combined_score written"),
    _pa("STRING_BLOCK_ROWS", "STRING link lines per read block (at most)", "lines"),
    _pa("STRING_LINE_BYTES", "text bytes of a STRING links line (the read block's byte size)", "bytes"),
    _pa("STRING_ROW_HOLD", "memory per line of a STRING read block (chunk size and need)", "bytes"),
    _pa("STRING_GZ_BYTES_PER_LINE", "gzip bytes per STRING links line at least: the first size of the key buffer "
        "when the cache sidecar records no line count", "bytes"),
    _pa("COMPARA_BLOCK_ROWS", "Compara rows per block written to the gzip cache while streaming", "rows"),
    _pa("COMPARA_READ_ROWS", "Compara cache rows per read block (at most)", "rows"),
    _pa("COMPARA_LINE_BYTES", "text bytes of a line of the Compara cache (the read block's byte size)", "bytes"),
    _pa("COMPARA_ROW_HOLD", "memory per row of a Compara read block (chunk size and need)", "bytes"),
    _pa("LEGACY_BLOCK_ROWS", "STRING links or Compara pairs per block of the legacy string_pairs and paralogues",
        "rows"),
    _pa("HASH_BLOCK", "bytes per sha256 update while streaming a download", "bytes"),
    _pa("PROGRESS_STEP", "compressed bytes between progress lines of the Compara stream", "bytes"),
    _pa("SOURCE_STATUSES", "the one-word source statuses of sources.json"),
    _pa("NEED_PLAN", "row counts need assumes for a source file not cached or without counts in its sidecar (full "
        "size): HGNC records, GTF genes, UniProt entries, NCBI rows, GMT members, STRING links and proteins, Compara "
        "pairs", "rows"),
    _pa("MEM_BYTES", "memory per unit counted by need (measured on a full synthetic cache, about 15 % added): "
        "libraries, source rows, per gene (held, and at the gene-table peak), gene-set member, STRING line and link, "
        "Compara row and pair, legacy paralogue pair and string_pairs link", "bytes"),
    _pa("OUT_BYTES", "output bytes per unit counted by need, per file: the count it scales with, bytes per unit, "
        "bytes per unit at most (the disk_bound) or None", "bytes"),
    _pa("EMPTY_PARQUET_BYTES", "bytes need counts for an output table without rows (the floor of every table)",
        "bytes"),
    _pa("DOWNLOAD_BYTES_PLAN", "bytes per source assumed by need for a file not yet cached", "bytes"),
    _pa("SALT_WORDS", "trailing words removed by salt_words_removed (case-folded, ',.' stripped)"),
    _pa("CATIONS", "bracketed words read by cation_first"),
    _pa("GREEK", "Greek letters and their spelt names (greek_spelt)"),
    _pa("NAME_RULES", "drug name rules in code order 0-3 (each also Greek spelt: code + 4)"),
]

OPTIONS = [
    Option(flags=("--list",), dest="list_sources",
           kwargs={"action": "store_true",
                   "help": "sources: print only the include patterns of the Tahoe files to download, one per line"},
           result=(), recorded=(), package=PACKAGE, commands=("sources",)),
]

COMMANDS = [Command("sources", "tahoemap.reference", "sources_main",
                    help="list the Tahoe source files: read, not read, optional", writes=False, package=PACKAGE)]

LABEL_RULES = [
    LabelRule(R_BRACKET, "the drug label with one trailing bracketed group removed: re.sub(r'\\s*\\((?:[^()]|"
              "\\([^()]*\\))*\\)\\s*$', '', name).strip() (the e1e107c tlib.salt_base text rule)", PACKAGE),
    LabelRule(R_SALT, "name_without_bracket_suffix, then trailing words of SALT_WORDS (case-folded, ',.' stripped) "
              "removed while more than one word remains, Greek letters spelt out by GREEK, upper case (the e1e107c "
              "`mechanisms.molecule_key`)", PACKAGE),
    LabelRule(R_CATION, "a label '<A> (<B>)' with B in CATIONS read as '<B> <A>'", PACKAGE),
    LabelRule(R_GREEK, "each character of GREEK replaced by its spelt name", PACKAGE),
    LabelRule(R_PARTS, "name_without_bracket_suffix split at '/' into two or more parts", PACKAGE),
    LabelRule(R_HGNC, "token to HGNC records by the first step giving any: Ensembl id, approved symbol, previous "
              "symbol of exactly one approved record, alias symbol of exactly one approved record", PACKAGE),
    LabelRule(R_GTF_NAME, "token to GTF gene rows by gene_name (a token symbol, then hgnc_symbol) when no Ensembl id "
              "matches", PACKAGE),
    LabelRule(R_UNIPROT, "token to UniProt entry by gene_primary (unique among entries) when no HGNC id or HGNC "
              "accession matches", PACKAGE),
    LabelRule(R_SYMBOL, "a gene name to every token carrying it as Tahoe symbol, HGNC approved symbol, or a previous "
              "HGNC symbol of exactly one approved record that is no record's approved symbol", PACKAGE),
    LabelRule(R_STRING, "a STRING protein to tokens through its Ensembl gene (GTF CDS rows), else its preferred name "
              "through symbol_tokens", PACKAGE),
    LabelRule(R_ENS, "Ensembl ids in code-point order: the ids of a token are listed in that order (ensembl_ids, "
              "token_ensembl_ids position), and among the GTF rows of the matching step the lowest gene_id (then the "
              "lowest row) gives chrom to biotype", PACKAGE),
    LabelRule(R_CHEMBL, "ChEMBL molecules looked up by the drug label and its variants by the name rules above",
              PACKAGE),
]

LEGACY_MODULES = ()

# source field and key names holding a word of BANNED_WORDS (RX-C3): ChEMBL fields and the key of drug_classes.json,
# the e1e107c file name of a legacy unit and its table name in the row counts (2.6; deleted by reference--final), and
# a request-count key of the e1e107c ChEMBL snapshot copied into sources.json (requests, as the snapshot holds them)
SOURCE_IDENTIFIERS = ("mechanism_of_action", "mechanism_refs", "mechanism_rules", "drug_mechanisms.parquet",
                      "drug_mechanisms", "chembl mechanisms")

XREF_USES = [
    XrefUse(consumer="tahoemap.reference", reads=("reference/*", "reference/flags/*", "reference/downloads/*"),
            columns=("*",)),
    XrefUse(consumer="tahoemap.surface_parts.reference", reads=("reference/genes.parquet",), columns=("*",)),
]

FLAG_UNIT_WRITERS = {"tahoemap.reference.write_flag_ids"}
