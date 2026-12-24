"""Name the Data/AI job a posting title asks for, and say which rule decided it.

The rules live in ``rules.yaml``. They are written for titles in one canonical form (see
``normalize``): lower case, no accents, single spaces, and ``|`` between the parts a title
separates with brackets, commas or a spaced dash, so that no rule reads across two parts.

Order of decisions:

1. ``exclusions``: the whole title is not a Data/AI job, whatever else it says.
2. ``masks``: phrases that only look like job words are blanked out.
3. ``roles``: the first role in ``priority`` with a matching rule wins.
4. Otherwise the answer is ``OTHER``, explained by the first mask or ``reasons`` rule that applies.
"""

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

import yaml

RULES_PATH = Path(__file__).with_name("rules.yaml")
OTHER = "Khác"
EMPTY_TITLE = "empty_title"
NO_KEYWORD = "no_data_ai_keyword"

# Short words that mean something else once their accents are removed ("ái", "bí", "bà").
_ACCENT_SENSITIVE = frozenset({"ai", "ba", "bi", "de", "ml"})
_ACCENTED_MARK = "_"
_SEPARATOR = "|"
_BOUNDARY = re.compile(r"[,;|()\[\]{}:!?]+|\s[-–—~]+|[-–—~]+\s|[–—]")
_WORD = re.compile(r"[^\W_]+[+#]*|[+#]+")
# Applied before accents are removed: without them "học máy" also reads as learning to sew.
_ACCENTED_SYNONYMS = (("học máy", "machine learning"), ("học sâu", "deep learning"))
_SYNONYMS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\btri tue nhan tao(?: ai\b)?"), "ai"),
    (re.compile(r"\bartificial intelligence(?: ai\b)?"), "ai"),
    (re.compile(r"\bnatural language processing(?: \| nlp\b(?: \|)?)?"), "nlp"),
)


@dataclass(frozen=True)
class Rule:
    name: str
    pattern: re.Pattern[str]
    unless: re.Pattern[str] | None
    role: str | None
    # ``unless`` judges each part of a title alone, so that another job listed next to this
    # one does not cancel it.
    per_part: bool
    match: tuple[str, ...]
    no_match: tuple[str, ...]

    def applies(self, text: str) -> bool:
        """Whether the rule matches a title already in canonical form."""
        parts = text.split(f" {_SEPARATOR} ") if self.per_part else (text,)
        return any(
            self.pattern.search(part) and not (self.unless and self.unless.search(part))
            for part in parts
        )


@dataclass(frozen=True)
class RuleSet:
    priority: tuple[str, ...]
    exclusions: tuple[Rule, ...]
    masks: tuple[Rule, ...]
    roles: tuple[Rule, ...]
    reasons: tuple[Rule, ...]

    @property
    def all_rules(self) -> tuple[Rule, ...]:
        return self.exclusions + self.masks + self.roles + self.reasons


@dataclass(frozen=True)
class RoleResult:
    role: str
    rule: str
    # Every role some rule found, highest priority first; empty for OTHER.
    matched_roles: tuple[str, ...] = ()


def _plain_token(token: str) -> str:
    decomposed = unicodedata.normalize("NFD", token)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    plain = plain.replace("đ", "d")
    accented = plain != token
    return plain + _ACCENTED_MARK if accented and plain in _ACCENT_SENSITIVE else plain


def normalize(title: str) -> str:
    """The canonical form the rules are written for."""
    text = unicodedata.normalize("NFC", unicodedata.normalize("NFKC", title)).lower()
    text = re.sub(r"\ba\.i\b", "ai", text)
    for accented, english in _ACCENTED_SYNONYMS:
        text = text.replace(accented, english)
    parts = (
        " ".join(_plain_token(word) for word in _WORD.findall(part))
        for part in _BOUNDARY.split(text)
    )
    joined = f" {_SEPARATOR} ".join(part for part in parts if part)
    for pattern, replacement in _SYNONYMS:
        joined = pattern.sub(replacement, joined)
    return joined


def _compile(fragments: Mapping[str, str], source: str) -> re.Pattern[str]:
    """Expand ``<name>`` fragments, then compile."""
    for name, value in fragments.items():
        source = source.replace(f"<{name}>", f"(?:{value})")
    return re.compile(source)


def _rule(entry: Mapping, fragments: Mapping[str, str]) -> Rule:
    unless = entry.get("unless")
    return Rule(
        name=entry["name"],
        pattern=_compile(fragments, entry["pattern"]),
        unless=_compile(fragments, unless) if unless else None,
        role=entry.get("role"),
        per_part=entry.get("per_part", False),
        match=tuple(entry["match"]),
        no_match=tuple(entry["no_match"]),
    )


def load_rules(path: Path = RULES_PATH) -> RuleSet:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    # A fragment may use the fragments defined before it.
    fragments: dict[str, str] = {}
    for name, value in data["fragments"].items():
        if isinstance(value, list):
            value = "|".join(value)
        fragments[name] = _compile(fragments, value).pattern
    sections = {
        section: tuple(_rule(entry, fragments) for entry in data[section])
        for section in ("exclusions", "masks", "roles", "reasons")
    }
    rules = RuleSet(priority=tuple(data["priority"]), **sections)
    names = [rule.name for rule in rules.all_rules]
    if len(names) != len(set(names)):
        raise ValueError(f"{path.name}: rule names must be unique")
    unknown = {rule.role for rule in rules.roles} - set(rules.priority)
    if unknown:
        raise ValueError(f"{path.name}: roles without a priority: {sorted(map(str, unknown))}")
    return rules


RULES = load_rules()
ROLE_NAMES: tuple[str, ...] = (*RULES.priority, OTHER)
_BY_ROLE: Mapping[str, tuple[Rule, ...]] = MappingProxyType(
    {role: tuple(r for r in RULES.roles if r.role == role) for role in RULES.priority}
)


def classify_title(title: str | None) -> RoleResult:
    """Classify one posting title. ``OTHER`` always comes with the reason as the rule name."""
    text = normalize(title or "")
    if not text:
        return RoleResult(OTHER, EMPTY_TITLE)
    for rule in RULES.exclusions:
        if rule.applies(text):
            return RoleResult(OTHER, rule.name)

    masked, mask_name = text, None
    for mask in RULES.masks:
        masked, count = mask.pattern.subn("~", masked)
        if count and mask_name is None:
            mask_name = mask.name

    found: list[tuple[str, str]] = []
    for role, rules in _BY_ROLE.items():
        hit = next((rule for rule in rules if rule.applies(masked)), None)
        if hit:
            found.append((role, hit.name))
    if found:
        role, name = found[0]
        return RoleResult(role, name, tuple(item[0] for item in found))

    if mask_name:
        return RoleResult(OTHER, mask_name)
    reason = next((rule for rule in RULES.reasons if rule.applies(masked)), None)
    return RoleResult(OTHER, reason.name if reason else NO_KEYWORD)
