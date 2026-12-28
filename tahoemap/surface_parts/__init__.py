"""Surface parts (contract 6.2, FEASIBILITY-3; 70-surfaces 1.2): the converted readers of the dossier sections.

Each source package whose files a dossier section reads owns `tahoemap/surface_parts/<pkg_module>.py`, new in its own
round, defining `SECTIONS: dict[str, Callable[[str, int, dict], surfaces.Section]]` keyed by the section ids it serves
(out, key of the entity, list sizes -> Section):

    tables             G2 G3 G4 G5 G6 D1 D2 P4 P5 P7 L1 L2 L3 L4 L5 L6
    space              G7 G8 G9 G10 P3 P6 L7
    reference          X1
    xref               X2 X3 X5 X6 X7
    validate-genotype  X4 X8 X9 X10 X10L X11      (X10: of a drug-dose; X10L: of a line)

`section(sid)` returns the part's function when the part module of the section's package exists and the package has
landed (`schema.landed_packages()`), else None; `tahoemap.surfaces` then uses its legacy reader of that section. The
standing request `plan/requests/surfaces-base--final.md` removes the legacy readers once every part exists."""
import importlib
import importlib.util

CONTRACT = "2.0.0"

SERVED = {
    "tables": ("G2", "G3", "G4", "G5", "G6", "D1", "D2", "P4", "P5", "P7", "L1", "L2", "L3", "L4", "L5", "L6"),
    "space": ("G7", "G8", "G9", "G10", "P3", "P6", "L7"),
    "reference": ("X1",),
    "xref": ("X2", "X3", "X5", "X6", "X7"),
    "validate-genotype": ("X4", "X8", "X9", "X10", "X10L", "X11"),
}
SECTION_PACKAGE = {sid: pkg for pkg, sids in SERVED.items() for sid in sids}


def package_of(sid: str) -> str | None:
    """The package whose surface part serves the section id (None: surfaces-base builds it itself)."""
    return SECTION_PACKAGE.get(sid)


def part_module(package: str) -> str:
    return f"{__name__}.{package.replace('-', '_')}"


def part_exists(package: str) -> bool:
    try:
        return importlib.util.find_spec(part_module(package)) is not None
    except (ImportError, ValueError):
        return False


def section(sid: str):
    """The converted reader of a section id: Callable(out, key, n) -> Section, or None (legacy reader)."""
    pkg = package_of(sid)
    if pkg is None or not part_exists(pkg):
        return None
    from tahoemap import schema
    if pkg not in schema.landed_packages():
        return None
    mod = importlib.import_module(part_module(pkg))
    return dict(getattr(mod, "SECTIONS", {}) or {}).get(sid)
