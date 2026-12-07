"""Schema parts (contract 2.0.0, section 6.1): one module per package, `<package name with - as _>.py`, defining
PACKAGE and any of FILESPECS, INNER_SPECS, AXES, ENTITIES, OPTIONS, PARAMS, COMMANDS, XREF_PARTS, XREF_USES,
LABEL_RULES, LEGACY_MODULES, SOURCE_IDENTIFIERS, FLAG_UNIT_WRITERS. `tahoemap.schema.load()` imports every module of
this folder (sorted by name) and merges them; the existence of a package's part marks the package landed. A part
imports only tahoemap.schema and tahoemap.xref_registry, so importing the schema never imports a stage."""
