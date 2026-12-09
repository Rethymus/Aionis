"""scripts.export - terminal-data export package (2026-12-09 monolith split).

Deliberately logic-free: no imports, no side effects here (design 2.1). The
import-time WEB/eq bridge lives in export.common; the sys.path injection
stays in the export_terminal_data facade (design invariant I1)."""
