"""Data models representing darts throws, 3-dart visits, and training sessions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import re
from typing import Sequence

VALID_SINGLE_DART_SCORES: frozenset[int] = frozenset(
    {0, 25, 50}
    | set(range(1, 21))
    | {2 * s for s in range(1, 21)}
    | {3 * s for s in range(1, 21)}
)

VALID_THREE_DART_SCORES: frozenset[int] = frozenset(
    a + b + c
    for a in VALID_SINGLE_DART_SCORES
    for b in VALID_SINGLE_DART_SCORES
    for c in VALID_SINGLE_DART_SCORES
)

_NOTATION_PATTERN = re.compile(r"^([sdt])(\d+)$", re.IGNORECASE)


def parse_date_to_iso(raw: str) -> str:
    """Parse a German (DD.MM.YYYY) or ISO (YYYY-MM-DD) date string to YYYY-MM-DD."""
    token = raw.strip()
    if not token:
        raise ValueError("Bitte ein Datum eingeben.")
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(token, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("Ungültiges Datum. Bitte Format TT.MM.JJJJ verwenden (z. B. 11.12.2026).")


def format_date_de(raw: str) -> str:
    """Format an ISO (YYYY-MM-DD) or German date string as DD.MM.YYYY."""
    iso_value = parse_date_to_iso(raw)
    return date.fromisoformat(iso_value).strftime("%d.%m.%Y")


def _default_notation(segment: int, multiplier: int) -> str:
    if segment == 0:
        return "0"
    if segment == 25:
        return "DB" if multiplier == 2 else "25"
    prefix = {1: "", 2: "D", 3: "T"}[multiplier]
    return f"{prefix}{segment}"


@dataclass(frozen=True)
class Throw:
    """Represents a single dart throw.

    A throw can be constructed from a board ``segment`` and ``multiplier``
    or directly from a valid single-dart ``score`` via :meth:`from_score`.
    """

    segment: int | None = None
    multiplier: int | None = 1
    score: int = -1
    notation: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    x_mm: float | None = None
    y_mm: float | None = None

    def __post_init__(self) -> None:
        if self.segment is not None:
            mult = 1 if self.multiplier is None else self.multiplier
            if mult not in (1, 2, 3):
                raise ValueError(f"Ungültiger Multiplikator: {mult}. Erlaubt sind 1, 2 oder 3.")
            if self.segment == 25 and mult == 3:
                raise ValueError("Bull (25) hat keinen Triple-Ring.")
            if self.segment != 25 and not (0 <= self.segment <= 20):
                raise ValueError(f"Ungültiges Segment: {self.segment}. Erlaubt sind 0-20 oder 25.")

            computed_score = 0 if self.segment == 0 else self.segment * mult
            if self.score != -1 and self.score != computed_score:
                raise ValueError(
                    f"Score ({self.score}) passt nicht zu Segment {self.segment} x {mult}."
                )
            object.__setattr__(self, "multiplier", 1 if self.segment == 0 else mult)
            object.__setattr__(self, "score", computed_score)
            if not self.notation:
                object.__setattr__(self, "notation", _default_notation(self.segment, mult))
            return

        if self.score == -1:
            raise ValueError("Entweder 'segment' oder 'score' muss angegeben werden.")
        if self.score not in VALID_SINGLE_DART_SCORES:
            raise ValueError(
                f"Ungültiger 1-Dart-Score: {self.score}. Mit einem Dart nicht erreichbar."
            )
        object.__setattr__(self, "multiplier", None)
        if not self.notation:
            object.__setattr__(self, "notation", str(self.score))

    @classmethod
    def from_score(cls, score: int, notation: str | None = None) -> Throw:
        """Create a Throw from a numeric single-dart score."""
        if score == 0:
            return cls(segment=0, multiplier=1, notation=notation or "0")
        if 1 <= score <= 20:
            return cls(segment=score, multiplier=1, notation=notation or str(score))
        if score == 25:
            return cls(segment=25, multiplier=1, notation=notation or "25")
        if score == 50:
            return cls(segment=25, multiplier=2, notation=notation or "50")
        return cls(segment=None, multiplier=None, score=score, notation=notation or str(score))


@dataclass(frozen=True)
class Visit:
    """Represents one turn/visit of darts (either individual throws or a 3-dart total)."""

    throws: tuple[Throw, ...] = ()
    score: int = -1
    darts_count: int = 3
    notation: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        if self.throws:
            throws_tuple = tuple(self.throws)
            computed_score = sum(t.score for t in throws_tuple)
            if self.score != -1 and self.score != computed_score:
                raise ValueError(
                    f"Aufnahme-Score ({self.score}) passt nicht zur Summe der Darts ({computed_score})."
                )
            object.__setattr__(self, "throws", throws_tuple)
            object.__setattr__(self, "score", computed_score)
            object.__setattr__(self, "darts_count", len(throws_tuple))
            if not self.notation:
                object.__setattr__(
                    self,
                    "notation",
                    ", ".join(t.notation for t in throws_tuple),
                )
            return

        if self.score not in VALID_THREE_DART_SCORES:
            raise ValueError(
                f"Ungültige 3-Dart-Aufnahme: {self.score}. Mit drei Darts nicht erreichbar (0–180)."
            )
        if self.darts_count <= 0:
            raise ValueError("darts_count muss positiv sein.")
        if not self.notation:
            object.__setattr__(self, "notation", str(self.score))

    @classmethod
    def from_throws(cls, throws: Sequence[Throw]) -> Visit:
        """Create a Visit from individual throws."""
        if not throws:
            raise ValueError("Mindestens ein Dart muss angegeben werden.")
        return cls(throws=tuple(throws))

    @classmethod
    def from_total(cls, score: int) -> Visit:
        """Create a 3-dart Visit directly from its total score."""
        return cls(throws=(), score=score, darts_count=3)


def parse_throw(raw: str) -> Throw:
    """Parse a single dart throw from score or notation.

    Supported formats (case-insensitive):
    - Numeric scores: ``0``-``20``, ``25``, ``50``, ``40``, ``60``, ...
    - Notation: ``s20``, ``d20``, ``t20``, ``miss``, ``bull``, ``sb``, ``db``, ``bullseye``
    """
    token = raw.strip()
    if not token:
        raise ValueError("Bitte einen Wurf eingeben.")

    lowered = token.lower()
    if lowered in {"miss", "m", "-"}:
        return Throw(segment=0, multiplier=1, notation="Miss")
    if lowered in {"sb", "bull", "singlebull"}:
        return Throw(segment=25, multiplier=1, notation="25")
    if lowered in {"db", "dbull", "bullseye"}:
        return Throw(segment=25, multiplier=2, notation="DB")

    match = _NOTATION_PATTERN.match(token)
    if match:
        prefix, num_str = match.groups()
        segment = int(num_str)
        multiplier = {"s": 1, "d": 2, "t": 3}[prefix.lower()]
        return Throw(segment=segment, multiplier=multiplier)

    if re.fullmatch(r"[+-]?\d+", token):
        return Throw.from_score(int(token))

    raise ValueError(
        f"Unbekannte Wurfeingabe '{token}'. Beispiele: 20, 40, 60, d20, t20, 25, 50."
    )


def parse_throws(raw: str) -> list[Throw]:
    """Parse one or multiple throws separated by whitespace, commas, or semicolons."""
    stripped = raw.strip()
    if not stripped:
        raise ValueError("Bitte mindestens einen Wurf eingeben.")

    tokens = [part for part in re.split(r"[\s,;]+", stripped) if part]
    return [parse_throw(token) for token in tokens]


def parse_individual_visit(raw: str) -> Visit:
    """Parse 1 to 3 individual darts separated by whitespace, commas, or semicolons."""
    throws = parse_throws(raw)
    if len(throws) > 3:
        raise ValueError(
            f"Es wurden {len(throws)} Darts eingegeben. Pro Aufnahme sind maximal 3 Darts erlaubt."
        )
    return Visit.from_throws(throws)


def parse_three_dart_throws(dart_inputs: Sequence[str]) -> Visit:
    """Parse exactly three individual dart inputs into a Visit."""
    if len(dart_inputs) != 3:
        raise ValueError("Bitte alle drei Darts eingeben.")

    cleaned = [item.strip() for item in dart_inputs]
    if any(not item for item in cleaned):
        raise ValueError("Bitte alle drei Dart-Felder (Dart 1, Dart 2, Dart 3) ausfüllen.")

    throws = [parse_throw(item) for item in cleaned]
    return Visit.from_throws(throws)


def parse_total_visit(raw: str) -> Visit:
    """Parse a total 3-dart visit score (e.g. 100, 140, 180)."""
    token = raw.strip()
    if not token:
        raise ValueError("Bitte die Gesamtpunktzahl der 3-Dart-Aufnahme eingeben.")
    if not re.fullmatch(r"[+-]?\d+", token):
        raise ValueError("Für die 3-Dart-Aufnahme bitte eine ganze Zahl zwischen 0 und 180 eingeben.")
    return Visit.from_total(int(token))


@dataclass
class Session:
    """Represents a training session containing recorded visits."""

    name: str
    session_date: str = field(default_factory=lambda: date.today().isoformat())
    session_time: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))
    session_type: str = "Freies Training"
    visits: list[Visit] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    id: int | None = None

    def add_visit(self, visit: Visit) -> None:
        """Append a visit to this session."""
        self.visits.append(visit)

    def pop_visit(self) -> Visit | None:
        """Remove and return the most recent visit, if any."""
        if not self.visits:
            return None
        return self.visits.pop()

    def add_throw(self, throw: Throw) -> None:
        """Append a single throw as a 1-dart visit."""
        self.visits.append(Visit.from_throws((throw,)))

    @property
    def throws(self) -> list[Throw]:
        """Return all individual throws recorded across visits."""
        return [throw for visit in self.visits for throw in visit.throws]
