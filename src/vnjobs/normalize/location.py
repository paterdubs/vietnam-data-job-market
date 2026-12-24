"""Read a free-text job location into the provinces it names.

The field mixes bare lists ("HN, HCM"), full postal addresses and several addresses glued
together. Province names are also common street and ward names, so a name only counts when
its position says it is a province. When nothing can be trusted the answer is ``unknown``.

The lookup tables are the CSV seeds that dbt loads, so both sides share one source.
"""

import csv
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from vnjobs import config

UNKNOWN = "unknown"

PROVINCE_SEED = "province_map.csv"
DISTRICT_SEED = "district_map.csv"


@dataclass(frozen=True)
class ProvinceShare:
    """One post-merger province with its share of the posting."""

    province: str
    weight: float
    old_provinces: tuple[str, ...]


_TONE_MARKS = frozenset("\u0300\u0301\u0303\u0309\u0323")


@lru_cache(maxsize=100_000)
def _token_key(token: str) -> str:
    """Move tone marks to the end, so that "hoá" and "hóa" compare equal."""
    decomposed = unicodedata.normalize("NFD", token)
    tones = "".join(sorted(c for c in decomposed if c in _TONE_MARKS))
    base = "".join(c for c in decomposed if c not in _TONE_MARKS)
    return unicodedata.normalize("NFC", base) + tones


