"""Skill path suggestions, rebuilt from section 8.3 of the design and roadmap_notes.md."""

from __future__ import annotations

from itertools import combinations
from math import ceil

import checks as c
import numpy as np
import pandas as pd
from common import ALL, PUBLISHED, ROLES, D, clusters, weights

DOC = "reports/results/roadmap_notes.md"
FRESHER = "reports/fresher_data_2026.md"
GROUPS = [ALL, *ROLES]
PROFILES = {
    "none": [],
    "excel": ["Excel"],
    "excel_sql": ["Excel", "SQL"],
    "python_sql": ["Python", "SQL"],
    "sql_powerbi_excel": ["SQL", "Power BI", "Excel"],
}


# The "9 common skills" behind the 46 profiles, as listed in the notes. Before the list was added,
# a search over 31 frequent skills found this as the only set reproducing the 30 table figures.
COMMON_NINE = [
    "Python",
    "SQL",
    "Machine Learning",
    "Power BI",
    "AWS",
    "Tableau",
    "Excel",
    "Java",
    "C++",
]


class Pool:
    """Eligible postings of one role under one scenario."""

    def __init__(self, role=ALL, threshold=0.6, min_skills=3, generic=False, keep=None):
        a, s = D.ai, D.skills
        if not generic:
            s = s.drop(columns=D.skill_info.loc[D.skill_info["is_generic"], "skill"])
        k = s.sum(axis=1).to_numpy()
        mask = k >= min_skills
        if role != ALL:
            mask &= (a["role"] == role).to_numpy()
        if keep is not None:
            mask &= keep
        self.names = np.array(s.columns)
        # Generic skills may count in the denominator but are never suggested.
        self.generic = np.isin(self.names, ["AI", "NoSQL"])
        self.m = s.to_numpy(np.float64)[mask]
        self.need = np.array([ceil(threshold * v - 1e-9) for v in k[mask]], float)
        self.cid = a["cid"].to_numpy()[mask]
        self.n = int(mask.sum())

    def vector(self, held):
        return np.isin(self.names, held)

    def matched(self, have) -> int:
        return int((self.need - self.m @ have <= 0).sum())

    def step(self, have, min_gain, w=None):
        """Index of the next skill, or None when nothing helps."""
        w = np.ones(self.n) if w is None else w
        deficit = self.need - self.m @ have
        gain = (w * (deficit == 1)) @ self.m
        progress = (w * np.where(deficit > 0, 1 / np.maximum(deficit, 1), 0)) @ self.m
        mentions = w @ self.m
        free = ~have & ~self.generic & (progress > 0)
        if not free.any():
            return None
        progress = np.round(progress, 9)
        idx = np.flatnonzero(free)
        top = gain[idx].max()
        if top >= min_gain * w.sum() and top > 0:
            key = lambda i: (-gain[i], -progress[i], -mentions[i], self.names[i])  # noqa: E731
        else:
            key = lambda i: (-progress[i], -mentions[i], self.names[i])  # noqa: E731
        return min(idx, key=key)

    def path(self, held, steps=3, min_gain=0.05, w=None):
        have = self.vector(held)
        out = []
        for _ in range(steps):
            i = self.step(have, min_gain, w)
            if i is None:
                break
            have = have.copy()
            have[i] = True
            out.append((str(self.names[i]), self.matched(have)))
        return out

    def popular(self, held, steps=3):
        mentions = self.m.sum(0)
        have = self.vector(held)
        order = sorted(np.flatnonzero(~have), key=lambda i: (-mentions[i], self.names[i]))
        out = []
        for i in order[:steps]:
            have = have.copy()
            have[i] = True
            out.append((str(self.names[i]), self.matched(have)))
        return out

    def best_triple(self, held) -> int:
        deficit = self.need - self.m @ self.vector(held)
        cand = np.flatnonzero(~self.vector(held) & (self.m.sum(0) > 0))
        m = self.m[:, cand].astype(np.float32)
        best = 0.0
        for a, b in combinations(range(len(cand)), 2):
            left = deficit - m[:, a] - m[:, b]
            third = (left == 1).astype(np.float32) @ m
            third[[a, b]] = 0
            best = max(best, float((left <= 0).sum() + third.max()))
        return int(best)


