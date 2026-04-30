"""Twelve-tone (serial) music: rows, matrix, and combinatoriality.

A ``ToneRow`` is an ordered sequence of all 12 PitchClasses with no repeats.
Forms:
  - P_n  = T_n(P_0)               (prime, transposed)
  - I_n  = T_n(invert(P_0))       (inversion)
  - R_n  = retrograde(P_n)
  - RI_n = retrograde(I_n)

The 12×12 matrix has P_n along the rows and I_n along the columns; reading
right-to-left gives R, bottom-to-top gives RI.

Hexachordal combinatoriality: a row is *combinatorial* with another row form
if the two hexachords (first 6 notes of each) together exhaust all 12 PCs.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Sequence

from .pitch import PitchClass


# ---------------------------------------------------------------- ToneRow
@dataclass(frozen=True)
class ToneRow:
    """An ordered sequence of all 12 pitch classes, no repeats."""

    pitches: tuple[int, ...]

    def __post_init__(self):
        pcs = tuple(int(p) % 12 for p in self.pitches)
        if len(pcs) != 12:
            raise ValueError(f"Tone row must have 12 elements, got {len(pcs)}")
        if len(set(pcs)) != 12:
            raise ValueError("Tone row must contain each pitch class exactly once")
        object.__setattr__(self, "pitches", pcs)

    # -------------------------------------------------- constructors
    @classmethod
    def from_iterable(cls, items: Iterable) -> "ToneRow":
        out = []
        for it in items:
            if isinstance(it, PitchClass):
                out.append(it.value)
            else:
                out.append(int(it) % 12)
        return cls(tuple(out))

    # -------------------------------------------------- forms
    def transpose(self, n: int) -> "ToneRow":
        return ToneRow(tuple((p + n) % 12 for p in self.pitches))

    def invert(self) -> "ToneRow":
        """I-form (inversion through the first pitch).

        Mirror every pitch around ``self.pitches[0]``: I(x) = (2*p0 - x) mod 12.
        """
        p0 = self.pitches[0]
        return ToneRow(tuple((2 * p0 - p) % 12 for p in self.pitches))

    def retrograde(self) -> "ToneRow":
        return ToneRow(tuple(reversed(self.pitches)))

    def retrograde_inversion(self) -> "ToneRow":
        return self.invert().retrograde()

    # convenience: form by index n in 0..11 starting from this row as P_0
    def P(self, n: int) -> "ToneRow":
        return self.transpose(n - self.pitches[0])

    def I(self, n: int) -> "ToneRow":
        # I_n: invert and then put it on starting pitch n
        inv = self.invert()
        return inv.transpose(n - inv.pitches[0])

    def R(self, n: int) -> "ToneRow":
        return self.P(n).retrograde()

    def RI(self, n: int) -> "ToneRow":
        return self.I(n).retrograde()

    # -------------------------------------------------- 12x12 matrix
    def matrix(self) -> list[list[int]]:
        """Build the 12×12 row matrix.

        ``M[i][j]`` is the pitch class of P_<row_label>[j] where the row
        label corresponds to interval i below P_0[0]. Conventionally the
        top-left cell is P_0[0]; subsequent rows are P_1, P_2, ... computed
        as P_0 transposed by the column-0 inversion intervals.
        """
        # standard construction: top-left = P0[0]; rows are P_n where n is
        # determined by the inversion (column 0).
        p0 = self.pitches
        # column 0 is I-form starting on p0[0]: each row begins at I_0[i]
        i0 = self.invert().pitches  # this is I_0 starting at p0[0]
        # each row n: P shifted so it starts at i0[n]
        m: list[list[int]] = []
        for n_pc in i0:
            shift = (n_pc - p0[0]) % 12
            m.append([(p + shift) % 12 for p in p0])
        return m

    # -------------------------------------------------- combinatoriality
    def is_combinatorial_with(self, other: "ToneRow") -> bool:
        """Hexachordally combinatorial: first hexachords together = all 12 PCs."""
        a = set(self.pitches[:6])
        b = set(other.pitches[:6])
        return a.union(b) == set(range(12)) and a.isdisjoint(b)

    def all_combinatorial_partners(self) -> list[tuple[str, int]]:
        """Find all (form, transposition) pairs that are combinatorial with self.

        Returns a list of tuples like ``("P", 6)`` meaning P_6, ``("I", 0)``
        meaning I_0. Excludes self.
        """
        partners: list[tuple[str, int]] = []
        for n in range(12):
            for form_name, form_fn in (
                ("P", self.P),
                ("I", self.I),
                ("R", self.R),
                ("RI", self.RI),
            ):
                row = form_fn(n)
                if row.pitches == self.pitches:
                    continue
                if self.is_combinatorial_with(row):
                    partners.append((form_name, n))
        return partners

    # -------------------------------------------------- palindrome
    def is_palindrome(self) -> bool:
        """A row is palindromic if it equals its retrograde (mod transposition).

        Webern-style: the row's pitch sequence reads the same forwards and
        backwards up to a transposition.
        """
        rev = self.retrograde().pitches
        # check if rev is a transposition of self.pitches
        for n in range(12):
            if tuple((p + n) % 12 for p in self.pitches) == rev:
                return True
        return False

    # -------------------------------------------------- output
    def __iter__(self):
        return iter(self.pitches)

    def __len__(self) -> int:
        return 12

    def __str__(self) -> str:
        return " ".join(PitchClass(p).name() for p in self.pitches)


# ---------------------------------------------------------------- helpers
def derive_from_hexachord(hexachord: Sequence[int]) -> ToneRow:
    """Build a 12-tone row by appending the complement of a hexachord.

    The result has the input hexachord as its first half and the complement
    as its second half. Order within each half is the natural ascending
    order of pitch classes.
    """
    h = sorted({int(p) % 12 for p in hexachord})
    if len(h) != 6:
        raise ValueError("Hexachord must contain exactly 6 distinct pitch classes")
    comp = sorted(set(range(12)) - set(h))
    return ToneRow(tuple(h + comp))


def all_transpositions(row: ToneRow) -> list[ToneRow]:
    """All 12 P-forms (P_0 through P_11)."""
    return [row.P(n) for n in range(12)]


def all_inversions(row: ToneRow) -> list[ToneRow]:
    """All 12 I-forms."""
    return [row.I(n) for n in range(12)]


def all_retrogrades(row: ToneRow) -> list[ToneRow]:
    return [row.R(n) for n in range(12)]


def all_retrograde_inversions(row: ToneRow) -> list[ToneRow]:
    return [row.RI(n) for n in range(12)]
