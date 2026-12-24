"""Raw data joined to the extractor output, loaded once, plus the statistics used everywhere."""

from __future__ import annotations

import json
from functools import cached_property
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import sparse

ROOT = Path(__file__).resolve().parents[2]
RAW = (ROOT / "data/raw/tinix.parquet").as_posix()
ENRICH = (ROOT / "data/interim/enrich").as_posix()
PUBLISHED = ROOT / "data/published"
RESULTS = ROOT / "reports/results"
SEED = 7  # deliberately not the project's seed
REPS = 2000
USD_VND = 26388
BANDS = ["Không yêu cầu hoặc dưới 1 năm", "1 năm", "2 năm", "3-4 năm", "5 năm trở lên"]
ROLES = ["Data Analyst", "AI/ML Engineer", "Data Engineer", "Data Scientist"]
ALL = "Tất cả Data/AI"

# Source group and de-duplication exactly as written in section 4 of the design.
BASE_SQL = f"""
with raw as (
  select id, year,
    case when regexp_matches(salary, '^\\d{{1,3}}(\\.\\d{{3}})+ - \\d{{1,3}}(\\.\\d{{3}})+ VND$')
           or salary = '0 VND' then 'A'
         when contains(salary, 'VND MONTH') then 'B' else 'C' end as grp,
    lower(trim(coalesce(company_name, ''))) as company,
    lower(trim(coalesce(job_title, ''))) as title,
    md5(coalesce(job_description, '')) as desc_hash,
    experience_level, job_industry, salary,
    regexp_matches(coalesce(requirements, ''), '[\\p{{L}}\\p{{N}}]') as has_req
  from '{RAW}'
)
select *, min(id) over w = id as kept, count(*) over w as copies
from raw window w as (partition by year, company, title, desc_hash)
"""


class Data:
    @cached_property
    def con(self):
        con = duckdb.connect()
        con.execute("set threads=4")
        con.execute("set memory_limit='4GB'")
        return con

    @cached_property
    def raw(self) -> pd.DataFrame:
        return self.con.sql(BASE_SQL).df()

    @cached_property
    def p(self) -> pd.DataFrame:
        """One row per de-duplicated posting with the extractor's fields."""
        enr = self.con.sql(f"select * from '{ENRICH}/posting_enrichment.parquet'").df()
        kept = self.raw[self.raw["kept"]]
        # A fixed order keeps ties and bootstrap draws identical from run to run.
        p = kept.merge(enr, on="id", how="left", validate="1:1")
        p = p.sort_values("id").reset_index(drop=True)
        if len(enr) != len(kept) or p["salary_status"].isna().any():
            raise ValueError("extractor output does not cover exactly the de-duplicated ids")
        p["cid"] = np.where(p["company"] == "", "id:" + p["id"].astype(str), p["company"])
        p["cid"] = pd.factorize(p["cid"])[0]
        ok = (p["salary_status"] == "ok") & (p["salary_period"] == "month")
        p["pay_ok"] = ok & (p["is_one_sided"] == False)  # noqa: E712
        rate = np.where(p["salary_currency"] == "USD", USD_VND, 1)
        geo = np.sqrt(p["salary_min"].astype(float) * p["salary_max"].astype(float))
        p["pay"] = np.where(p["pay_ok"], geo * rate / 1e6, np.nan)
        p["pay_mid"] = np.where(
            p["pay_ok"], (p["salary_min"] + p["salary_max"]) / 2 * rate / 1e6, np.nan
        )
        low = p["experience_min"].astype(float)
        band = np.select([low < 1, low < 2, low < 3, low < 5, low >= 5], BANDS, default="không rõ")
        p["band"] = band
        p["data_ai"] = p["role"] != "Khác"
        p["trend"] = (p["grp"] == "A") & p["year"].between(2022, 2025)
        p["current"] = p["year"] >= 2025
        for col in (
            "is_entry_level",
            "entry_from_experience",
            "entry_from_title",
            "entry_from_job_type",
        ):
            p[col] = p[col].astype(bool)
        return p

    @cached_property
    def prov(self) -> pd.DataFrame:
        return self.con.sql(
            f"select id, province, weight from '{ENRICH}/posting_province.parquet'"
        ).df()

    @cached_property
    def skill_info(self) -> pd.DataFrame:
        return self.con.sql(f"select * from '{ENRICH}/skill.parquet'").df()

    @cached_property
    def ai(self) -> pd.DataFrame:
        """Current Data/AI postings."""
        p = self.p
        return p[p["current"] & p["data_ai"]].sort_values("id").reset_index(drop=True)

    @cached_property
    def skills(self) -> pd.DataFrame:
        """posting x skill (boolean) for current Data/AI postings, in the order of `ai`."""
        ids = self.ai[["id"]]
        self.con.register("ai_ids", ids)
        long = self.con.sql(
            f"select s.id, s.skill from '{ENRICH}/posting_skill.parquet' s join ai_ids using (id)"
        ).df()
        wide = pd.crosstab(long["id"], long["skill"]).astype(bool)
        cols = sorted(self.skill_info["skill"])
        return wide.reindex(index=ids["id"], columns=cols, fill_value=False).reset_index(drop=True)

    @cached_property
    def price(self) -> dict[int, float]:
        doc = json.loads((ROOT / "data/raw/cpi_vnm.json").read_text(encoding="utf-8"))
        rate = {int(r["date"]): r["value"] for r in doc[1]}
        index = {2022: 100.0}
        for year in (2023, 2024, 2025):
            index[year] = index[year - 1] * (1 + rate[year] / 100)
        return index


