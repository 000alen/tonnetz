"""Tests for tuning module."""

import pytest
from fractions import Fraction
from math import log2

from tonnetz.core.tuning import (
    ratio_to_cents,
    cents_to_ratio,
    equal_temperament,
    just_intonation,
    pythagorean,
    meantone,
    interval_cents,
    compare_intervals,
    quarter_comma_meantone_fifth,
    wolf_fifths,
    SYSTEMS,
)


class TestCents:
    def test_ratio_to_cents_octave(self):
        assert ratio_to_cents(2.0) == pytest.approx(1200.0)

    def test_ratio_to_cents_unison(self):
        assert ratio_to_cents(1.0) == 0.0

    def test_pure_fifth_cents(self):
        # 3:2 -> ~701.955 cents
        assert ratio_to_cents(1.5) == pytest.approx(701.955, abs=0.01)

    def test_round_trip(self):
        assert cents_to_ratio(700) == pytest.approx(2 ** (700 / 1200))


class TestEqualTemperament:
    def test_unison(self):
        assert equal_temperament(0) == 1.0

    def test_octave(self):
        assert equal_temperament(12) == pytest.approx(2.0)

    def test_fifth(self):
        # 7 semitones -> 2^(7/12) ≈ 1.4983
        assert equal_temperament(7) == pytest.approx(1.4983, abs=0.0001)


class TestJustIntonation:
    def test_unison(self):
        assert just_intonation(0) == Fraction(1, 1)

    def test_octave(self):
        assert just_intonation(12) == Fraction(2, 1)

    def test_perfect_fifth(self):
        assert just_intonation(7) == Fraction(3, 2)

    def test_major_third(self):
        assert just_intonation(4) == Fraction(5, 4)

    def test_minor_third(self):
        assert just_intonation(3) == Fraction(6, 5)


class TestPythagorean:
    def test_unison(self):
        assert pythagorean(0) == Fraction(1, 1)

    def test_fifth_is_pure(self):
        assert pythagorean(7) == Fraction(3, 2)

    def test_fourth(self):
        # P4 = 4/3 in pythagorean (one fifth down from tonic, raised an octave)
        assert pythagorean(5) == Fraction(4, 3)

    def test_major_second_is_98(self):
        # M2 = (3/2)^2 / 2 = 9/8
        assert pythagorean(2) == Fraction(9, 8)

    def test_pythagorean_third_not_pure(self):
        # Pythagorean M3 = 81/64, NOT 5/4 (the just M3)
        assert pythagorean(4) == Fraction(81, 64)


class TestMeantone:
    def test_unison(self):
        assert meantone(0) == pytest.approx(1.0)

    def test_meantone_third_is_just(self):
        # 1/4-comma meantone is designed so M3 is exactly 5/4
        assert meantone(4) == pytest.approx(1.25, abs=1e-9)

    def test_fifth_is_flat(self):
        # 1/4-comma meantone fifth is ~696.578 cents (just is 701.955)
        cents = ratio_to_cents(meantone(7))
        assert cents == pytest.approx(696.578, abs=0.5)

    def test_quarter_comma_fifth_value(self):
        # 5^(1/4) ≈ 1.4953
        assert quarter_comma_meantone_fifth() == pytest.approx(1.4953, abs=1e-3)


class TestComparisons:
    def test_equal_fifth_700(self):
        assert interval_cents("equal", 7) == 700.0

    def test_just_fifth_702(self):
        assert interval_cents("just", 7) == pytest.approx(701.955, abs=0.01)

    def test_compare_unison(self):
        comp = compare_intervals(0)
        assert all(v == 0.0 for v in comp.values())

    def test_compare_systems(self):
        comp = compare_intervals(7)
        # Equal < Just (~702) < Pythagorean (=702 since pure)
        assert comp["equal"] < comp["just"]
        # meantone is flat
        assert comp["meantone"] < comp["equal"]


class TestWolf:
    def test_equal_no_wolves(self):
        # In 12-TET every fifth is exactly 700 cents — no wolves
        assert wolf_fifths("equal") == []

    def test_meantone_has_wolf(self):
        # 1/4-comma meantone has at least one wolf fifth
        wolves = wolf_fifths("meantone", threshold_cents=10)
        assert len(wolves) >= 1

    def test_pythagorean_has_wolf(self):
        # Pythagorean has the wolf fifth at a specific position
        wolves = wolf_fifths("pythagorean", threshold_cents=10)
        # Pythagorean comma is ~23.5 cents, so the wolf is detected
        assert len(wolves) >= 1
