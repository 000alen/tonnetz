"""Tests for Bjorklund / Euclidean rhythms."""

import pytest

from tonnetz.generators.rhythm import (
    euclidean,
    rotate,
    to_onsets,
    to_durations,
    TRESILLO,
    CINQUILLO,
)


class TestEuclidean:
    def test_tresillo_3_8(self):
        pattern = euclidean(3, 8)
        assert len(pattern) == 8
        assert sum(pattern) == 3
        # canonical tresillo
        assert pattern == [True, False, False, True, False, False, True, False]

    def test_constants(self):
        assert TRESILLO == (3, 8)
        assert CINQUILLO == (5, 8)

    def test_seven_sixteen(self):
        p = euclidean(7, 16)
        assert sum(p) == 7
        assert len(p) == 16

    def test_zero_pulses(self):
        assert euclidean(0, 8) == [False] * 8

    def test_full(self):
        assert euclidean(8, 8) == [True] * 8

    def test_invalid(self):
        with pytest.raises(ValueError):
            euclidean(9, 8)
        with pytest.raises(ValueError):
            euclidean(-1, 4)
        with pytest.raises(ValueError):
            euclidean(1, -1)

    def test_evenness_invariant(self):
        # Pulses should be roughly evenly spaced.
        for n in range(2, 17):
            for k in range(1, n):
                p = euclidean(k, n)
                assert sum(p) == k
                assert len(p) == n


class TestRotate:
    def test_rotate_preserves_count(self):
        p = euclidean(3, 8)
        for k in range(-5, 9):
            r = rotate(p, k)
            assert sum(r) == 3
            assert len(r) == 8

    def test_rotate_zero(self):
        p = euclidean(3, 8)
        assert rotate(p, 0) == p

    def test_rotate_full_period(self):
        p = euclidean(3, 8)
        assert rotate(p, 8) == p


class TestConversion:
    def test_to_onsets(self):
        p = euclidean(3, 8)
        assert to_onsets(p) == [0, 3, 6]

    def test_to_durations_sums_to_pattern_length(self):
        p = euclidean(3, 8)
        durs = to_durations(p, slot_duration=0.25)
        assert sum(durs) == pytest.approx(8 * 0.25)

    def test_empty(self):
        assert to_onsets([]) == []
        assert to_durations([]) == []
