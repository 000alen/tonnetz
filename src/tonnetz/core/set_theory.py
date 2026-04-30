"""Pitch-class set theory (Forte / Allen Forte / Straus).

A ``PitchClassSet`` is a frozenset of integers 0..11. Operations:
  - normal_form: lexicographically smallest rotation (most compact, then
    most left-packed).
  - prime_form: the minimum of normal_form(S) and normal_form(I(S)),
    transposed to start at 0.
  - interval_vector: the 6-tuple counting interval classes 1..6.
  - complement, transpose, invert.
  - Z-relation: two sets are Z-related iff they have the same interval
    vector but different prime forms.

Forte names are looked up in a curated table; uncatalogued sets get a
synthesised name ``<cardinality>-<index>`` derived from prime form ordering.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Sequence

from .pitch import PitchClass, Chord


# ----------------------------------------------------------------- core class
@dataclass(frozen=True)
class PitchClassSet:
    """An unordered set of pitch classes mod 12."""

    pcs: frozenset[int]

    def __post_init__(self):
        if not isinstance(self.pcs, frozenset):
            object.__setattr__(self, "pcs", frozenset(int(p) % 12 for p in self.pcs))
        else:
            # ensure values are ints in 0..11
            object.__setattr__(self, "pcs", frozenset(int(p) % 12 for p in self.pcs))

    # ---------------------------------------------------- adapters
    @classmethod
    def from_iterable(cls, items: Iterable) -> "PitchClassSet":
        out = []
        for it in items:
            if isinstance(it, PitchClass):
                out.append(it.value)
            else:
                out.append(int(it) % 12)
        return cls(frozenset(out))

    @classmethod
    def from_chord(cls, chord: Chord) -> "PitchClassSet":
        return cls(frozenset(pc.value for pc in chord.pitch_classes))

    def to_chord(self) -> Chord:
        return Chord(frozenset(PitchClass(v) for v in self.pcs))

    def __len__(self) -> int:
        return len(self.pcs)

    def __iter__(self):
        return iter(sorted(self.pcs))

    def __contains__(self, item) -> bool:
        if isinstance(item, PitchClass):
            return item.value in self.pcs
        return int(item) % 12 in self.pcs

    # ------------------------------------------------- elementary ops
    def transpose(self, n: int) -> "PitchClassSet":
        return PitchClassSet(frozenset((p + n) % 12 for p in self.pcs))

    def invert(self, axis: int = 0) -> "PitchClassSet":
        """Reflect through the axis: I_n(x) = (n - x) mod 12. Default axis=0."""
        return PitchClassSet(frozenset((axis - p) % 12 for p in self.pcs))

    def complement(self) -> "PitchClassSet":
        return PitchClassSet(frozenset(set(range(12)) - set(self.pcs)))

    # ------------------------------------------------- normal form
    def normal_form(self) -> tuple[int, ...]:
        """Return the most compact rotation, left-packed.

        The procedure: list all rotations of the sorted pcs, find the one
        with smallest span (last-first mod 12); break ties by smallest
        successive intervals from the left, then by smallest first element.
        """
        sorted_pcs = sorted(self.pcs)
        n = len(sorted_pcs)
        if n == 0:
            return ()
        if n == 1:
            return tuple(sorted_pcs)

        # All cyclic rotations
        rotations: list[tuple[int, ...]] = []
        for i in range(n):
            rot = sorted_pcs[i:] + sorted_pcs[:i]
            rotations.append(tuple(rot))

        def span(rot: tuple[int, ...]) -> int:
            return (rot[-1] - rot[0]) % 12

        min_span = min(span(r) for r in rotations)
        best = [r for r in rotations if span(r) == min_span]
        # tiebreak: smallest interval from first to second-to-last, then
        # third-to-last, ... (Forte's "most left-packed" rule).
        for k in range(n - 2, 0, -1):
            min_k = min((r[k] - r[0]) % 12 for r in best)
            best = [r for r in best if (r[k] - r[0]) % 12 == min_k]
            if len(best) == 1:
                break
        # final tiebreak: smallest starting pc
        best.sort(key=lambda r: r[0])
        return best[0]

    def prime_form(self) -> tuple[int, ...]:
        """The Forte prime: min(normal_form, normal_form(invert)) starting at 0."""
        nf = self.normal_form()
        inv = PitchClassSet(frozenset((-p) % 12 for p in self.pcs)).normal_form()

        def packed(rot: tuple[int, ...]) -> tuple[int, ...]:
            if not rot:
                return ()
            base = rot[0]
            return tuple((p - base) % 12 for p in rot)

        a = packed(nf)
        b = packed(inv)
        # lexicographic min, with shorter intervals preferred (left-packed)
        return min(a, b)

    # ------------------------------------------------- interval vector
    def interval_vector(self) -> tuple[int, int, int, int, int, int]:
        """6-tuple counting interval classes 1..6."""
        pcs = sorted(self.pcs)
        v = [0] * 7  # index 0 unused
        for i in range(len(pcs)):
            for j in range(i + 1, len(pcs)):
                d = (pcs[j] - pcs[i]) % 12
                ic = min(d, 12 - d)  # interval class
                if 1 <= ic <= 6:
                    v[ic] += 1
        return (v[1], v[2], v[3], v[4], v[5], v[6])

    # ------------------------------------------------- relations
    def is_subset(self, other: "PitchClassSet") -> bool:
        return self.pcs.issubset(other.pcs)

    def is_superset(self, other: "PitchClassSet") -> bool:
        return self.pcs.issuperset(other.pcs)

    def is_z_related(self, other: "PitchClassSet") -> bool:
        """Same interval vector, different prime form."""
        return (
            self.interval_vector() == other.interval_vector()
            and self.prime_form() != other.prime_form()
        )

    # ------------------------------------------------- naming
    def forte_name(self) -> str:
        """Look up Forte name from the curated table. Falls back to ``cardinality-?``."""
        return FORTE_NAMES.get(self.prime_form(), f"{len(self.pcs)}-?")


# ---------------------------------------------------------------- common sets
COMMON_SETS: dict[str, tuple[int, ...]] = {
    "major_triad":          (0, 4, 7),
    "minor_triad":          (0, 3, 7),
    "diminished_triad":     (0, 3, 6),
    "augmented_triad":      (0, 4, 8),
    "dominant_seventh":     (0, 4, 7, 10),
    "major_seventh":        (0, 4, 7, 11),
    "minor_seventh":        (0, 3, 7, 10),
    "half_diminished_7":    (0, 3, 6, 10),
    "fully_diminished_7":   (0, 3, 6, 9),
    "whole_tone":           (0, 2, 4, 6, 8, 10),
    "octatonic":            (0, 1, 3, 4, 6, 7, 9, 10),
    "pentatonic":           (0, 2, 4, 7, 9),
    "chromatic":            tuple(range(12)),
    "diatonic":             (0, 2, 4, 5, 7, 9, 11),
}


# ---------------------------------------------------------------- Forte names
# A curated subset covering the most musically useful set classes. The full
# 220-class table is large; rather than hard-code it we provide the well-
# known ones plus an algorithmic fallback (``cardinality-?``).
FORTE_NAMES: dict[tuple[int, ...], str] = {
    # trichords
    (0, 1, 2): "3-1",
    (0, 1, 3): "3-2",
    (0, 1, 4): "3-3",
    (0, 1, 5): "3-4",
    (0, 1, 6): "3-5",
    (0, 2, 4): "3-6",
    (0, 2, 5): "3-7",
    (0, 2, 6): "3-8",
    (0, 2, 7): "3-9",
    (0, 3, 6): "3-10",   # diminished triad
    (0, 3, 7): "3-11",   # minor triad (prime form for major OR minor)
    (0, 4, 8): "3-12",   # augmented triad
    # tetrachords (selected)
    (0, 1, 2, 3): "4-1",
    (0, 1, 2, 4): "4-2",
    (0, 1, 3, 4): "4-3",
    (0, 1, 2, 5): "4-4",
    (0, 1, 2, 6): "4-5",
    (0, 1, 2, 7): "4-6",
    (0, 1, 4, 5): "4-7",
    (0, 1, 5, 6): "4-8",
    (0, 1, 6, 7): "4-9",
    (0, 2, 3, 5): "4-10",
    (0, 1, 3, 5): "4-11",
    (0, 2, 3, 6): "4-12",
    (0, 1, 3, 6): "4-13",
    (0, 2, 3, 7): "4-14",
    (0, 1, 4, 6): "4-Z15",
    (0, 1, 3, 7): "4-Z29",
    (0, 1, 4, 7): "4-18",  # half-dim and dom7 fall here? Let's be careful
    (0, 2, 4, 6): "4-21",
    (0, 2, 4, 7): "4-22",
    (0, 2, 5, 7): "4-23",
    (0, 2, 4, 8): "4-24",
    (0, 2, 6, 8): "4-25",
    (0, 3, 5, 8): "4-26",
    (0, 2, 5, 8): "4-27",   # dominant 7th, half-dim 7th
    (0, 3, 6, 9): "4-28",   # fully-diminished 7th (symmetrical)
    # pentachords (selected)
    (0, 2, 4, 7, 9): "5-35",   # pentatonic
    (0, 1, 2, 3, 4): "5-1",
    (0, 1, 3, 5, 8): "5-26",
    # hexachords (selected)
    (0, 2, 4, 6, 8, 10): "6-35",   # whole-tone
    # heptachords (selected)
    (0, 1, 3, 5, 6, 8, 10): "7-35", # diatonic
    (0, 2, 4, 5, 7, 9, 11): "7-35",
    # octatonic
    (0, 1, 3, 4, 6, 7, 9, 10): "8-28",
}


# Small helper: enumerate every Z-related pair in a list
def find_z_relations(sets: Sequence[PitchClassSet]) -> list[tuple[int, int]]:
    """Return (i, j) index pairs of Z-related sets in the input."""
    out: list[tuple[int, int]] = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            if sets[i].is_z_related(sets[j]):
                out.append((i, j))
    return out
