"""Melodic analysis utilities.

A melody is a sequence of ``Pitch`` objects (or rests). This module provides
descriptive statistics and pattern detection: contour, range, tessitura,
climax, interval distribution, sequence detection, and phrase boundaries.

All functions are pure: they take a sequence and return descriptive data.
"""

from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Sequence

from .pitch import Pitch


# ---------------------------------------------------------------- contour
class Contour(Enum):
    ASCENDING = "ascending"
    DESCENDING = "descending"
    ARCH = "arch"               # up then down
    INVERTED_ARCH = "inverted_arch"  # down then up
    STATIONARY = "stationary"   # ≤ 1 semitone total movement
    UNDULATING = "undulating"   # multiple direction changes, no clear shape


def contour(melody: Sequence[Pitch]) -> Contour:
    """Classify the overall melodic contour."""
    if len(melody) < 2:
        return Contour.STATIONARY

    midi = [p.midi_number() for p in melody]
    span = max(midi) - min(midi)
    if span <= 1:
        return Contour.STATIONARY

    apex = midi.index(max(midi))
    nadir = midi.index(min(midi))

    n = len(midi)
    # arch: peak in the middle, lower at both ends
    if 0 < apex < n - 1 and midi[0] < midi[apex] and midi[-1] < midi[apex]:
        # also check the descent isn't dominated by another peak
        return Contour.ARCH
    if 0 < nadir < n - 1 and midi[0] > midi[nadir] and midi[-1] > midi[nadir]:
        return Contour.INVERTED_ARCH
    if midi[-1] > midi[0] and apex == n - 1:
        return Contour.ASCENDING
    if midi[-1] < midi[0] and nadir == n - 1:
        return Contour.DESCENDING
    return Contour.UNDULATING


# ---------------------------------------------------------------- range
@dataclass(frozen=True)
class RangeInfo:
    lowest: Pitch
    highest: Pitch
    span_semitones: int

    @property
    def span_octaves(self) -> float:
        return self.span_semitones / 12


def range_info(melody: Sequence[Pitch]) -> RangeInfo:
    if not melody:
        raise ValueError("Cannot compute range of empty melody")
    lo = min(melody, key=lambda p: p.midi_number())
    hi = max(melody, key=lambda p: p.midi_number())
    return RangeInfo(lo, hi, hi.midi_number() - lo.midi_number())


def tessitura(melody: Sequence[Pitch], percentile: float = 0.8) -> tuple[int, int]:
    """Return the (low, high) MIDI bounds of the central ``percentile`` of notes.

    For percentile=0.8 we trim 10% from each tail. This captures the "main
    register" the melody actually inhabits, ignoring outliers.
    """
    if not melody:
        raise ValueError("Cannot compute tessitura of empty melody")
    midi = sorted(p.midi_number() for p in melody)
    n = len(midi)
    trim = int(n * (1 - percentile) / 2)
    if trim * 2 >= n:
        return (midi[0], midi[-1])
    return (midi[trim], midi[n - 1 - trim])


def climax(melody: Sequence[Pitch]) -> tuple[int, Pitch]:
    """Return ``(index, pitch)`` of the highest note in the melody.

    If the maximum occurs multiple times, returns the first occurrence.
    """
    if not melody:
        raise ValueError("Empty melody has no climax")
    best_i = 0
    best = melody[0]
    for i, p in enumerate(melody):
        if p.midi_number() > best.midi_number():
            best = p
            best_i = i
    return best_i, best


# ---------------------------------------------------------------- intervals
def interval_distribution(melody: Sequence[Pitch]) -> dict[int, int]:
    """Count intervals between consecutive notes (signed semitones)."""
    counts: Counter[int] = Counter()
    for i in range(1, len(melody)):
        d = melody[i].midi_number() - melody[i - 1].midi_number()
        counts[d] += 1
    return dict(counts)


