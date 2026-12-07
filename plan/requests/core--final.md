FROM: core
TARGET FILE: tahoemap/atlas_core.py, tahoemap/tensor.py, tahoemap/tlib.py, tahoemap/stream.py,
  tahoemap/schema_parts/core.py (legacy FileSpecs), tahoemap/cli.py (imports of the deprecated names)
OWNER PACKAGE: core (deletions in its own files once the readers named below have landed); contract (cli)
STATUS: open
ROUND: 2
ITEM: C3.7, C7.2; 10-core 3.11, 4.3, 7.2, 11 ("Requests filed by core")
CHANGE: Delete each deprecated name and legacy unit below once every reader package named with it has landed (round
  9 at the latest), and the cli imports with the contract's final request.
  Deprecated names (module DEPRECATED dicts):
  - atlas_core: EFFECTS_VERSION, cmd_effects (reader cli: contract final); MIN_LINES, MIN_SIG_BETA, PLATE_SCALE_FLAG
    (explorer, tables: explorer-export); NOISE_RNA_RE (embed, query, tables: lookups, the last of space, lookups,
    tables); gene_flags (tables: tables).
  - tensor: AMB_FRAC, measured_mask (direction, tables, vault: explorer-export); E_MIN (vault: vault).
  - tlib: salt_base (direction, direction_view, embed, mechanisms module, query, reference, review/dossier, tables,
    validate, vault, tests/test_direction.py: explorer-export); slot_from_well (tables, vault: vault); fmt_list
    (tables: tables).
  - stream: build, build_local, fetch_metadata, FILE_PLATES (cli: contract final); IN_FLIGHT, _JOB, _stop_pool,
    _tie_children_to_this_process, and the module attributes T and subprocess (tests/test_windows.py: harness
    final). T and subprocess are not listed in stream.DEPRECATED (the bare-name check would count every
    `import subprocess`), but stay importable until then.
  Legacy units (FileSpec definitions starting 'legacy:'):
  - atlas/effects/genes.csv (tables, embed, relations, direction, vault, query, explorer-export, checks, reference)
  - atlas/effects/wells.csv (tables, direction, vault, explorer-export, embed, relations)
  - atlas/effects/drugdose.csv (tables, embed, graph, direction, direction_view, mechanisms module, validate, vault,
    query, explorer-export)
  - atlas/effects/lines.csv (tables, embed, graph, direction, explorer-export, vault, query, checks), with its
    always-empty `drivers` column (vault)
  - atlas/effects/plates.csv (common.read_effects_index, explorer-export)
  - atlas/effects/plate_scale.csv, atlas/effects/failed_wells.csv (explorer-export, tables)
  - atlas/effects/expr_mask.npy, posunc.npy, DD_posunc.npy (tables, direction, embed, explorer-export, checks)
  - atlas/effects/info.json keys min_cells, unreliable_plates, comp_min_cpm, comp_min_genes, pos_clean_z,
    plate_scale_min_wells, method_version (tables, vault, explorer-export)
  - tensor/plate_base.npy (explorer-export), tensor/line_measured.npy (tables, direction, query, explorer-export,
    checks), tensor/info.json keys min_cells, e_min, amb_frac, n_ambient_line_gene_pairs, n_low_count_values
    (tables, vault, explorer-export).
  atlas/effects/complete.json holds no unreliable_plates key (10-core 3.1): readers use exclude_plates.
TEST: integration (round 9): test_contract::legacy_units 0 legacy units of core; deprecated_unused PASS; empty
  DEPRECATED dicts of atlas_core, tensor, tlib, stream.
ANSWER:
