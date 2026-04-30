"""Rhythmic transformations.

A "rhythm" here is a list of beat durations (floats; e.g. [1.0, 0.5, 0.5]).
A "pulse pattern" is a list of booleans (onsets) over equal slots, as in
:mod:`tonnetz.generators.rhythm`.

Operations:
  - hemiola: 3-against-2 vs 2-against-3 reinterpretation.
  - metric_modulation: convert tempo via a shared subdivision.
  - syncopate: shift onsets by a fractional subdivision.
  - polyrhythm: overlay two patterns of co-prime length.
  - additive_rhythm: build asymmetric meters like 2+3+2 = 7/8.
  - augment / diminish: scale every duration by a factor.

All functions are pure.
"""

from __future__ import annotations
from math import gcd
from typing import List, Sequence


# ---------------------------------------------------------------- scaling
def augment(durations: Sequence[float], factor: float = 2.0) -> list[float]:
    """Multiply every duration by ``factor`` (factor>1 makes longer)."""
    if factor <= 0:
        raise ValueError("factor must be positive")
    return [d * factor for d in durations]


def diminish(durations: Sequence[float], factor: float = 2.0) -> list[float]:
    """Divide every duration by ``factor`` (factor>1 makes shorter)."""
    if factor <= 0:
        raise ValueError("factor must be positive")
    return [d / factor for d in durations]


# ---------------------------------------------------------------- hemiola
def hemiola(durations: Sequence[float], group: int = 3) -> list[float]:
    """Reinterpret ``group`` × 2 as 2 × ``group``.

    Given a list of equal-length durations summing to ``2*group*unit``, this
    regroups them: 6 eighths originally interpreted as 3 dotted-quarters
    (3-against-2) become 2 dotted-quarters (2-against-3) and vice-versa.

    Practically: rebar the durations so that runs of ``group`` become runs
    of ``2``, preserving total duration.
    """
    total = sum(durations)
    n = len(durations)
    if n == 0:
        return []
    if n % (2 * group) != 0:
        raise ValueError(
            f"hemiola requires len(durations) to be a multiple of {2*group}"
        )

    # cycle: emit (group/2) of (2*unit) then (2/group) of (group*unit)
    # equivalently: original: 6 eighths -> 3 quarters (group=3, 6 slots)
    #                hemiola: 6 eighths -> 2 dotted quarters
    unit = total / n
    out: list[float] = []
    chunks = n // (2 * group)
    for _ in range(chunks):
        # output `group` notes of duration 2*unit (the new group)
        for _ in range(2):
            out.append(group * unit)
    return out


# ---------------------------------------------------------------- metric mod
def metric_modulation(
    old_tempo: float,
    old_subdivision: float,
    new_subdivision: float,
) -> float:
    """Compute the new tempo when the subdivision changes.

    All times are in beats. If the old tempo is in QUARTERS-per-minute and
    we keep the absolute duration of ``old_subdivision`` quarters constant
    while reinterpreting that span as ``new_subdivision`` quarters, the new
    quarter-tempo is::

        new_tempo = old_tempo * old_subdivision / new_subdivision

    Example: old 60 BPM with old_sub=3 (dotted half), new_sub=2 (half) ->
    90 BPM (the dotted half becomes the new half note).
    """
    if old_subdivision <= 0 or new_subdivision <= 0:
        raise ValueError("subdivisions must be positive")
    return old_tempo * old_subdivision / new_subdivision


# ---------------------------------------------------------------- syncopate
def syncopate(
    pattern: Sequence[bool],
    shift: int = 1,
) -> list[bool]:
    """Shift every onset right by ``shift`` slots.

    The pattern wraps modulo its length. A negative ``shift`` shifts left.
    """
    n = len(pattern)
    if n == 0:
        return []
    s = shift % n
    out = [False] * n
    for i, on in enumerate(pattern):
        if on:
            out[(i + s) % n] = True
    return out


# ---------------------------------------------------------------- polyrhythm
def polyrhythm(
    pattern_a: Sequence[bool],
    pattern_b: Sequence[bool],
) -> tuple[list[bool], list[bool]]:
    """Overlay two patterns; both stretched to LCM(len_a, len_b).

    Each onset in pattern A is mapped to its position in the common grid;
    same for B. Returns two boolean lists of equal length = LCM.
    """
    if not pattern_a or not pattern_b:
        return [False] * 0, [False] * 0
    a = len(pattern_a)
    b = len(pattern_b)
    L = a * b // gcd(a, b)
    out_a = [False] * L
    out_b = [False] * L
    fa = L // a
    fb = L // b
    for i, on in enumerate(pattern_a):
        if on:
            out_a[i * fa] = True
    for i, on in enumerate(pattern_b):
        if on:
            out_b[i * fb] = True
    return out_a, out_b


def overlay_polyrhythm(a_count: int, b_count: int) -> tuple[list[bool], list[bool]]:
    """Build a polyrhythm of ``a_count`` against ``b_count`` evenly.

    Returns (pattern_a, pattern_b) on a common grid of LCM(a, b) slots.
    """
    if a_count <= 0 or b_count <= 0:
        raise ValueError("counts must be positive")
    L = a_count * b_count // gcd(a_count, b_count)
    out_a = [False] * L
    out_b = [False] * L
    step_a = L // a_count
    step_b = L // b_count
    for i in range(a_count):
        out_a[i * step_a] = True
    for i in range(b_count):
        out_b[i * step_b] = True
    return out_a, out_b


# ---------------------------------------------------------------- additive
def additive_rhythm(groups: Sequence[int], unit: float = 0.25) -> list[float]:
    """Build a rhythm by summing groups.

    For groups=[2, 3, 2, 3] and unit=0.25, returns [0.5, 0.75, 0.5, 0.75]
    which is the canonical 10/8 (2+3+2+3) durational pattern.
    """
    if any(g <= 0 for g in groups):
        raise ValueError("group sizes must be positive")
    return [g * unit for g in groups]


def additive_meter_signature(groups: Sequence[int]) -> tuple[int, int]:
    """Return (numerator, denominator) for an additive meter.

    For groups [2,3,2] returns (7, 8), assuming the unit is the eighth note.
    """
    return (sum(groups), 8)