def scenario_pool(role, scenario):
    a = D.ai
    kwargs = {}
    if scenario.startswith("threshold"):
        kwargs["threshold"] = int(scenario[-2:]) / 100
    elif scenario.startswith("drop_"):
        kwargs["keep"] = (a["grp"] != scenario[-1]).to_numpy()
    elif scenario == "only_2026":
        kwargs["keep"] = (a["year"] == 2026).to_numpy()
    elif scenario.startswith("min_skills"):
        kwargs["min_skills"] = int(scenario[-1])
    elif scenario == "count_generic":
        kwargs["generic"] = True
    elif scenario == "entry_only":
        kwargs["keep"] = a["is_entry_level"].to_numpy()
    return Pool(role, **kwargs)


def paths() -> None:
    pools = {r: Pool(r) for r in GROUPS}
    for role, pub in (
        (ALL, "833"),
        ("Data Analyst", "244"),
        ("Data Engineer", "148"),
        ("Data Scientist", "85"),
        ("AI/ML Engineer", "322"),
    ):
        c.num(f"R.n.{role}", DOC, f"Tin xét được, {role}", pub, pools[role].n)
    for role, pub in (("BI", "20"), ("Database Administrator", "14")):
        c.num(f"R.n.{role}", DOC, f"Tin xét được, {role}", pub, Pool(role).n)
    comparisons(pools)
    scenarios(pools)
    stability(pools)
    horizons(pools)


def comparisons(pools) -> None:
    same_first = same_set = more = equal = less = 0
    totals = np.zeros(3, int)
    for role, pool in pools.items():
        for name, held in PROFILES.items():
            mine, pop = pool.path(held), pool.popular(held)
            same_first += mine[0][0] == pop[0][0]
            same_set += {x for x, _ in mine} == {x for x, _ in pop}
            end, other = mine[-1][1], pop[-1][1]
            more, equal, less = more + (end > other), equal + (end == other), less + (end < other)
            old = pool.path(held, min_gain=0.0)[-1][1]
            best = pool.best_triple(held)
            totals += (end, old, best)
            if role == ALL and name == "none":
                c.nums(
                    "R.worst",
                    DOC,
                    "Chưa biết gì, mọi vị trí: lộ trình so với tốt nhất",
                    ["25", "54"],
                    [end, best],
                )
    for code, pub, got in (
        ("first", "18", same_first),
        ("set", "13", same_set),
        ("more", "8", more),
        ("equal", "17", equal),
        ("less", "0", less),
    ):
        c.num(f"R.base.{code}", DOC, f"So với phổ biến (25 trường hợp): {code}", pub, got)
    c.nums(
        "R.base.total",
        DOC,
        "Tổng lượt tin phù hợp: lộ trình, luật cũ, tốt nhất",
        ["912", "1.004", "1.032"],
        list(totals),
    )