D = Data()

_WEIGHTS: dict[tuple[int, int], np.ndarray] = {}


def weights(n_clusters: int, reps: int = REPS) -> np.ndarray:
    """clusters x reps multiplicities of a cluster bootstrap."""
    key = (n_clusters, reps)
    if key not in _WEIGHTS:
        rng = np.random.default_rng(SEED)
        out = np.empty((n_clusters, reps), dtype=np.uint8)
        for j in range(reps):
            draws = rng.integers(0, n_clusters, n_clusters)
            out[:, j] = np.minimum(np.bincount(draws, minlength=n_clusters), 255)
        if len(_WEIGHTS) > 3:
            _WEIGHTS.clear()
        _WEIGHTS[key] = out
    return _WEIGHTS[key]


def clusters(cid) -> tuple[np.ndarray, int]:
    codes, uniques = pd.factorize(np.asarray(cid))
    return codes, len(uniques)


def boot_sums(cid, values: np.ndarray, reps: int = REPS) -> np.ndarray:
    """reps x k bootstrap totals of the per-posting columns `values` (n x k)."""
    codes, n = clusters(cid)
    values = np.asarray(values, dtype=float).reshape(len(codes), -1)
    per = np.zeros((n, values.shape[1]))
    np.add.at(per, codes, values)
    w = weights(n, reps)
    return np.vstack([w[:, i : i + 250].T.astype(float) @ per for i in range(0, reps, 250)])


def pct_ci(samples: np.ndarray) -> tuple[float, float]:
    lo, hi = np.nanpercentile(samples, [2.5, 97.5])
    return float(lo), float(hi)


def boot_quantile(cid, values, reps: int = REPS, keep=None) -> np.ndarray:
    """Bootstrap medians; `keep` masks rows while resampling over all of `cid`."""
    codes, n = clusters(cid)
    values = np.asarray(values, dtype=float)
    if keep is None:
        keep = np.ones(len(values), bool)
    uniq, inv = np.unique(values[keep], return_inverse=True)
    m = sparse.csr_matrix((np.ones(len(inv)), (inv, codes[keep])), shape=(len(uniq), n))
    w = weights(n, reps)
    out = []
    for i in range(0, reps, 100):
        cum = np.cumsum(m @ w[:, i : i + 100].astype(float), axis=0)
        for col in cum.T:
            half = col[-1] / 2
            a = uniq[np.searchsorted(col, half, "left")]
            b = uniq[min(np.searchsorted(col, half, "right"), len(uniq) - 1)]
            out.append((a + b) / 2)
    return np.array(out)


def wilson(k: float, n: float) -> tuple[float, float]:
    z = 1.959964
    share = k / n
    centre = (share + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * (centre - half), 100 * (centre + half)


def share(mask) -> float:
    return 100 * float(np.mean(np.asarray(mask, dtype=float)))


def boot_share_ci(cid, hit, base=None) -> tuple[float, float]:
    """Company-bootstrap interval (percent) of mean(hit) over the rows in `base`."""
    hit = np.asarray(hit, float)
    base = np.ones(len(hit)) if base is None else np.asarray(base, float)
    s = boot_sums(cid, np.c_[hit * base, base])
    return pct_ci(100 * s[:, 0] / s[:, 1])


def boot_diff_ci(cid, hit_a, base_a, hit_b, base_b) -> tuple[float, float]:
    cols = np.c_[
        np.asarray(hit_a, float) * base_a, base_a, np.asarray(hit_b, float) * base_b, base_b
    ]
    s = boot_sums(cid, cols)
    return pct_ci(100 * (s[:, 0] / s[:, 1] - s[:, 2] / s[:, 3]))
