"""Tests for motif transformations."""

import pytest

from tonnetz.core.motif import Motif, MotifNote, RealizedMotif
from tonnetz.core.pitch import Pitch, PitchClass, Chord


def _intervals(m: Motif) -> list[int]:
    return [n.interval for n in m.notes]


def _durations(m: Motif) -> list[float]:
    return [n.duration for n in m.notes]


class TestMotifBasic:
    def test_from_intervals(self):
        m = Motif.from_intervals([0, 3, 7, 5, 3], duration=0.5)
        assert len(m) == 5
        assert _intervals(m) == [0, 3, 7, 5, 3]
        assert all(n.duration == 0.5 for n in m.notes)

    def test_from_tuples(self):
        m = Motif.from_tuples([(0, 1.0), (3, 0.5, "staccato"), (7, 2.0)])
        assert _intervals(m) == [0, 3, 7]
        assert _durations(m) == [1.0, 0.5, 2.0]
        assert m.notes[1].articulation == "staccato"

    def test_total_duration(self):
        m = Motif.from_intervals([0, 3, 7], duration=1.5)
        assert m.total_duration() == pytest.approx(4.5)


class TestGroupOps:
    def setup_method(self):
        self.m = Motif.from_intervals([0, 3, 7, 5, 3], duration=1.0)

    def test_transpose(self):
        out = self.m.transpose(5)
        assert _intervals(out) == [5, 8, 12, 10, 8]
        # durations untouched
        assert _durations(out) == _durations(self.m)

    def test_invert_default_axis(self):
        # Default axis = first interval (0). Invert: 2*0 - x = -x
        out = self.m.invert()
        assert _intervals(out) == [0, -3, -7, -5, -3]

    def test_invert_explicit_axis(self):
        out = self.m.invert(axis=4)
        assert _intervals(out) == [8, 5, 1, 3, 5]

    def test_retrograde(self):
        out = self.m.retrograde()
        assert _intervals(out) == [3, 5, 7, 3, 0]
        assert _durations(out) == [1.0, 1.0, 1.0, 1.0, 1.0]

    def test_augment(self):
        out = self.m.augment(2.0)
        assert _durations(out) == [2.0, 2.0, 2.0, 2.0, 2.0]
        assert _intervals(out) == _intervals(self.m)

    def test_diminish(self):
        out = self.m.diminish(2.0)
        assert _durations(out) == [0.5, 0.5, 0.5, 0.5, 0.5]

    def test_invalid_factors(self):
        with pytest.raises(ValueError):
            self.m.augment(0)
        with pytest.raises(ValueError):
            self.m.diminish(-1)

    def test_retrograde_inversion(self):
        out = self.m.retrograde_inversion()
        # invert (axis=0): [0,-3,-7,-5,-3] then retrograde
        assert _intervals(out) == [-3, -5, -7, -3, 0]

    def test_transformations_are_pure(self):
        """Transformations must not mutate the source motif."""
        original = list(self.m.notes)
        self.m.transpose(7)
        self.m.invert()
        self.m.retrograde()
        self.m.augment(2)
        self.m.diminish(2)
        assert list(self.m.notes) == original


class TestRealisation:
    def test_realize_at(self):
        m = Motif.from_intervals([0, 3, 7])
        root = Pitch(PitchClass.from_name("F"), 4)  # F4
        pitches = m.realize_at(root)
        assert [p.name() for p in pitches] == ["F4", "G#4", "C5"]

    def test_sequence_through_progression(self):
        m = Motif.from_intervals([0, 3, 7])
        prog = [Chord.major(PitchClass.from_name("C")),
                Chord.major(PitchClass.from_name("G"))]
        instances = m.sequence(prog, base_octave=4)
        assert len(instances) == 2
        assert isinstance(instances[0], RealizedMotif)
        assert instances[0].root.name() == "C4"
        assert instances[1].root.name() == "G4"
        # Pitches transposed accordingly
        c_pitches = [p.name() for p in instances[0].pitches()]
        g_pitches = [p.name() for p in instances[1].pitches()]
        assert c_pitches == ["C4", "D#4", "G4"]
        assert g_pitches == ["G4", "A#4", "D5"]
