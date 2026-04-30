"""Euclidean rhythm generation (Bjorklund's algorithm).

Given k pulses to distribute over n slots as evenly as possible, return a
boolean pattern. Many world-music rhythms (tresillo, cinquillo, bossa,
cinquillo cubano) emerge naturally from (k, n) choices.
"""

from __future__ import annotations
from typing import List, Sequence


def euclidean(pulses: int, slots: int) -> List[bool]:
    """Bjorklund's algorithm.

    Args:
        pulses: number of onsets (k)
        slots:  total positions (n)

    Returns a list of length `slots` with True at onset positions.

    >>> euclidean(3, 8)  # tresillo
    [True, False, False, True, False, False, True, False]
    """
    if slots < 0:
        raise ValueError("slots must be >= 0")
    if pulses < 0 or pulses > slots:
        raise ValueError("pulses must be in [0, slots]")
    if slots == 0:
        return []
    if pulses == 0:
        return [False] * slots
    if pulses == slots:
        return [True] * slots

    # Bjorklund: each "front" element starts as [True], each "back" as [False].
    # Iteratively concatenate minority into majority until at most one extra.
    front: list[list[bool]] = [[True] for _ in range(pulses)]
    back: list[list[bool]] = [[False] for _ in range(slots - pulses)]

    while len(back) > 1:
        moves = min(len(front), len(back))
        new_front = [front[i] + back[i] for i in range(moves)]
        leftover_front = front[moves:]
        leftover_back = back[moves:]
        front = new_front + leftover_front
        back = leftover_back
        if not front:
            front = back
            back = []
            break

    pattern: list[bool] = []
    for chunk in front + back:
        pattern.extend(chunk)
    return pattern


def rotate(pattern: Sequence[bool], offset: int) -> List[bool]:
    """Rotate the pattern left by `offset` (negative = right)."""
    n = len(pattern)
    if n == 0:
        return []
    k = offset % n
    return list(pattern[k:]) + list(pattern[:k])


def to_onsets(pattern: Sequence[bool]) -> List[int]:
    """Convert boolean pattern to list of onset indices."""
    return [i for i, x in enumerate(pattern) if x]


def to_durations(pattern: Sequence[bool], slot_duration: float = 0.25) -> List[float]:
    """Convert boolean pattern to event durations.

    Each onset gets a duration equal to (number of trailing rests + 1) * slot.
    Useful for turning Euclidean patterns into rhythmic note durations that
    sum to the full bar length.
    """
    n = len(pattern)
    if n == 0:
        return []
    onsets = to_onsets(pattern)
    if not onsets:
        return []
    durations: list[float] = []
    for i, idx in enumerate(onsets):
        next_idx = onsets[i + 1] if i + 1 < len(onsets) else n + onsets[0]
        durations.append((next_idx - idx) * slot_duration)
    return durations


# ----------------------------------------------------- well-known patterns
TRESILLO = (3, 8)
CINQUILLO = (5, 8)
SEPTUPLE_16 = (7, 16)
BOSSA = (5, 16)
RUMBA = (5, 8)
SOUKOUS = (3, 7)