@lru_cache(maxsize=100_000)
def _fold(token: str) -> str:
    decomposed = unicodedata.normalize("NFD", token.replace("đ", "d"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


class _Names:
    """Names looked up with diacritics, or without them when the text has none at all."""

    def __init__(self, entries: Iterable[tuple[str, str]]) -> None:
        accented: dict[tuple[str, ...], set[str]] = {}
        folded: dict[tuple[str, ...], set[str]] = {}
        for name, value in entries:
            tokens = _prepare(name).split()
            accented.setdefault(tuple(map(_token_key, tokens)), set()).add(value)
            folded.setdefault(tuple(map(_fold, tokens)), set()).add(value)
        self._accented = accented
        self._folded = folded
        self.longest = max((len(key) for key in folded), default=0)

    def get(self, tokens: tuple[str, ...]) -> frozenset[str]:
        if all(token.isascii() for token in tokens):
            return frozenset(self._folded.get(tokens, ()))
        return frozenset(self._accented.get(tuple(map(_token_key, tokens)), ()))


@dataclass(frozen=True)
class _Tables:
    provinces: _Names
    abbreviations: _Names
    new_of_old: Mapping[str, str]
    districts_by_type: Mapping[str, _Names]
    districts: _Names
    bare_districts: _Names
    town_districts: _Names
    # For each province, the other provinces that have a district of the same name.
    namesake_districts: Mapping[str, frozenset[str]]
    tag_pattern: re.Pattern[str]
    tag_provinces: Mapping[str, str]
    wrap_pattern: re.Pattern[str]
    wrap_provinces: Mapping[str, str]


def _romanised(provinces: list[dict[str, str]]) -> dict[str, str]:
    """Every old province as one source spells it without diacritics, such as "Ha Noi"."""
    names = {
        _fold(row["old_province"].lower()).title(): row["old_province"]
        for row in provinces
        if "." not in row["old_province"] and "–" not in row["old_province"]
    }
    return names | {
        "Ba Ria Vung Tau": "Bà Rịa–Vũng Tàu",
        "Ho Chi Minh City": "TP. Hồ Chí Minh",
    }


def _alternatives(names: Iterable[str]) -> str:
    return "|".join(sorted(map(re.escape, names), key=len, reverse=True))


def _namesake_districts(
    provinces: list[dict[str, str]], districts: _Names
) -> dict[str, frozenset[str]]:
    homes = {}
    for row in provinces:
        name = row["old_province"]
        homes[name] = districts.get(tuple(_prepare(name).split())) - {name}
    return homes


def _read_seed(name: str) -> list[dict[str, str]]:
    path = Path(config.DBT_DIR) / "seeds" / name
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _usable_bare(district: dict[str, str]) -> bool:
    return district["district_type"] == "quận" or district["is_ward_name_elsewhere"] == "false"


@lru_cache(maxsize=1)
def _tables() -> _Tables:
    provinces = _read_seed(PROVINCE_SEED)
    districts = _read_seed(DISTRICT_SEED)
    short = [
        (alias, row["old_province"])
        for row in provinces
        for alias in row["abbreviations"].split("|")
        if alias
    ]
    names = [(row["old_province"], row["old_province"]) for row in provinces] + [
        (alias, row["old_province"])
        for row in provinces
        for alias in row["aliases"].split("|")
        if alias
    ]
    by_type: dict[str, list[tuple[str, str]]] = {}
    for row in districts:
        by_type.setdefault(row["district_type"], []).append((row["district"], row["old_province"]))
    romanised = _romanised(provinces)
    # Inside an address, a name without diacritics in Vietnamese either ("Long An") cannot
    # be told apart from the address itself, so only the others are read as tags there.
    tags = {t: n for t, n in romanised.items() if t != n}
    all_districts = _Names(
        (row["district"], row["old_province"])
        for row in districts
        # Numbered districts mean nothing without the word "district" in front.
        if not row["district"].isdigit()
    )
    return _Tables(
        tag_pattern=re.compile(rf"(?<!\w)(?:{_alternatives(tags)})(?!\w| Highway)"),
        tag_provinces=tags,
        wrap_pattern=re.compile(rf"^\s*({_alternatives(romanised)}) (.*) \1[\s.]*$", re.DOTALL),
        wrap_provinces=romanised,
        provinces=_Names(names + short),
        abbreviations=_Names(short),
        new_of_old={row["old_province"]: row["new_province"] for row in provinces},
        districts_by_type={kind: _Names(rows) for kind, rows in by_type.items()},
        districts=all_districts,
        namesake_districts=_namesake_districts(provinces, all_districts),
        # A rural district that shares its name with a ward elsewhere is usually the ward
        # when written bare, so it has to be announced as "huyện" or "thị xã".
        bare_districts=_Names(
            (row["district"], row["old_province"] if _usable_bare(row) else "")
            for row in districts
            if not row["district"].isdigit()
        ),
        # Only towns and urban districts are divided into wards, never a "huyện".
        town_districts=_Names(
            (row["district"], row["old_province"] if _usable_bare(row) else "")
            for row in districts
            if row["district_type"] != "huyện" and not row["district"].isdigit()
        ),
    )


_INVISIBLE = str.maketrans(dict.fromkeys("\u200b\ufeff\ufffc", " "))
_REWRITES = tuple(
    (re.compile(pattern), replacement)
    for pattern, replacement in (
        (r"\b(tp|tx|tt|kp|q|h|t|p|x|đ)\.", r"\1 "),
        (r"\bbr\s*-\s*vt\b", "brvt"),
        (r"\btt\s*-\s*huế", "tt huế"),
        # A ward and a street of Hà Nội that end in a province name.
        (r"\b(hiệp|hợp) bình phước\b", "phường"),
        (r"\bhiep binh phuoc\b", "phường"),
        (r"\b(ngụy|nguỵ|nguy) (như|nhu) kon ?tum\b", "đường"),
        (r"\btp(hcm|hn)\b", r"tp \1"),
        (r"\b([qp])(\d{1,2})\b", r"\1 \2"),
        (r"\b(quận|q|district) 0(\d)\b", r"\1 \2"),
    )
)


def _prepare(text: str) -> str:
    prepared = unicodedata.normalize("NFC", text).translate(_INVISIBLE).lower()
    for pattern, replacement in _REWRITES:
        prepared = pattern.sub(replacement, prepared)
    return prepared


# Addresses are listed with these; each part is read on its own.
_ENTRIES = re.compile(r"[|;\n•]+|\s/\s")
_SEGMENTS = re.compile(r"[,.:/()\[\]+\-–—_*>!\"=，·#\\]+|&|\bvà\b")

_COUNTRY = re.compile(r"\b(việt nam|viet nam|vietnam|vn)(?=\d*\b)\d*|\b\d{5,6}\b")
_FILLER = frozenset(
    {
        "toàn quốc",
        "toan quoc",
        "toàn khu vực",
        "tất cả các huyện",
        "các tỉnh lân cận",
        "nơi khác",
        "khác",
        "remote",
    }
)

_PROVINCE_PREFIXES = (("thành", "phố"), ("thanh", "pho"), ("tỉnh",), ("tinh",), ("tp",), ("t",))
_PROVINCE_SUFFIXES = frozenset({"city", "province"})
# "cũ" after a name marks the pre-merger province and nothing else.
_AGE_WORDS = frozenset({"cũ", "mới"})

_DISTRICT_PREFIXES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("thành", "phố"), ("thành phố",)),
    (("thanh", "pho"), ("thành phố",)),
    (("thị", "xã"), ("thị xã",)),
    (("thi", "xa"), ("thị xã",)),
    (("quận",), ("quận",)),
    (("quan",), ("quận",)),
    (("huyện",), ("huyện",)),
    (("huyen",), ("huyện",)),
    (("district",), ("quận", "huyện")),
    (("tp",), ("thành phố",)),
    (("tx",), ("thị xã",)),
    (("q",), ("quận",)),
    (("h",), ("huyện",)),
)
_DISTRICT_SUFFIXES = (("district", ("quận", "huyện")), ("city", ("thành phố",)))

