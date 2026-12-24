"""Audit records: a published value, a recomputed value and a verdict.

Tolerances are fixed here, before any result is seen.
"""

from __future__ import annotations

import math

import pandas as pd

MATCH, DIFF, SKIPPED, UNCLEAR = "khớp", "lệch", "không tính lại", "định nghĩa chưa rõ"

# Bootstrap bounds: max(share of the published width, floor in the unit of the number).
CI_WIDTH_SHARE = 0.10
CI_FLOOR = {"pct": 1.0, "money": 0.5, "rate": 0.5, "lift": 0.05, "mae": 0.05}
P_VALUE_TOLERANCE = 0.15

ROWS: list[dict] = []


def parse(text: str) -> tuple[float, int]:
    """A Vietnamese-formatted number and its number of decimals."""
    t = str(text).strip().replace("−", "-").replace("%", "").replace("+", "")
    t = t.replace(".", "")
    decimals = len(t.split(",")[1]) if "," in t else 0
    return float(t.replace(",", ".")), decimals


def add(code, where, desc, published, computed, tol, verdict, note="") -> None:
    ROWS.append(
        {
            "ma": code,
            "noi_cong_bo": where,
            "mo_ta": desc,
            "gia_tri_cong_bo": published,
            "gia_tri_tinh_lai": computed,
            "sai_so_cho_phep": tol,
            "ket_luan": verdict,
            "ghi_chu": note,
        }
    )


def num(code, where, desc, published: str, computed: float, note: str = "") -> None:
    """Exact check: the recomputed value rounds to the published digits."""
    value, decimals = parse(published)
    half = 0.5 * 10**-decimals
    ok = computed is not None and math.isfinite(computed) and abs(computed - value) <= half + 1e-9
    add(
        code,
        where,
        desc,
        published,
        round(float(computed), decimals + 2),
        f"±{half:g}",
        MATCH if ok else DIFF,
        note,
    )


def nums(code, where, desc, published: list[str], computed: list[float], note: str = "") -> None:
    if len(published) != len(computed):
        raise ValueError(f"{code}: {len(published)} published, {len(computed)} computed")
    for i, (p, c) in enumerate(zip(published, computed, strict=True), 1):
        num(f"{code}.{i}", where, desc, p, c, note)


def interval(code, where, desc, low: str, high: str, computed, kind: str, note="") -> None:
    lo, _ = parse(low)
    hi, _ = parse(high)
    tol = max(CI_WIDTH_SHARE * (hi - lo), CI_FLOOR[kind])
    ok = abs(computed[0] - lo) <= tol + 1e-9 and abs(computed[1] - hi) <= tol + 1e-9
    add(
        code,
        where,
        desc,
        f"{low} đến {high}",
        f"{computed[0]:.2f} đến {computed[1]:.2f}",
        f"±{tol:.2f}",
        MATCH if ok else DIFF,
        note or "bootstrap riêng, seed khác",
    )


def text(code, where, desc, published, computed, note="") -> None:
    ok = str(published) == str(computed)
    add(code, where, desc, published, computed, "trùng chữ", MATCH if ok else DIFF, note)


def skipped(code, where, desc, published, note) -> None:
    add(code, where, desc, published, "", "", SKIPPED, note)


def unclear(code, where, desc, published, note) -> None:
    add(code, where, desc, published, "", "", UNCLEAR, note)


def frame() -> pd.DataFrame:
    out = pd.DataFrame(ROWS)
    if out["ma"].duplicated().any():
        raise ValueError(f"duplicate codes: {out.loc[out['ma'].duplicated(), 'ma'].tolist()[:10]}")
    return out
