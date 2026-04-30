"""Tests for FormGraph (form_graph module)."""

import pytest

from tonnetz.core.form_graph import (
    FormGraph,
    FormBlock,
    FormPlan,
    PHI,
    _golden_split,
    _diatonic_triad,
)
from tonnetz.core.pitch import PitchClass, Chord


class TestGoldenSplit:
    def test_total_preserved(self):
        for n in range(2, 6):
            for total in (16, 24, 64, 80, 100):
                parts = _golden_split(total, n)
                assert sum(parts) == total
                assert len(parts) == n
                assert all(p >= 2 for p in parts)

    def test_decreasing_weights(self):
        parts = _golden_split(80, 3)
        # Each successive section should be ~ smaller (per phi^-i weights),
        # before any rounding adjustments to the last entry.
        assert parts[0] >= parts[1]


class TestDiatonicTriad:
    def test_major_i_iv_v(self):
        c = PitchClass.from_name("C")
        I = _diatonic_triad(c, "major", 1)
        IV = _diatonic_triad(c, "major", 4)
        V = _diatonic_triad(c, "major", 5)
        assert I.root().name() == "C"
        assert I.quality() == "major"
        assert IV.root().name() == "F"
        assert IV.quality() == "major"
        assert V.root().name() == "G"
        assert V.quality() == "major"

    def test_minor_i(self):
        f = PitchClass.from_name("F")
        i = _diatonic_triad(f, "minor", 1)
        assert i.root().name() == "F"
        assert i.quality() == "minor"


class TestSonataForm:
    def test_total_bars(self):
        plan = FormGraph.sonata(PitchClass.from_name("F"), "minor", total_bars=64)
        assert plan.total_bars() == 64

    def test_three_blocks(self):
        plan = FormGraph.sonata(PitchClass.from_name("F"), "minor", total_bars=48)
        assert len(plan.in_order()) == 3
        names = [b.name for b in plan.in_order()]
        assert names == ["exposition", "development", "recapitulation"]

    def test_keys(self):
        f = PitchClass.from_name("F")
        plan = FormGraph.sonata(f, "minor", total_bars=48)
        blocks = plan.in_order()
        assert blocks[0].key.name() == "F"        # exposition starts in tonic
        assert blocks[2].key.name() == "F"        # recap returns to tonic
        # development should be in the dominant key area
        assert blocks[1].key.name() == "C"


class TestRondoForm:
    def test_aba_pattern(self):
        plan = FormGraph.rondo(PitchClass.from_name("C"), "major", total_bars=80)
        labels = [b.name for b in plan.in_order()]
        assert labels == ["A", "B", "A'", "C", "A''"]
        assert plan.total_bars() == 80


class TestVariations:
    def test_theme_plus_n(self):
        plan = FormGraph.variations(
            PitchClass.from_name("F"), "major", n_variations=4, theme_bars=8
        )
        names = [b.name for b in plan.in_order()]
        assert names[0] == "theme"
        assert len(names) == 5  # theme + 4 variations
        # theme + each variation share the same harmonic skeleton length
        for b in plan.in_order():
            assert b.bars == 8


class TestScherzo:
    def test_scherzo_aba(self):
        plan = FormGraph.scherzo_aba(PitchClass.from_name("F"), "minor", total_bars=36)
        labels = [b.name for b in plan.in_order()]
        assert labels == ["A", "Trio", "A_dc"]
        assert plan.total_bars() == 36
        # Trio modulates to a contrasting key
        assert plan.in_order()[1].mode != "minor"
