"""Tests for rhythm_transforms module."""

import pytest

from tonnetz.generators.rhythm_transforms import (
    augment,
    diminish,
    hemiola,
    metric_modulation,
    syncopate,
    polyrhythm,
    overlay_polyrhythm,
    additive_rhythm,
    additive_meter_signature,
)


class TestScaling:
    def test_augment(self):
        assert augment([1.0, 0.5], 2) == [2.0, 1.0]

    def test_diminish(self):
        assert diminish([1.0, 0.5], 2) == [0.5, 0.25]

    def test_negative_factor_raises(self):
        with pytest.raises(ValueError):
            augment([1.0], -1)
        with pytest.raises(ValueError):
            diminish([1.0], 0)


class TestHemiola:
    def test_six_eighths_to_two_dotted(self):
        # 6 eighths -> 2 dotted quarters (group=3, swap)
        # total = 6 * 0.5 = 3.0
        durs = [0.5] * 6
        out = hemiola(durs, group=3)
        # output: 2 notes, each 1.5 (dotted quarter)
        assert out == [1.5, 1.5]
        assert sum(out) == sum(durs)

    def test_invalid_length(self):
        with pytest.raises(ValueError):
            hemiola([0.5] * 5, group=3)


class TestMetricModulation:
    def test_basic(self):
        # 60 BPM, dotted half (3) -> half (2) gives 90 BPM
        new = metric_modulation(60, 3, 2)
        assert new == 90.0

    def test_inverse(self):
        # 90 BPM half (2) -> dotted half (3) gives 60 BPM
        new = metric_modulation(90, 2, 3)
        assert new == 60.0

    def test_invalid_subdivision(self):
        with pytest.raises(ValueError):
            metric_modulation(60, 0, 1)


class TestSyncopate:
    def test_shift_right(self):
        p = [True, False, False, True, False, False, True, False]  # tresillo
        s = syncopate(p, shift=1)
        # all onsets moved right by 1
        assert s == [False, True, False, False, True, False, False, True]

    def test_wrap(self):
        p = [True, False, False, False]
        s = syncopate(p, shift=4)
        assert s == p

    def test_negative_shift(self):
        p = [False, True, False, False]
        s = syncopate(p, shift=-1)
        assert s == [True, False, False, False]


class TestPolyrhythm:
    def test_3_against_2_grid(self):
        a, b = overlay_polyrhythm(3, 2)
        # LCM = 6
        assert len(a) == 6
        assert len(b) == 6
        # 3 onsets in a, 2 in b
        assert sum(a) == 3
        assert sum(b) == 2
        # a onsets at 0, 2, 4
        assert [i for i, x in enumerate(a) if x] == [0, 2, 4]
        # b onsets at 0, 3
        assert [i for i, x in enumerate(b) if x] == [0, 3]

    def test_4_against_3(self):
        a, b = overlay_polyrhythm(4, 3)
        assert len(a) == 12
        assert sum(a) == 4
        assert sum(b) == 3

    def test_polyrhythm_overlay_existing_patterns(self):
        a = [True, False, True]   # 3-pattern
        b = [True, False]         # 2-pattern
        out_a, out_b = polyrhythm(a, b)
        assert len(out_a) == 6
        assert len(out_b) == 6


class TestAdditive:
    def test_2_3_2_3(self):
        rhythm = additive_rhythm([2, 3, 2, 3], unit=0.25)
        assert rhythm == [0.5, 0.75, 0.5, 0.75]
        assert sum(rhythm) == 10 * 0.25

    def test_meter_signature(self):
        sig = additive_meter_signature([2, 3, 2])
        assert sig == (7, 8)

    def test_empty(self):
        assert additive_rhythm([], unit=0.25) == []

    def test_invalid_group(self):
        with pytest.raises(ValueError):
            additive_rhythm([0, 3], unit=0.25)
