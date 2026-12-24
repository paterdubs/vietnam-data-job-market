"""Recompute the published numbers. Run: uv run python reports/audit/run_all.py"""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import checks  # noqa: E402

STEPS = (
    ("control", ("control_table", "traps", "early_signals")),
    ("source_shift", ("mix", "two_ways", "decomposition", "merged_ab", "leave_one_out")),
    ("market", ("b1", "b2", "b3", "b4")),
    ("data_ai", ("structure", "skills", "pairs", "salary", "entry")),
    ("current", ("leave_one_out_current", "fresher_figures")),
    ("one_year", ("one_year",)),
    ("c5", ("premium",)),
    ("roadmap", ("paths", "fresher")),
    ("vietjobs", ("descriptive", "models")),
    ("model", ("counts", "own_model", "reported")),
    ("published", ("tables",)),
    ("web", ("claims",)),
)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    only = sys.argv[1:]
    for module, functions in STEPS:
        if only and module not in only:
            continue
        mod = importlib.import_module(module)
        for name in functions:
            start = time.time()
            getattr(mod, name)()
            print(f"{module}.{name}: {time.time() - start:.0f}s, {len(checks.ROWS)} rows")
    out = checks.frame()
    name = "audit_partial.csv" if only else "audit_results.csv"
    out.to_csv(Path(__file__).parent / name, index=False, encoding="utf-8")
    print(out["ket_luan"].value_counts().to_string())


if __name__ == "__main__":
    main()