def scenarios(pools) -> None:
    names = [
        "threshold_50",
        "threshold_70",
        "drop_C",
        "only_2026",
        "min_skills_2",
        "min_skills_4",
        "count_generic",
        "entry_only",
        "min_gain_0",
        "min_gain_3",
        "min_gain_10",
    ]
    base = {(r, p): pools[r].path(h) for r in GROUPS for p, h in PROFILES.items()}
    res = {}
    for scenario in names:
        for role in GROUPS:
            gain = 0.05
            if scenario.startswith("min_gain"):
                gain, pool = int(scenario.split("_")[-1]) / 100, pools[role]
            else:
                pool = scenario_pool(role, scenario)
            if pool.n < 30:
                continue
            for name, held in PROFILES.items():
                got = pool.path(held, min_gain=gain)
                res[scenario, role, name] = (
                    bool(got) and got[0][0] == base[role, name][0][0],
                    {x for x, _ in got} == {x for x, _ in base[role, name]},
                )

    def tally(select):
        chosen = [v for k, v in res.items() if select(k)]
        return len(chosen), sum(v[0] for v in chosen), sum(v[1] for v in chosen)

    for scenario, idx, pub, total in (
        ("threshold_50", 2, "18", "25"),
        ("threshold_70", 2, "23", "25"),
        ("min_gain_0", 2, "10", "25"),
        ("min_gain_3", 2, "21", "25"),
        ("min_gain_10", 2, "24", "25"),
        ("drop_C", 1, "9", "15"),
        ("only_2026", 1, "20", "25"),
        ("min_skills_2", 1, "22", "25"),
        ("min_skills_4", 1, "19", "25"),
        ("count_generic", 1, "21", "25"),
    ):
        got = tally(lambda k, s=scenario: k[0] == s)
        kind = "kỹ năng đầu" if idx == 1 else "cả bộ ba"
        c.num(f"R.sc.{scenario}", DOC, f"{scenario}: giữ {kind}", pub, got[idx])
        c.num(f"R.sc.{scenario}.cases", DOC, f"{scenario}: số trường hợp", total, got[0])
    da = tally(lambda k: k[1] == "Data Analyst")
    c.nums(
        "R.da.55",
        DOC,
        "Data Analyst: kỹ năng đầu giữ / số trường hợp độ nhạy",
        ["44", "55"],
        [da[1], da[0]],
    )
    sql = all(pool_first(s) == "SQL" for s in names)
    c.text("R.da.none", DOC, "Chưa biết gì (DA): SQL đứng đầu ở mọi kịch bản", "True", str(sql))
    bi = Pool("Data Analyst", keep=(D.ai["grp"] != "C").to_numpy())
    c.num("R.da.boC.n", DOC, "Bỏ C: tin Data Analyst xét được", "39", bi.n)
    c.num(
        "R.da.generic.n",
        DOC,
        "Tính cả AI/NoSQL: tin DA xét được",
        "248",
        Pool("Data Analyst", generic=True).n,
    )


def pool_first(scenario) -> str:
    gain = 0.05
    if scenario.startswith("min_gain"):
        gain, pool = int(scenario.split("_")[-1]) / 100, Pool("Data Analyst")
    else:
        pool = scenario_pool("Data Analyst", scenario)
    return pool.path([], min_gain=gain)[0][0]


def stability(pools, reps: int = 1000) -> None:
    pub = pd.read_csv(PUBLISHED / "roadmap_stability.csv").set_index(["role", "profile"])
    first, triple = {}, {}
    for role, pool in pools.items():
        codes, n = clusters(pool.cid)
        w = weights(n, reps)
        for name, held in PROFILES.items():
            base = [x for x, _ in pool.path(held)]
            got = [
                [x for x, _ in pool.path(held, w=w[codes, j].astype(float))] for j in range(reps)
            ]
            first[role, name] = float(np.mean([g[0] == base[0] for g in got]))
            triple[role, name] = float(np.mean([set(g) == set(base) for g in got]))
    off = [
        k
        for k in first
        if abs(first[k] - pub.loc[k, "share_same_first"]) > 0.05
        or abs(triple[k] - pub.loc[k, "share_same_set"]) > 0.05
    ]
    c.num(
        "R.stab.table",
        "data/published/roadmap_stability.csv",
        "Số ô hồ sơ (trên 25) lệch quá 5 điểm % so với bootstrap riêng",
        "0",
        len(off),
        "; ".join(f"{r}/{p}" for r, p in off),
    )
    for code, role, pubv, f in (
        ("DA.min", "Data Analyst", "83,8", min),
        ("DA.max", "Data Analyst", "100,0", max),
        ("DE.min", "Data Engineer", "95,4", min),
        ("AI.min", "AI/ML Engineer", "98,9", min),
        ("DS.min", "Data Scientist", "55,1", min),
    ):
        got = 100 * f(v for k, v in first.items() if k[0] == role)
        c.add(
            f"R.stab.{code}",
            DOC,
            f"Kỹ năng đầu giữ nguyên (%), {role} {f.__name__}",
            pubv,
            round(got, 1),
            "±3",
            c.MATCH if abs(got - c.parse(pubv)[0]) <= 3 else c.DIFF,
            "bootstrap 1.000 lần, seed khác",
        )


