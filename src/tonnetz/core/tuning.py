"""Tuning systems and temperaments.

A *tuning system* maps a pitch class (0..11) to a frequency ratio above the
tonic. This module implements:

  - 12-TET (equal temperament)        : 2^(n/12)
  - Just intonation (5-limit)         : pure ratios from the harmonic series
  - Pythagorean tuning                : a stack of pure 3:2 fifths
  - Quarter-comma meantone            : fifths flattened by 1/4 syntonic comma

Cents conversions: ``cents = 1200 * log2(ratio)``.

A "wolf" interval is one that deviates significantly from its just/Pythagorean
ideal because the tuning circle doesn't close cleanly (e.g. the wolf 5th in
1/4-comma meantone is ~737 cents instead of 702).
"""

from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from math import log2
from typing import Sequence


# ---------------------------------------------------------------- cents
def ratio_to_cents(ratio: float) -> float:
    """Convert a frequency ratio to cents above the reference."""
    if ratio <= 0:
        raise ValueError("ratio must be positive")
    return 1200.0 * log2(ratio)


def cents_to_ratio(cents: float) -> float:
    """Inverse of ``ratio_to_cents``."""
    return 2.0 ** (cents / 1200.0)


# ---------------------------------------------------------------- 12-TET
def equal_temperament(semitones: int) -> float:
    """Frequency ratio for ``semitones`` above tonic in 12-TET."""
    return 2.0 ** (semitones / 12.0)


# ---------------------------------------------------------------- Just intonation
# 5-limit just intonation ratios for the chromatic scale, in ascending order.
# These are the canonical "pure" ratios:
JUST_RATIOS: tuple[Fraction, ...] = (
    Fraction(1, 1),     # 0  unison
    Fraction(16, 15),   # 1  m2
    Fraction(9, 8),     # 2  M2
    Fraction(6, 5),     # 3  m3
    Fraction(5, 4),     # 4  M3
    Fraction(4, 3),     # 5  P4
    Fraction(45, 32),   # 6  A4 / d5
    Fraction(3, 2),     # 7  P5
    Fraction(8, 5),     # 8  m6
    Fraction(5, 3),     # 9  M6
    Fraction(9, 5),     # 10 m7
    Fraction(15, 8),    # 11 M7
)


def just_intonation(semitones: int) -> Fraction:
    """Pure 5-limit ratio. Above an octave, we add octaves (doubling)."""
    octaves = semitones // 12
    sem = semitones % 12
    return JUST_RATIOS[sem] * (2 ** octaves)


# ---------------------------------------------------------------- Pythagorean
# Pythagorean tuning: chain of pure 3:2 fifths. The 12 pitches around the
# circle of fifths give ratios of the form 3^a / 2^b normalised to [1, 2).
def pythagorean(semitones: int) -> Fraction:
    """Pythagorean ratio.

    The chromatic scale is built by taking, from F (-1 fifth from tonic) to
    B (+5 fifths), or symmetrically from -5 to +6 — there is no canonical
    ordering. We use the "ascending fifths" map: 0 = unison, 7 = +1 fifth,
    2 = +2 fifths (a tone), etc., with each fifth = 3/2 reduced to [1, 2).
    """
    octaves = semitones // 12
    sem = semitones % 12
    # number of fifths from tonic: 12-TET semitone i -> i*7 mod 12 fifths up
    n_fifths = (sem * 7) % 12
    # but we want signed fifths in [-5, 6] for canonical Pythagorean spelling
    if n_fifths > 6:
        n_fifths -= 12
    # ratio = (3/2)^n_fifths reduced to [1, 2)
    ratio = Fraction(3, 2) ** n_fifths
    while ratio < 1:
        ratio *= 2
    while ratio >= 2:
        ratio /= 2
    return ratio * (2 ** octaves)


# ---------------------------------------------------------------- Meantone
# Quarter-comma meantone: each fifth is flattened by 1/4 of the syntonic
# comma (81/80) so that four fifths = a major third (5/4) exactly.
# Fifth ratio = 5^(1/4); the result is irrational, so we return a float.
SYNTONIC_COMMA = 81 / 80


def quarter_comma_meantone_fifth() -> float:
    return 5 ** 0.25


def meantone(semitones: int) -> float:
    """Quarter-comma meantone ratio (float — irrational fifth)."""
    octaves = semitones // 12
    sem = semitones % 12
    n_fifths = (sem * 7) % 12
    if n_fifths > 6:
        n_fifths -= 12
    fifth = quarter_comma_meantone_fifth()
    ratio = fifth ** n_fifths
    while ratio < 1:
        ratio *= 2
    while ratio >= 2:
        ratio /= 2
    return ratio * (2 ** octaves)


# ---------------------------------------------------------------- comparisons
SYSTEMS = ("equal", "just", "pythagorean", "meantone")


def interval_cents(system: str, semitones: int) -> float:
    """Return the interval in cents under the given system."""
    if system == "equal":
        return semitones * 100.0
    if system == "just":
        return ratio_to_cents(float(just_intonation(semitones)))
    if system == "pythagorean":
        return ratio_to_cents(float(pythagorean(semitones)))
    if system == "meantone":
        return ratio_to_cents(meantone(semitones))
    raise ValueError(f"Unknown tuning system: {system}")


def compare_intervals(semitones: int) -> dict[str, float]:
    """Return a dict {system: cents} for the given chromatic interval."""
    return {sys: interval_cents(sys, semitones) for sys in SYSTEMS}


# ---------------------------------------------------------------- wolf
@dataclass(frozen=True)
class WolfInterval:
    """A wolf interval: between two pitches that doesn't close cleanly."""

    from_semitone: int
    to_semitone: int
    expected_cents: float
    actual_cents: float

    @property
    def deviation(self) -> float:
        return self.actual_cents - self.expected_cents


def wolf_fifths(system: str, threshold_cents: float = 10.0) -> list[WolfInterval]:
    """Find fifths in ``system`` that deviate from 702 cents by > threshold.

    For ``system="equal"`` there are none. For ``"meantone"`` and
    ``"pythagorean"`` we walk all 12 pairs (i, i+7 mod 12), compute the
    actual cents of the fifth in each starting position by accumulating
    successive intervals, and flag those exceeding the threshold.
    """
    out: list[WolfInterval] = []
    expected = 1200 * log2(1.5)  # 701.955 cents — the just fifth
    for i in range(12):
        # the fifth starting at i and ending at (i+7) is the difference of
        # the two scale-degree cent values: cents(i+7) - cents(i)
        c1 = interval_cents(system, i)
        c2 = interval_cents(system, i + 7)
        actual = c2 - c1
        # normalise to [0, 1200)
        actual %= 1200
        if abs(actual - expected) > threshold_cents:
            out.append(WolfInterval(i, (i + 7) % 12, expected, actual))
    return out
