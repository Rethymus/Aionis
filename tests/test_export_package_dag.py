"""Static dependency-direction guard for the scripts/export package (2026-12-09 split, step 12).

Pins the one-way import DAG of ``reports/design/2026-12-09-export-monolith-split.md``
section 2.2 as an executable contract:

- ``export.common`` is the shared sink — nothing in the package may be imported
  BY it; every other package module may depend on it.
- ``panels_*`` import ONLY ``export.common`` — never gitio/runner/cli/shelf and
  never each other (derived panels exchange data through committed JSON via
  ``common._dh_read``, measured zero cross-panel function calls, design 1.5).
- ``gitio`` -> common; ``runner`` -> common + gitio; ``shelf`` -> common + gitio
  (+ the stdlib-only ``ks_sources`` leaf — the round-34 cycle-breaker).
- ``cli`` sits on top (runner + panels + shelf; plus gitio for ``main``'s
  ``_HEAD_READER.close()`` — the wave-4 amendment of the 2.2 table).
- The ``export_terminal_data`` facade re-exports only: no business definitions.
- ``export/__init__.py`` stays logic-free (no imports, no side effects, I3).
- ``export_research_dossier`` / ``export_evidence_html`` are imported lazily
  INSIDE functions (cli) — never at module level (R1: the historical
  dossier<->shelf content-hash cycle must stay dead).

Pure AST over module-level import statements — the package is never imported,
so the guard is hermetic and instant. Failure messages name file:line, the
offending statement, and the allowed set.
"""
from __future__ import annotations

import ast
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
_PACKAGE_DIR = _SCRIPTS / "export"
_FACADE = _SCRIPTS / "export_terminal_data.py"

PANELS = [
    "panels_altdata",
    "panels_filings",
    "panels_health",
    "panels_market",
    "panels_model",
    "panels_picks",
]

# Design 2.2 one-way edge table (allowed package-internal import targets).
ALLOWED: dict[str, set[str]] = {
    "__init__": set(),  # logic-free by design 2.1/I3 — must import nothing
    "common": set(),  # shared sink — external eq bridge only, zero export.* imports
    "gitio": {"common"},
    "runner": {"common", "gitio"},
    "shelf": {"common", "gitio"},  # + external leaf ks_sources (round-34 breaker)
    **{p: {"common"} for p in PANELS},
    # cli -> gitio is the wave-4 amendment: main()'s finally-close consumes
    # _HEAD_READER (design 2.3-4 pins that semantics; hoisting it through
    # runner would create a forwarding alias, forbidden by invariant I5).
    "cli": {"common", "gitio", "runner", "shelf", *PANELS},
    "facade": {"common", "gitio", "runner", "shelf", "cli", *PANELS},  # re-export only
}

# Edges that MUST exist (a module silently losing its upstream is a split
# regression the fingerprint diff alone would catch only at the next export).
REQUIRED: dict[str, set[str]] = {
    "gitio": {"common"},
    "runner": {"common", "gitio"},
    "shelf": {"common", "gitio"},
    "cli": {"runner", "shelf", *PANELS},
    **{p: {"common"} for p in PANELS},
}

# R1: the research-surface scripts stay function-lazy (cli keeps the round-34
# ImportError lesson); no package module may hold them at module level.
LAZY_ONLY = {"export_research_dossier", "export_evidence_html"}

# The 11-module package inventory pinned by the split (step 12 scope).
EXPECTED_MODULES = {
    "__init__",
    "common",
    "gitio",
    "runner",
    "shelf",
    "cli",
    *PANELS,
}


def _role_of(stem: str) -> str:
    return "facade" if stem == "export_terminal_data" else stem