def horizons(pools) -> None:
    nine = COMMON_NINE
    profiles = [[]] + [[x] for x in nine] + [list(p) for p in combinations(nine, 2)]
    note = "9 kỹ năng theo ghi chú: " + ", ".join(nine)
    published = {
        "Data Analyst": ("3.450", "3.450", "2.873", "6.394", "6.394", "6.308"),
        "Data Engineer": ("148", "226", "148", "832", "751", "707"),
        "Data Scientist": ("231", "201", "231", "828", "619", "685"),
        "AI/ML Engineer": ("355", "384", "282", "2.497", "2.102", "2.342"),
        ALL: ("3.141", "3.484", "1.860", "7.112", "7.196", "3.548"),
    }
    for role, values in published.items():
        pool = pools[role]
        got = []
        for steps in (3, 6):
            got.append(sum(pool.path(p, steps)[-1][1] for p in profiles))
            got.append(sum(pool.path(p, steps, 0.0)[-1][1] for p in profiles))
            got.append(sum(pool.popular(p, steps)[-1][1] for p in profiles))
        names = ("3 mới", "3 cũ", "3 phổ biến", "6 mới", "6 cũ", "6 phổ biến")
        for i, (name, pubv, val) in enumerate(zip(names, values, got, strict=True)):
            c.num(f"R.hz.{role}.{i}", DOC, f"46 hồ sơ, {role}, {name}", pubv, val, note)
    for role in ("Data Engineer", "Data Scientist"):
        pool = pools[role]
        same = all(pool.path(p)[-1][1] == pool.popular(p)[-1][1] for p in profiles)
        c.text(
            f"R.hz.same.{role}",
            DOC,
            f"Ba bước đầu {role} bằng cách phổ biến ở 46 hồ sơ",
            "True",
            str(same),
        )
    for role, steps, gain, pubv in (
        ("Data Engineer", 6, 0.03, "865"),
        ("Data Scientist", 6, 0.03, "698"),
    ):
        val = sum(pools[role].path(p, steps, gain)[-1][1] for p in profiles)
        c.num(f"R.hz3.{role}", DOC, f"Mức 3%, 6 bước, {role}", pubv, val)


def fresher() -> None:
    pool = Pool("Data Analyst")
    w = FRESHER
    c.num("F.n", w, "Tin DA xét được", "244", pool.n)
    mine, pop = pool.path([]), pool.popular([])
    c.text(
        "F.path",
        w,
        "Chưa biết gì: lộ trình",
        "SQL > Excel > Power BI",
        " > ".join(x for x, _ in mine),
    )
    c.num("F.path.end", w, "Đáp ứng sau 3 bước", "53", mine[-1][1])
    c.text(
        "F.pop",
        w,
        "Ba kỹ năng được nhắc nhiều nhất",
        "SQL > Power BI > Python",
        " > ".join(x for x, _ in pop),
    )
    c.num("F.pop.end", w, "Đáp ứng của bộ phổ biến", "21", pop[-1][1])
    c.num("F.sql", w, "Chỉ SQL", "0", pool.matched(pool.vector(["SQL"])))
    c.num("F.have", w, "Có Excel, SQL", "16", pool.matched(pool.vector(["Excel", "SQL"])))
    path = pool.path(["Excel", "SQL"])
    c.text(
        "F.path2",
        w,
        "Đã có Excel, SQL: lộ trình",
        "Power BI > Tableau > Python",
        " > ".join(x for x, _ in path),
    )
    c.nums("F.path2.n", w, "Đáp ứng từng bước", ["53", "74", "100"], [n for _, n in path])
    rest = Pool("Data Analyst", keep=(D.ai["grp"] != "C").to_numpy())
    c.num("F.boC.n", w, "Bỏ nhóm chiếm phần lớn: tin xét được", "39", rest.n)
    alt = [x for x, _ in rest.path(["Excel", "SQL"])]
    c.text("F.boC.change", w, "Bỏ nhóm C thì gợi ý đổi", "True", str(alt != [x for x, _ in path]))
