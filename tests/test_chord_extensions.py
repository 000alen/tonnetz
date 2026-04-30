"""Tests for chord_extensions module."""

import pytest

from tonnetz.core.pitch import PitchClass, Chord
from tonnetz.core.chord_extensions import ExtendedChord, from_symbol


C = PitchClass(0)
Cs = PitchClass(1)
D = PitchClass(2)
Eb = PitchClass(3)
E = PitchClass(4)
F = PitchClass(5)
Fs = PitchClass(6)
G = PitchClass(7)
Ab = PitchClass(8)
A = PitchClass(9)
Bb = PitchClass(10)
B = PitchClass(11)


class TestSeventhChords:
    def test_dominant7(self):
        c7 = ExtendedChord.dominant_seventh(C)
        assert c7.intervals() == (0, 4, 7, 10)

    def test_major7(self):
        cmaj7 = ExtendedChord.major_seventh(C)
        assert cmaj7.intervals() == (0, 4, 7, 11)

    def test_minor7(self):
        cm7 = ExtendedChord.minor_seventh(C)
        assert cm7.intervals() == (0, 3, 7, 10)

    def test_minor_major7(self):
        cmM7 = ExtendedChord.minor_major_seventh(C)
        assert cmM7.intervals() == (0, 3, 7, 11)

    def test_half_diminished_7(self):
        # Cm7b5 = C Eb Gb Bb
        c = ExtendedChord.half_diminished_seventh(C)
        assert c.intervals() == (0, 3, 6, 10)

    def test_fully_diminished_7(self):
        # Co7 = C Eb Gb Bbb (=A)
        c = ExtendedChord.fully_diminished_seventh(C)
        assert c.intervals() == (0, 3, 6, 9)


class TestExtensions:
    def test_dom9(self):
        # C9 = C E G Bb D
        c9 = ExtendedChord.ninth(C, base="dominant")
        ints = c9.intervals()
        assert 2 in ints  # 9th = D = +2 mod 12
        assert 10 in ints
        assert 4 in ints

    def test_dom13(self):
        c13 = ExtendedChord.thirteenth(C, base="dominant")
        ints = c13.intervals()
        # 13 = M6 = +9 mod 12; 11 = +5; 9 = +2; 7 = +10; 3rd = +4; root = 0
        assert {0, 2, 4, 5, 9, 10}.issubset(set(ints))

    def test_sus2(self):
        c = ExtendedChord.sus2(C)
        assert c.intervals() == (0, 2, 7)

    def test_sus4(self):
        c = ExtendedChord.sus4(C)
        assert c.intervals() == (0, 5, 7)


class TestAlterations:
    def test_seven_b5(self):
        ch = from_symbol("C7b5")
        ints = ch.intervals()
        # 0, 4, 6 (b5), 10
        assert 6 in ints
        assert 7 not in ints
        assert 10 in ints

    def test_seven_sharp9(self):
        ch = from_symbol("C7#9")
        ints = ch.intervals()
        # 0, 4, 7, 10, 3 (#9 = +15 mod 12 = 3)
        assert 3 in ints
        assert 10 in ints

    def test_seven_b9(self):
        ch = from_symbol("C7b9")
        ints = ch.intervals()
        assert 1 in ints  # b9 = +13 mod 12 = 1


class TestNeapolitan:
    def test_neapolitan_c(self):
        # Neapolitan in C is Db major
        n = ExtendedChord.neapolitan(C)
        # root = Db (1), and pcs include Db, F, Ab
        pcs = {pc.value for pc in n.pitch_classes()}
        assert 1 in pcs and 5 in pcs and 8 in pcs


class TestAugmentedSixth:
    def test_italian_aug6_in_C(self):
        # In C major: It+6 = Ab - C - F#
        ch = ExtendedChord.italian_augmented_sixth(C)
        pcs = {pc.value for pc in ch.pitch_classes()}
        assert 8 in pcs   # Ab
        assert 0 in pcs   # C
        assert 6 in pcs   # F# (Ab + 10 = F#)
        assert len(pcs) == 3

    def test_french_aug6_in_C(self):
        # Fr+6: Ab C D F#
        ch = ExtendedChord.french_augmented_sixth(C)
        pcs = {pc.value for pc in ch.pitch_classes()}
        assert pcs == {8, 0, 2, 6}

    def test_german_aug6_in_C(self):
        # Ger+6: Ab C Eb F# (enharmonically Ab dom7)
        ch = ExtendedChord.german_augmented_sixth(C)
        pcs = {pc.value for pc in ch.pitch_classes()}
        assert pcs == {8, 0, 3, 6}


class TestFromSymbol:
    def test_basic_major(self):
        ch = from_symbol("C")
        assert ch.root.value == 0
        assert ch.quality == "major"

    def test_minor(self):
        ch = from_symbol("Dm")
        assert ch.root.value == 2
        assert ch.quality == "minor"

    def test_maj7(self):
        ch = from_symbol("Cmaj7")
        assert ch.intervals() == (0, 4, 7, 11)

    def test_dom7(self):
        ch = from_symbol("G7")
        assert ch.root.value == 7
        assert 10 in ch.intervals()

    def test_min7(self):
        ch = from_symbol("Dm7")
        assert ch.root.value == 2
        assert ch.intervals() == (0, 3, 7, 10)

    def test_half_diminished(self):
        ch = from_symbol("Bø7")
        assert ch.intervals() == (0, 3, 6, 10)

    def test_fully_diminished(self):
        ch = from_symbol("Co7")
        assert ch.intervals() == (0, 3, 6, 9)

    def test_slash_chord(self):
        ch = from_symbol("C/E")
        assert ch.bass is not None and ch.bass.value == 4

    def test_sus4(self):
        ch = from_symbol("Csus4")
        assert ch.intervals() == (0, 5, 7)

    def test_sharp_root(self):
        ch = from_symbol("F#m7")
        assert ch.root.value == 6
        assert ch.intervals() == (0, 3, 7, 10)

    def test_unknown_raises(self):
        with pytest.raises(ValueError):
            from_symbol("NotARealChord!!")