# A name right after one of these is a street, ward, hamlet, person or district, so it is
# not the province (or district) that shares its spelling.
_BLOCKING_WORDS = (
    "đường đg đ phố lộ ngõ ngách hẻm kiệt xã x phường p thôn ấp xóm làng chợ cầu ngã trấn tt "
    "quận q huyện h tx "
    # Buildings and shops named after a place.
    "đại cổng tháp mart lottemart "
    # Surnames: streets named after people.
    "nguyễn lê trần phạm phan võ vũ đặng bùi đỗ ngô trịnh lý đinh"
).split()
_BLOCKED = frozenset(_BLOCKING_WORDS) | frozenset(_fold(word) for word in _BLOCKING_WORDS)
_WARD_WORDS = frozenset({"phường", "p", "phuong"})
_AREA_WORDS = frozenset({"vực", "kv"})
# A number before a name is a house number, unless it numbers one of these.
_NUMBERED_UNITS = frozenset({"phường", "p", "quận", "q", "kp", "ấp", "tổ", "lô", "phuong", "ap"})


@dataclass(frozen=True)
class _Found:
    """What one segment names; ``rank`` orders how much the wording can be trusted."""

    provinces: tuple[str, ...] = ()
    rank: int = 0
    # The answer for a shared name when the address also has a ward.
    if_ward: str = ""


_TRAILING, _WHOLE, _MARKED = 1, 2, 3


@dataclass(frozen=True)
class _Segment:
    province: _Found
    district: _Found
    is_filler: bool = False
    has_ward: bool = False

    @property
    def is_name_only(self) -> bool:
        return self.province.rank >= _WHOLE or self.district.rank >= _WHOLE


def _is_blocked(tokens: tuple[str, ...], start: int) -> bool:
    if start == 0:
        return False
    previous = tokens[start - 1]
    if previous.isdigit() or (previous[:1].isdigit() and "/" not in previous):
        return start < 2 or tokens[start - 2] not in _NUMBERED_UNITS
    return previous in _BLOCKED


