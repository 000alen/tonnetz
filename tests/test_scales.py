"""Tests for scales module."""

import pytest

from tonnetz.core.pitch import PitchClass, Pitch, Chord
from tonnetz.core.scales import Scale, SCALE_PATTERNS


C = PitchClass(0)
D = PitchClass(2)
E = PitchClass(4)
F = PitchClass(5)
G = PitchClass(7)
A = PitchClass(9)
B = PitchClass(11)


class TestScaleConstruction:
    def test_major(self):
        s = Scale.major(C)
        names = [pc.name() for pc in s.pitch_classes()]
        assert names == ["C", "D", "E", "F", "G", "A", "B"]

    def test_natural_minor(self):
        s = Scale.natural_minor(A)
        names = [pc.name() for pc in s.pitch_classes()]
        # A minor: A B C D E F G
        assert names == ["A", "B", "C", "D", "E", "F", "G"]

    def test_harmonic_minor(self):
        s = Scale.harmonic_minor(A)
        names = [pc.name() for pc in s.pitch_classes()]
        # A harmonic minor: A B C D E F G#
        assert names == ["A", "B", "C", "D", "E", "F", "G#"]

    def test_melodic_minor(self):
        s = Scale.melodic_minor(A)
        # ascending: A B C D E F# G#
        names = [pc.name() for pc in s.pitch_classes()]
        assert names == ["A", "B", "C", "D", "E", "F#", "G#"]

    def test_all_modes_construct(self):
        for mode in SCALE_PATTERNS:
            s = Scale.from_mode(C, mode)
            assert s.tonic == C
            assert 0 in s.intervals

    def test_unknown_mode_raises(self):
        with pytest.raises(ValueError):
            Scale.from_mode(C, "zorgon")

    def test_from_intervals_dedup(self):
        s = Scale.from_intervals(C, [0, 2, 4, 5, 7, 9, 11], "major")
        assert s.intervals == (0, 2, 4, 5, 7, 9, 11)

    def test_from_intervals_requires_tonic(self):
        with pytest.raises(ValueError):
            Scale.from_intervals(C, [2, 4, 5, 7], "broken")


class TestScaleStructure:
    def test_degree(self):
        s = Scale.major(C)
        assert s.degree(1).value == C.value
        assert s.degree(5).value == G.value
        # wrapping
        assert s.degree(8).value == C.value

    def test_interval_pattern_major(self):
        s = Scale.major(C)
        assert s.interval_pattern() == (2, 2, 1, 2, 2, 2, 1)

    def test_interval_pattern_natural_minor(self):
        s = Scale.natural_minor(A)
        assert s.interval_pattern() == (2, 1, 2, 2, 1, 2, 2)

    def test_contains(self):
        s = Scale.major(C)
        assert s.contains(E)
        assert not s.contains(PitchClass(1))  # C#
        assert s.contains(Pitch(E, 4))

    def test_chromatic_contains_all(self):
        s = Scale.from_mode(C, "chromatic")
        for v in range(12):
            assert s.contains(PitchClass(v))

    def test_whole_tone_length(self):
        s = Scale.from_mode(C, "whole_tone")
        assert len(s) == 6


class TestScaleTransform:
    def test_transpose(self):
        s = Scale.major(C).transpose(7)
        assert s.tonic.value == G.value
        assert s.mode == "major"
        # G major contains F#
        assert s.contains(PitchClass(6))

    def test_parallel_mode(self):
        c_major = Scale.major(C)
        c_minor = c_major.parallel_mode("natural_minor")
        assert c_minor.tonic.value == C.value
        assert c_minor.contains(PitchClass(3))  # Eb

    def test_relative_minor(self):
        c_major = Scale.major(C)
        a_minor = c_major.relative_minor()
        assert a_minor.tonic.value == A.value
        assert a_minor.mode == "natural_minor"
        # both have same pitch class set
        assert {pc.value for pc in c_major.pitch_classes()} == {pc.value for pc in a_minor.pitch_classes()}

    def test_relative_major(self):
        a_minor = Scale.natural_minor(A)
        c_major = a_minor.relative_major()
        assert c_major.tonic.value == C.value


class TestDiatonicChords:
    def test_major_triads(self):
        s = Scale.major(C)
        chords = s.diatonic_chords(3)
        # I = C major, ii = D minor, iii = E minor, IV = F major,
        # V = G major, vi = A minor, viio = B dim
        assert chords[0].quality() == "major"   # I
        assert chords[1].quality() == "minor"   # ii
        assert chords[2].quality() == "minor"   # iii
        assert chords[3].quality() == "major"   # IV
        assert chords[4].quality() == "major"   # V
        assert chords[5].quality() == "minor"   # vi
        assert chords[6].quality() == "diminished"  # viio

    def test_natural_minor_triads(self):
        s = Scale.natural_minor(A)
        chords = s.diatonic_chords(3)
        # i = A min, iio = B dim, III = C maj, iv = D min, v = E min, VI = F maj, VII = G maj
        assert chords[0].quality() == "minor"
        assert chords[1].quality() == "diminished"
        assert chords[2].quality() == "major"
        assert chords[3].quality() == "minor"
        assert chords[4].quality() == "minor"
        assert chords[5].quality() == "major"
        assert chords[6].quality() == "major"

    def test_seventh_chords(self):
        s = Scale.major(C)
        v7 = s.diatonic_chord(5, 4)
        # V7 in C: G B D F
        expected = {G.value, B.value, D.value, F.value}
        assert {pc.value for pc in v7.pitch_classes} == expected

    def test_seventh_chord_count(self):
        s = Scale.major(C)
        chords = s.diatonic_chords(4)
        assert len(chords) == 7
        for c in chords:
            assert len(c.pitch_classes) == 4