def _module_level_imports(path: Path) -> list[tuple[str, int, str, int]]:
    """(target, lineno, statement text, relative_level) for module-level imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[tuple[str, int, str, int]] = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            stmt = f"from {'.' * node.level}{node.module or ''} import ..."
            found.append((node.module or "", node.lineno, stmt, node.level))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                found.append((alias.name, node.lineno, f"import {alias.name}", 0))
    return found


def _iter_sources() -> list[tuple[str, Path]]:
    """(role, path) for the facade and every package module."""
    pairs: list[tuple[str, Path]] = [("facade", _FACADE)]
    for path in sorted(_PACKAGE_DIR.glob("*.py")):
        pairs.append((_role_of(path.stem), path))
    return pairs


def _internal_target(module_attr: str) -> str | None:
    """'export.common' -> 'common'; non-export.* targets -> None."""
    if module_attr.startswith("export.") and module_attr.count(".") == 1:
        return module_attr.split(".", 1)[1]
    return None


def test_package_inventory_is_the_pinned_eleven_modules() -> None:
    stems = {p.stem for p in _PACKAGE_DIR.glob("*.py")}
    assert stems == EXPECTED_MODULES, (
        f"scripts/export/ module inventory drifted: got {sorted(stems)}, "
        f"expected exactly {sorted(EXPECTED_MODULES)} (design 2.1). "
        "New modules need a design update + ALLOWED/REQUIRED rows here."
    )
    assert _FACADE.exists(), f"facade missing: {_FACADE}"


def test_import_edges_follow_design_2_2_direction() -> None:
    violations: list[str] = []
    for role, path in _iter_sources():
        allowed = ALLOWED.get(role)
        assert allowed is not None, f"unmapped role {role} ({path.name})"
        for target, lineno, stmt, level in _module_level_imports(path):
            if level > 0:
                continue  # relative imports covered by their own test
            internal = _internal_target(target)
            if internal is None:
                continue
            if internal not in allowed:
                violations.append(
                    f"{path.relative_to(_SCRIPTS.parent)}:{lineno}  `{stmt}`  — "
                    f"`{role}` may import only {sorted(allowed)} "
                    f"(design 2.2 one-way table); `{internal}` is not allowed"
                )
    assert not violations, (
        "dependency-direction violations against design 2.2:\n  "
        + "\n  ".join(violations)
    )


def test_panels_import_neither_each_other_nor_upper_layers() -> None:
    # Sharpened restatement of the historical risk: panels_* are leaves over
    # common; runner is parameter-injected (never imports panels); shelf is a
    # panel-level sibling. Any panel->panel / panel->runner / panel->cli /
    # panel->gitio / panel->shelf edge would reintroduce a coupling the
    # fingerprint protocol cannot see statically.
    forbidden_for_panels = {"gitio", "runner", "cli", "shelf", *PANELS}
    violations: list[str] = []
    for panel in PANELS:
        path = _PACKAGE_DIR / f"{panel}.py"
        for target, lineno, stmt, level in _module_level_imports(path):
            if level > 0:
                continue
            internal = _internal_target(target)
            if internal in forbidden_for_panels:
                violations.append(
                    f"scripts/export/{panel}.py:{lineno}  `{stmt}`  — panels_* "
                    f"exchange data ONLY through committed JSON via common._dh_read "
                    f"(design 1.5/2.2); forbidden edge to `{internal}`"
                )
    assert not violations, (
        "cross-panel / upward import edge detected:\n  " + "\n  ".join(violations)
    )


def test_required_edges_are_present() -> None:
    missing: list[str] = []
    for role, required in REQUIRED.items():
        path = _PACKAGE_DIR / f"{role}.py"
        targets = {
            internal
            for target, _, _, level in _module_level_imports(path)
            if level == 0 and (internal := _internal_target(target)) is not None
        }
        for edge in sorted(required - targets):
            missing.append(
                f"scripts/export/{role}.py no longer imports export.{edge} "
                f"(required upstream per design 2.2 — the module was gutted or "
                f"rewired; restore the import)"
            )
    assert not missing, "required upstream edges missing:\n  " + "\n  ".join(missing)


def test_research_scripts_stay_function_lazy() -> None:
    violations: list[str] = []
    for _role, path in _iter_sources():
        for target, lineno, stmt, level in _module_level_imports(path):
            if level == 0 and target in LAZY_ONLY:
                violations.append(
                    f"{path.relative_to(_SCRIPTS.parent)}:{lineno}  `{stmt}`  — "
                    f"research-surface scripts must be imported lazily INSIDE "
                    f"functions only (design 2.2, R1: round-34 dossier<->shelf "
                    f"hash cycle stays dead)"
                )
    assert not violations, (
        "module-level import of a lazy-only research script:\n  "
        + "\n  ".join(violations)
    )


def test_init_stays_logic_free() -> None:
    tree = ast.parse(
        (_PACKAGE_DIR / "__init__.py").read_text(encoding="utf-8"),
        filename=str(_PACKAGE_DIR / "__init__.py"),
    )
    offenders = [
        type(node).__name__
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    assert not offenders, (
        "scripts/export/__init__.py must stay logic-free (design 2.1/I3: no "
        f"imports, no side effects — import-order must remain owned by "
        f"facade -> common); found: {offenders}"
    )


def test_no_relative_imports_in_package_or_facade() -> None:
    # The package resolves through sys.path pointing at scripts/ (facade
    # injection, invariant I1) — relative imports would break the script-path
    # entrypoint (CI `python scripts/export_terminal_data.py`).
    violations: list[str] = []
    for _role, path in _iter_sources():
        for _, lineno, stmt, level in _module_level_imports(path):
            if level > 0:
                violations.append(
                    f"{path.relative_to(_SCRIPTS.parent)}:{lineno}  `{stmt}`  — "
                    f"relative imports are forbidden: the package is resolved "
                    f"via scripts/ on sys.path (absolute `from export.X import` "
                    f"only, invariant I1)"
                )
    assert not violations, "relative import detected:\n  " + "\n  ".join(violations)


def test_facade_is_pure_re_export() -> None:
    # Strangler end state (step 11): the facade defines NOTHING. main(),
    # _run_all_exporters and cli_entry live in export/cli.py; the registration
    # table must never creep back into export_terminal_data.py.
    tree = ast.parse(_FACADE.read_text(encoding="utf-8"), filename=str(_FACADE))
    defined = [
        f"{type(node).__name__} {node.name} (line {node.lineno})"
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    ]
    assert not defined, (
        "facade must be a pure re-export surface (design 2.1/3 step 11): "
        f"business definitions found: {defined}"
    )
    reexports = {
        alias.asname or alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    for must in ("main", "export_knowledge_shelf", "_safe_export", "WEB"):
        assert must in reexports, (
            f"facade re-export table lost `{must}` — CI :339 / ops_local_refresh "
            f":122 / evidence_refresh :80 import these by name from "
            f"export_terminal_data (design 2.3 contract)"
        )


def test_package_graph_is_acyclic() -> None:
    edges: dict[str, set[str]] = {role: set() for role, _ in _iter_sources()}
    for role, path in _iter_sources():
        for target, _lineno, _, level in _module_level_imports(path):
            if level > 0:
                continue
            internal = _internal_target(target)
            if internal is not None and internal in edges:
                edges[role].add(internal)

    # Kahn topological sort; a leftover node means a cycle.
    indegree = {n: 0 for n in edges}
    for _src, dsts in edges.items():
        for dst in dsts:
            indegree[dst] += 1
    queue = sorted(n for n, d in indegree.items() if d == 0)
    order: list[str] = []
    while queue:
        node = queue.pop()
        order.append(node)
        for dst in sorted(edges[node]):
            indegree[dst] -= 1
            if indegree[dst] == 0:
                queue.append(dst)
    assert len(order) == len(edges), (
        "import cycle detected in scripts/export (design 2.2 forbids any "
        f"cycle — round-34 precedent): topological order covered {len(order)}/"
        f"{len(edges)} nodes; stuck nodes: "
        f"{sorted(n for n, d in indegree.items() if d > 0)}; "
        f"edges: { {k: sorted(v) for k, v in edges.items()} }"
    )