def _without_echo(tokens: tuple[str, ...]) -> tuple[str, ...]:
    """Drop a romanised copy that follows the name, as in "hà nội ha noi"."""
    for size in range(len(tokens) // 2, 0, -1):
        tail = tokens[-size:]
        if all(t.isascii() for t in tail) and tail == tuple(map(_fold, tokens[-2 * size : -size])):
            return tokens[:-size]
    return tokens


def _whole_province(tokens: tuple[str, ...], tables: _Tables) -> _Found:
    marked = False
    if len(tokens) > 1 and tokens[-1] in _AGE_WORDS:
        marked = tokens[-1] == "cũ"
        tokens = tokens[:-1]
    if len(tokens) > 1 and tokens[-1] in _PROVINCE_SUFFIXES:
        marked, tokens = True, tokens[:-1]
    for prefix in _PROVINCE_PREFIXES:
        if len(tokens) > len(prefix) and tokens[: len(prefix)] == prefix:
            marked, tokens = True, tokens[len(prefix) :]
            break
    tokens = _without_echo(tokens)
    found = tables.provinces.get(tokens)
    if len(found) != 1:
        return _Found()
    marked = marked or bool(tables.abbreviations.get(tokens))
    return _Found(tuple(found), _MARKED if marked else _WHOLE)


def _longest_at(tokens: tuple[str, ...], start: int, names: _Names) -> tuple[frozenset[str], int]:
    for size in range(min(names.longest, len(tokens) - start), 0, -1):
        found = names.get(tokens[start : start + size])
        if found:
            return found, size
    return frozenset(), 0


def _inner_provinces(tokens: tuple[str, ...], tables: _Tables) -> _Found:
    """Find provinces announced by "tỉnh", "TP" or "City", or written as an abbreviation."""
    matches: list[str] = []
    for start in range(len(tokens)):
        for prefix in _PROVINCE_PREFIXES:
            if tokens[start : start + len(prefix)] == prefix:
                found, _ = _longest_at(tokens, start + len(prefix), tables.provinces)
                if len(found) == 1:
                    matches.extend(found)
                break
        if _is_blocked(tokens, start):
            continue
        found, _ = _longest_at(tokens, start, tables.abbreviations)
        if len(found) == 1:
            matches.extend(found)
        found, size = _longest_at(tokens, start, tables.provinces)
        after = tokens[start + size : start + size + 1]
        if len(found) == 1 and after and after[0] in _PROVINCE_SUFFIXES:
            matches.extend(found)
    return _Found(tuple(dict.fromkeys(matches)), _MARKED) if matches else _Found()


def _trailing(tokens: tuple[str, ...], names: _Names) -> frozenset[str]:
    for size in range(min(names.longest, len(tokens) - 1), 0, -1):
        start = len(tokens) - size
        found = names.get(tokens[start:])
        if found:
            return frozenset() if _is_blocked(tokens, start) else found
    return frozenset()


def _province_in(tokens: tuple[str, ...], tables: _Tables) -> _Found:
    whole = _whole_province(tokens, tables)
    if whole.rank:
        return whole
    inner = _inner_provinces(tokens, tables)
    if inner.rank:
        return inner
    found = _trailing(tokens, tables.provinces)
    return _Found(tuple(found), _TRAILING) if len(found) == 1 else _Found()


def _typed_district(
    name: tuple[str, ...], kinds: tuple[str, ...], tables: _Tables
) -> frozenset[str]:
    found: frozenset[str] = frozenset()
    for kind in kinds:
        found |= tables.districts_by_type[kind].get(name)
    # Units change type over time (a town becomes a city), so fall back to the name alone.
    return found or tables.districts.get(name)


def _marked_district(tokens: tuple[str, ...], tables: _Tables) -> _Found | None:
    """Return the last district announced by its type, or ``None`` when there is none."""
    longest = max(names.longest for names in tables.districts_by_type.values())
    result: _Found | None = None
    for start in range(len(tokens)):
        for prefix, kinds in _DISTRICT_PREFIXES:
            after = start + len(prefix)
            if tokens[start:after] != prefix:
                continue
            for size in range(min(longest, len(tokens) - after), 0, -1):
                found = _typed_district(tokens[after : after + size], kinds, tables)
                if found:
                    result = _Found(tuple(found) if len(found) == 1 else (), _MARKED)
                    break
            break
    for suffix, kinds in _DISTRICT_SUFFIXES:
        if len(tokens) > 1 and tokens[-1] == suffix:
            for size in range(min(longest, len(tokens) - 1), 0, -1):
                found = _typed_district(tokens[-1 - size : -1], kinds, tables)
                if found:
                    return _Found(tuple(found) if len(found) == 1 else (), _MARKED)
    return result


def _bare_district(name: tuple[str, ...], rank: int, tables: _Tables) -> _Found:
    """Read a name written without its type; an unusable namesake voids it.

    A name shared between provinces is still recognised as a district name, with no
    province of its own.
    """
    found = tables.bare_districts.get(name)
    usable = bool(found) and "" not in found
    if usable and len(found) == 1:
        return _Found(tuple(found), rank)
    if_ward = ""
    if len(tables.districts.get(name)) > 1:
        towns = tables.town_districts.get(name)
        if len(towns) == 1 and "" not in towns:
            if_ward = next(iter(towns))
    return _Found((), rank, if_ward=if_ward) if usable or if_ward else _Found()


def _trailing_district(tokens: tuple[str, ...], tables: _Tables) -> _Found:
    """Read a district that ends a segment written without commas.

    Only urban districts ("... Linh Tây Thủ Đức") or a name following a ward number are
    safe: elsewhere the last words are usually a street, estate or ward.
    """
    for start in range(1, len(tokens)):
        name = tokens[start:]
        found = _bare_district(name, _TRAILING, tables)
        if not found.rank:
            continue
        after_ward = start >= 2 and tokens[start - 1].isdigit() and tokens[start - 2] in _WARD_WORDS
        if after_ward or tokens[start - 1] in _AREA_WORDS:
            return found
        # A shared name here is often the tail of a ward: "phường Long Bình Tân".
        urban = tables.districts_by_type["quận"].get(name) and found.provinces
        return found if urban and not _is_blocked(tokens, start) else _Found()
    return _Found()


def _district_in(tokens: tuple[str, ...], tables: _Tables) -> _Found:
    marked = _marked_district(tokens, tables)
    if marked is not None:
        return marked
    whole = _bare_district(_without_echo(tokens), _WHOLE, tables)
    return whole if whole.rank else _trailing_district(tokens, tables)


def _has_ward(tokens: tuple[str, ...]) -> bool:
    """Tell whether a ward is written; "P. 901" is a room, not a ward."""
    return any(
        word in _WARD_WORDS | {"ward"} and not (len(after) > 2 and after.isdigit())
        for word, after in zip(tokens, (*tokens[1:], ""), strict=True)
    )


@lru_cache(maxsize=200_000)
def _read_segment(segment: str) -> _Segment:
    cleaned = " ".join(_COUNTRY.sub(" ", segment).split())
    if not cleaned or cleaned in _FILLER:
        return _Segment(_Found(), _Found(), is_filler=True)
    tables = _tables()
    tokens = tuple(cleaned.split())
    return _Segment(
        _province_in(tokens, tables), _district_in(tokens, tables), has_ward=_has_ward(tokens)
    )


def _provinces_of_entry(segments: list[_Segment]) -> list[_Found]:
    provinces = [s.province for s in segments if s.province.rank]
    if not provinces:
        return []
    # A plain list such as "Hải Dương, Hải Phòng": every part is a place name.
    if all(s.is_name_only for s in segments):
        return provinces
    # Inside an address, unannounced names are often streets; only the last one is kept.
    return [found for found in provinces if found.rank == _MARKED] or provinces[-1:]


def _districts_of_entry(segments: list[_Segment]) -> tuple[list[str], int]:
    """Return the provinces of the entry's districts and how explicit they were."""
    has_ward = any(s.has_ward for s in segments)
    districts: list[tuple[str, int]] = []
    for found in (s.district for s in segments):
        names = found.provinces or ((found.if_ward,) if has_ward and found.if_ward else ())
        districts.extend((name, found.rank) for name in names)
    if not districts:
        return [], 0
    # A list of work areas such as "Hồng Bàng, Lê Chân" counts as announced.
    if all(s.district.rank >= _WHOLE for s in segments):
        return [name for name, _ in districts], _MARKED
    best = max(rank for _, rank in districts)
    # Addresses run from small to large, so the last of the most explicit ones wins.
    return [[name for name, rank in districts if rank == best][-1]], best


def _take_tags(entry: str, tables: _Tables) -> tuple[list[str], str]:
    """Split off the cities one source writes, without diacritics, around or between addresses."""
    tags: list[str] = []
    wrapped = tables.wrap_pattern.match(entry)
    if wrapped:
        tags.append(tables.wrap_provinces[wrapped[1]])
        entry = wrapped[2]
    if not entry.isascii():
        tags.extend(tables.tag_provinces[t] for t in tables.tag_pattern.findall(entry))
        entry = tables.tag_pattern.sub(" , ", entry)
    return list(dict.fromkeys(tags)), entry


@dataclass(frozen=True)
class _Entry:
    provinces: tuple[tuple[str, bool], ...]  # name, and whether "tỉnh" or "TP" announced it
    districts: tuple[str, ...] = ()
    district_rank: int = 0


def _read_entry(entry: str) -> _Entry:
    """Return the provinces an entry names and, if its address names none, its districts."""
    tags, address = _take_tags(entry, _tables())
    segments = [_read_segment(part.strip()) for part in _SEGMENTS.split(_prepare(address))]
    segments = [s for s in segments if not s.is_filler]
    named = [
        (name, found.rank == _MARKED)
        for found in _provinces_of_entry(segments)
        for name in found.provinces
    ]
    # A tag is a work location of its own, even when the address names another province.
    provinces = tuple(named + [(tag, True) for tag in tags])
    if named:
        return _Entry(provinces)
    districts, rank = _districts_of_entry(segments)
    return _Entry(provinces, tuple(districts), rank)


def _without_district_namesakes(found: list[str], announced: set[str]) -> list[str]:
    """Read "Bạc Liêu | Hòa Bình" as a province and its own district, not two provinces."""
    homes = _tables().namesake_districts
    return [name for name in found if name in announced or not homes[name] & set(found)]


def _old_provinces(text: str) -> list[str]:
    entries = [_read_entry(e) for e in _ENTRIES.split(unicodedata.normalize("NFC", text))]
    named = any(e.provinces for e in entries)
    marked = any(e.district_rank == _MARKED for e in entries)
    found: list[str] = []
    for entry in entries:
        found.extend(name for name, _ in entry.provinces)
        # Sources repeat an address in a short form, where a ward or street looks like a
        # district. An unannounced district only counts when nothing firmer exists.
        if entry.district_rank == _MARKED or not (named or marked):
            found.extend(entry.districts)
    announced = {name for e in entries for name, is_marked in e.provinces if is_marked}
    return _without_district_namesakes(list(dict.fromkeys(found)), announced)


def parse_location(text: str | None) -> tuple[ProvinceShare, ...]:
    """Return the distinct post-merger provinces of a location, weighted 1/n each.

    Order follows first appearance. The result is one ``unknown`` share when no province or
    unambiguous district can be read.
    """
    old = _old_provinces(text) if text else []
    if not old:
        return (ProvinceShare(UNKNOWN, 1.0, ()),)
    new_of_old = _tables().new_of_old
    grouped: dict[str, list[str]] = {}
    for name in old:
        grouped.setdefault(new_of_old[name], []).append(name)
    weight = 1.0 / len(grouped)
    return tuple(ProvinceShare(new, weight, tuple(names)) for new, names in grouped.items())
