"""Tests for melody_analysis module."""

import pytest

from tonnetz.core.pitch import PitchClass, Pitch
from tonnetz.core.melody_analysis import (
    Contour,
    contour,
    range_info,
    tessitura,
    climax,
    interval_distribution,
    stepwise_ratio,
    find_sequences,
    phrase_boundaries_by_rest,
    phrase_boundaries_by_contour,
    phrase_boundaries_by_cadence,
)


C = PitchClass(0)
D = PitchClass(2)
E = PitchClass(4)
F = PitchClass(5)
G = PitchClass(7)
A = PitchClass(9)
B = PitchClass(11)


def p(pc: PitchClass, octave: int = 4) -> Pitch:
    return Pitch(pc, octave)


class TestContour:
    def test_ascending(self):
        m = [p(C), p(D), p(E), p(F)]
        assert contour(m) == Contour.ASCENDING

    def test_descending(self):
        m = [p(F), p(E), p(D), p(C)]
        assert contour(m) == Contour.DESCENDING

    def test_arch(self):
        m = [p(C), p(E), p(G), p(E), p(C)]
        assert contour(m) == Contour.ARCH

    def test_inverted_arch(self):
        m = [p(G, 5), p(E), p(C), p(E), p(G, 5)]
        assert contour(m) == Contour.INVERTED_ARCH

    def test_stationary(self):
        m = [p(C), p(C), p(C)]
        assert contour(m) == Contour.STATIONARY

    def test_single_note(self):
        m = [p(C)]
        assert contour(m) == Contour.STATIONARY


class TestRange:
    def test_range_basic(self):
        m = [p(C, 4), p(E, 4), p(G, 5), p(D, 4)]
        info = range_info(m)
        assert info.lowest.midi_number() == 60
        assert info.highest.midi_number() == 79  # G5
        assert info.span_semitones == 19
        assert info.span_octaves > 1.5

    def test_tessitura(self):
        m = [p(C, 3)] + [p(E, 4)] * 8 + [p(G, 6)]
        lo, hi = tessitura(m, percentile=0.6)
        # central 60% trims both extremes
        assert lo == 64  # E4
        assert hi == 64

    def test_climax(self):
        m = [p(C, 4), p(G, 5), p(E, 4), p(F, 4)]
        idx, pitch = climax(m)
        assert idx == 1
        assert pitch.midi_number() == 79


class TestIntervals:
    def test_distribution(self):
        m = [p(C), p(D), p(E), p(D)]
        dist = interval_distribution(m)
        assert dist[2] == 2  # C->D and D->E
        assert dist[-2] == 1  # E->D

    def test_stepwise_ratio(self):
        m = [p(C), p(D), p(E), p(C, 5)]   # last is leap of 8 semitones
        ratio = stepwise_ratio(m)
        # 2 steps, 1 leap -> 2/3
        assert abs(ratio - 2 / 3) < 1e-6


class TestSequences:
    def test_simple_sequence(self):
        # C-D-E (up step+step), repeated starting on F
        m = [p(C), p(D), p(E), p(F), p(G), p(A)]
        seqs = find_sequences(m, pattern_length=3, min_occurrences=2)
        # Pattern (2,2) appears at 0 and 3
        assert any(seq.intervals == (2, 2) and 0 in seq.positions and 3 in seq.positions for seq in seqs)

    def test_no_match(self):
        m = [p(C), p(D), p(E)]
        seqs = find_sequences(m, pattern_length=3, min_occurrences=2)
        assert seqs == []


class TestPhrases:
    def test_rest_boundaries(self):
        notes = [p(C), p(D), None, p(E), p(F)]
        durations = [1.0, 1.0, 1.5, 1.0, 1.0]
        bounds = phrase_boundaries_by_rest(notes, durations, min_rest_beats=1.0)
        assert bounds == [3]

    def test_contour_boundaries(self):
        # Big leap up then down -> boundary
        m = [p(C, 4), p(C, 5), p(B, 4), p(A, 4)]
        bounds = phrase_boundaries_by_contour(m, big_leap=5)
        # leap from C4 to C5 (12 semitones), then down to B4 -> boundary at index 2
        assert 2 in bounds

    def test_cadence_boundaries(self):
        m = [p(C)] * 8
        bounds = phrase_boundaries_by_cadence(m, cadence_positions=[3])
        assert bounds == [4]