def stepwise_ratio(melody: Sequence[Pitch]) -> float:
    """Fraction of intervals that are stepwise (≤ 2 semitones)."""
    if len(melody) < 2:
        return 0.0
    steps = 0
    total = 0
    for i in range(1, len(melody)):
        d = abs(melody[i].midi_number() - melody[i - 1].midi_number())
        if d > 0:
            total += 1
            if d <= 2:
                steps += 1
    return steps / total if total else 0.0


# ---------------------------------------------------------------- sequences
@dataclass(frozen=True)
class SequenceMatch:
    """A repeated transposed pattern in the melody.

    The pattern is the interval contour ``intervals`` (length L-1 for a
    pattern of L notes). It appears at the melody indices listed in
    ``positions``, each with a transposition offset (relative to the first
    occurrence's starting pitch).
    """
    pattern_length: int                  # in notes
    intervals: tuple[int, ...]           # the interval pattern (signed)
    positions: tuple[int, ...]           # starting indices in the melody
    transpositions: tuple[int, ...]      # semitone offset for each position


def find_sequences(
    melody: Sequence[Pitch],
    pattern_length: int = 3,
    min_occurrences: int = 2,
) -> list[SequenceMatch]:
    """Find repeated transposed patterns of ``pattern_length`` notes.

    A "sequence" in the musical sense is a melodic pattern that recurs at
    different pitch levels but with the same shape (intervals). We compare
    interval signatures, not absolute pitches.
    """
    if pattern_length < 2 or len(melody) < pattern_length:
        return []

    # build intervallic signatures of every (pattern_length)-window
    signatures: dict[tuple[int, ...], list[int]] = {}
    for i in range(len(melody) - pattern_length + 1):
        sig: tuple[int, ...] = tuple(
            melody[i + j + 1].midi_number() - melody[i + j].midi_number()
            for j in range(pattern_length - 1)
        )
        signatures.setdefault(sig, []).append(i)

    matches: list[SequenceMatch] = []
    for sig, positions in signatures.items():
        if len(positions) >= min_occurrences:
            base = melody[positions[0]].midi_number()
            transpositions = tuple(
                melody[p].midi_number() - base for p in positions
            )
            matches.append(SequenceMatch(
                pattern_length=pattern_length,
                intervals=sig,
                positions=tuple(positions),
                transpositions=transpositions,
            ))
    # prefer longer patterns and more occurrences first
    matches.sort(key=lambda m: (-len(m.positions), -m.pattern_length))
    return matches


# ---------------------------------------------------------------- phrases
def phrase_boundaries_by_rest(
    notes: Sequence[Optional[Pitch]],
    durations: Sequence[float],
    min_rest_beats: float = 1.0,
) -> list[int]:
    """Find phrase boundaries marked by rests.

    Returns indices i such that a rest of >= ``min_rest_beats`` ends just
    before notes[i] (i.e. the new phrase starts at i).
    """
    out: list[int] = []
    for i in range(1, len(notes)):
        if notes[i - 1] is None and durations[i - 1] >= min_rest_beats:
            out.append(i)
    return out


def phrase_boundaries_by_contour(
    melody: Sequence[Pitch],
    big_leap: int = 5,
) -> list[int]:
    """Find phrase boundaries by direction-change-after-leap heuristic.

    Boundaries fall after a leap of >= ``big_leap`` semitones followed by a
    direction change. Returns indices of starts of new phrases.
    """
    out: list[int] = []
    for i in range(1, len(melody) - 1):
        d1 = melody[i].midi_number() - melody[i - 1].midi_number()
        d2 = melody[i + 1].midi_number() - melody[i].midi_number()
        if abs(d1) >= big_leap and d1 * d2 < 0:
            out.append(i + 1)
    return out


def phrase_boundaries_by_cadence(
    melody: Sequence[Pitch],
    cadence_positions: Sequence[int],
) -> list[int]:
    """Trivially convert cadence positions to phrase-start indices.

    A cadence at position ``k`` (last chord of phrase) implies the next
    phrase starts at ``k + 1``.
    """
    return [k + 1 for k in cadence_positions if 0 <= k + 1 < len(melody)]
