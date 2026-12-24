"""Find the hard skills named in a piece of Vietnamese or English job posting text.

The spellings and their context rules live in ``taxonomy.yaml``. All spellings are compiled into
two trie-shaped patterns (with and without case), so the running time stays close to linear in the
length of the text. Callers should pass the description and the requirements only: job titles and
benefit sections are not evidence that a skill is needed.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib import resources

import yaml

TAXONOMY_FILE = "taxonomy.yaml"

# How far around a match the context rules look, in characters.
_BEFORE = 80
_AFTER = 60

# A space or hyphen inside an alias also matches a hyphen (also "fine- tuning") or nothing at all.
_GAP = "(?: ?- ?| )?"
_LEFT = r"(?<![\w#+])"
_RIGHT = r"(?![\w#+])"
_VERSION = r"(?P<version>(?: ?v)?\d{1,2}(?:\.\d{1,2})?)?"

_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"))
_HORIZONTAL_SPACE = re.compile(r"[^\S\n]+")

# Between two entries of a list: a separator, optionally followed by a new bullet.
_LIST_GAP = re.compile(
    r" ?(?:[,/|;&+(]| hoặc | và | or | and |\n ?[-•*+]) ?(?:hoặc |và |or |and )?",
    re.IGNORECASE,
)

_NEGATION = re.compile(
    r"(?:(?:không|chưa|khong) (?:cần|yêu cầu|đòi hỏi|bắt buộc|can|yeu cau)(?: phải)?(?: có)?"
    r"(?: biết| kinh nghiệm| kiến thức)?(?: về| với| sử dụng)?"
    r"|no (?:prior )?(?:experience|knowledge) (?:in|of|with))",
    re.IGNORECASE,
)
_NEGATION_FILLER = re.compile(r"(?:[ ,/&]|hoặc|và|or|and)*", re.IGNORECASE)
_NEGATED_AFTER = re.compile(r"^ (?:is )?(?:not required|not necessary)\b", re.IGNORECASE)

_DEGREE = re.compile(
    r"(?:tốt nghiệp|chuyên ngành|cử nhân|bằng đại học|degree in|bachelor|master(?:'s)? (?:in|of)"
    r"|major(?:ed)? in|tot nghiep|chuyen nganh)",
    re.IGNORECASE,
)
# Words that turn a degree clause back into a statement about skills.
_ABILITY = re.compile(
    r"kinh nghiệm|experience|biết|thành thạo|kiến thức|kỹ năng|skill|knowledge|proficien",
    re.IGNORECASE,
)
_CLAUSE_END = re.compile(r"[\n;!?]|\.(?= )")


@dataclass(frozen=True)
class Skill:
    """One canonical skill of the taxonomy."""

    name: str
    group: str
    generic: bool
    field_of_study: bool
    examples_yes: tuple[str, ...]
    examples_no: tuple[str, ...]


@dataclass(frozen=True)
class SkillMatch:
    """A skill found in a text. Positions refer to ``normalize_text(text)``."""

    name: str
    start: int
    end: int
    matched: str


@dataclass(frozen=True)
class _Rule:
    """What one spelling stands for, and when it counts."""

    skills: tuple[str, ...]
    versioned: bool = False
    reject_before: re.Pattern[str] | None = None
    reject_after: re.Pattern[str] | None = None
    reject_near: re.Pattern[str] | None = None
    listed: frozenset[str] = frozenset()
    before: re.Pattern[str] | None = None
    after: re.Pattern[str] | None = None
    near: re.Pattern[str] | None = None

    @property
    def conditional(self) -> bool:
        return bool(self.listed or self.before or self.after or self.near)


@dataclass(frozen=True)
class _Hit:
    start: int
    end: int
    rule: _Rule


@dataclass(frozen=True)
class _Matcher:
    skills: Mapping[str, Skill]
    # (compiled pattern, spelling key -> rule, whether case matters)
    passes: tuple[tuple[re.Pattern[str], Mapping[str, _Rule], bool], ...]


def normalize_text(text: str) -> str:
    """NFC, no invisible characters, single spaces; line breaks are kept."""
    composed = unicodedata.normalize("NFC", text).translate(_INVISIBLE)
    return _HORIZONTAL_SPACE.sub(" ", composed.replace("\r", "\n"))


def _key(spelling: str, cased: bool) -> str:
    """Spellings differing only in spaces and hyphens share a key."""
    joined = spelling.replace(" ", "").replace("-", "")
    return joined if cased else joined.lower()


def _trie_pattern(spellings: Iterable[str]) -> str:
    """A regex preferring the longest spelling, without retrying shared prefixes."""
    root: dict = {}
    for spelling in spellings:
        node = root
        for char in spelling:
            node = node.setdefault(_GAP if char in " -" else re.escape(char), {})
        node[""] = {}

    def render(node: dict) -> str:
        branches = [token + render(child) for token, child in sorted(node.items()) if token]
        if not branches:
            return ""
        body = branches[0] if len(branches) == 1 else f"(?:{'|'.join(branches)})"
        return f"(?:{body})?" if "" in node else body

    return render(root)


def _compile(pattern: str | None) -> re.Pattern[str] | None:
    return re.compile(pattern, re.IGNORECASE) if pattern else None


def _rules_of(name: str, entry: Mapping) -> Iterable[tuple[str, bool, _Rule]]:
    """Every (spelling, case matters, rule) declared by one taxonomy entry."""
    blocks = [{key: entry.get(key) for key in ("aliases", "exact")}, *entry.get("when", [])]
    for block in blocks:
        rule = _Rule(
            skills=(name, *block.get("also", ())),
            versioned=bool(entry.get("versioned")),
            reject_before=_compile(block.get("reject_before")),
            reject_after=_compile(block.get("reject_after")),
            reject_near=_compile(block.get("reject_near")),
            listed=frozenset(block.get("listed", ())),
            before=_compile(block.get("before")),
            after=_compile(block.get("after")),
            near=_compile(block.get("near")),
        )
        for cased, field in ((False, "aliases"), (True, "exact")):
            for spelling in block.get(field) or ():
                yield unicodedata.normalize("NFC", spelling), cased, rule


@cache
def _matcher() -> _Matcher:
    source = resources.files(__package__).joinpath(TAXONOMY_FILE).read_text(encoding="utf-8")
    document = yaml.safe_load(source)
    skills: dict[str, Skill] = {}
    spellings: dict[bool, dict[str, str]] = {False: {}, True: {}}
    rules: dict[bool, dict[str, _Rule]] = {False: {}, True: {}}
    # A rule without skills swallows a longer name that must not count as the shorter one.
    for spelling in document.get("ignore", ()):
        spellings[False][spelling] = spelling
        rules[False][_key(spelling, False)] = _Rule(skills=())
    for name, entry in document["skills"].items():
        skills[name] = Skill(
            name=name,
            group=entry["group"],
            generic=bool(entry.get("generic")),
            field_of_study=bool(entry.get("field")),
            examples_yes=tuple(entry.get("yes", ())),
            examples_no=tuple(entry.get("no", ())),
        )
        for spelling, cased, rule in _rules_of(name, entry):
            key = _key(spelling, cased)
            previous = rules[cased].get(key)
            if previous is not None and previous.skills != rule.skills:
                raise ValueError(f"spelling {spelling!r} is claimed twice in {TAXONOMY_FILE}")
            spellings[cased][spelling] = spelling
            rules[cased][key] = rule
    passes = []
    for cased in (False, True):
        flags = 0 if cased else re.IGNORECASE
        body = _trie_pattern(spellings[cased])
        pattern = re.compile(f"{_LEFT}(?P<name>{body}){_VERSION}{_RIGHT}", flags)
        passes.append((pattern, rules[cased], cased))
    return _Matcher(skills, tuple(passes))


def load_taxonomy() -> Mapping[str, Skill]:
    """Canonical name -> skill, in the order of the taxonomy file."""
    return dict(_matcher().skills)


def _rejected(rule: _Rule, text: str, start: int, end: int) -> bool:
    before = text[max(0, start - _BEFORE) : start]
    after = text[end : end + _AFTER]
    if rule.reject_before and rule.reject_before.search(before):
        return True
    if rule.reject_after and rule.reject_after.search(after):
        return True
    return bool(rule.reject_near and rule.reject_near.search(before + " " + after))


def _candidates(matcher: _Matcher, text: str) -> list[_Hit]:
    """Longest non-overlapping spellings, minus those their context rules out."""
    found: list[_Hit] = []
    for pattern, rules, cased in matcher.passes:
        for match in pattern.finditer(text):
            rule = rules.get(_key(match["name"], cased))
            if rule is None or (match["version"] and not rule.versioned):
                continue
            if not _rejected(rule, text, match.start(), match.end()):
                found.append(_Hit(match.start(), match.end(), rule))
    # Of two rules for the same words, the unconditional one wins.
    found.sort(key=lambda hit: (hit.start, -hit.end, hit.rule.conditional))
    kept: list[_Hit] = []
    for hit in found:
        if not kept or hit.start >= kept[-1].end:
            kept.append(hit)
    return kept


def _has_evidence(rule: _Rule, text: str, hit: _Hit) -> bool:
    before = text[max(0, hit.start - _BEFORE) : hit.start]
    after = text[hit.end : hit.end + _AFTER]
    if rule.before and rule.before.search(before):
        return True
    if rule.after and rule.after.search(after):
        return True
    return bool(rule.near and rule.near.search(before + " " + after))


def _confirm(matcher: _Matcher, text: str, hits: list[_Hit]) -> list[_Hit]:
    """Keep conditional spellings that have evidence or stand in a list with a confirmed skill."""

    def listed_with(index: int, other: int, groups: frozenset[str]) -> bool:
        first, second = sorted((index, other))
        gap = text[hits[first].end : hits[second].start]
        if not _LIST_GAP.fullmatch(gap):
            return False
        return any(matcher.skills[name].group in groups for name in hits[other].rule.skills)

    confirmed = [not hit.rule.conditional or _has_evidence(hit.rule, text, hit) for hit in hits]
    # A list is walked in both directions so that "R, C, Go, Python" resolves from its far end.
    for order in (range(len(hits)), range(len(hits) - 1, -1, -1)):
        for index in order:
            if confirmed[index]:
                continue
            confirmed[index] = any(
                0 <= other < len(hits)
                and confirmed[other]
                and listed_with(index, other, hits[index].rule.listed)
                for other in (index - 1, index + 1)
            )
    return [hit for hit, keep in zip(hits, confirmed, strict=True) if keep]


def _clause_before(text: str, start: int) -> str:
    before = text[max(0, start - 2 * _BEFORE) : start]
    return _CLAUSE_END.split(before)[-1]


def _negated(text: str, hits: list[_Hit], index: int) -> bool:
    """True for "không yêu cầu X", also when X comes later in a list after the negation."""
    hit = hits[index]
    if _NEGATED_AFTER.search(text[hit.end : hit.end + _AFTER]):
        return True
    clause = _clause_before(text, hit.start)
    found = list(_NEGATION.finditer(clause))
    if not found:
        return False
    offset = hit.start - len(clause)
    position = offset + found[-1].end()
    for other in hits[:index]:
        if other.start < position:
            continue
        if not _NEGATION_FILLER.fullmatch(text[position : other.start]):
            return False
        position = other.end
    return bool(_NEGATION_FILLER.fullmatch(text[position : hit.start]))


def _names_a_degree(text: str, start: int) -> bool:
    clause = _clause_before(text, start)
    found = list(_DEGREE.finditer(clause))
    return bool(found) and not _ABILITY.search(clause[found[-1].end() :])


def _shouting_pronoun(text: str, start: int, end: int) -> bool:
    """In an all-capitals Vietnamese line "AI" is usually the pronoun "who"."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line = text[line_start : len(text) if line_end < 0 else line_end]
    if any(char.islower() for char in line):
        return False
    return bool(
        re.match(r" (?:CŨNG|MUỐN|CÓ|ĐANG|ĐỦ|CẦN|THÍCH|YÊU|ĐAM|SẴN|CHƯA|ĐÃ|SẼ|NẤY)\b", text[end:])
        or re.search(r"\b(?:BẤT KỲ|BẤT CỨ|LÀ) $", text[line_start:start])
    )


def extract_skills(text: str) -> tuple[SkillMatch, ...]:
    """Every skill mention in ``text``, in order of appearance."""
    if not text:
        return ()
    matcher = _matcher()
    normalized = normalize_text(text)
    hits = _confirm(matcher, normalized, _candidates(matcher, normalized))
    matches: list[SkillMatch] = []
    for index, hit in enumerate(hits):
        if not hit.rule.skills or _negated(normalized, hits, index):
            continue
        matched = normalized[hit.start : hit.end]
        for name in hit.rule.skills:
            if matcher.skills[name].field_of_study and _names_a_degree(normalized, hit.start):
                continue
            if matched == "AI" and _shouting_pronoun(normalized, hit.start, hit.end):
                continue
            matches.append(SkillMatch(name, hit.start, hit.end, matched))
    return tuple(matches)


def extract_posting_skills(description: str | None, requirements: str | None) -> tuple[str, ...]:
    """Distinct skill names of one posting, sorted. Title and benefits are deliberately left out."""
    names = {
        match.name for part in (description, requirements) for match in extract_skills(part or "")
    }
    return tuple(sorted(names))
