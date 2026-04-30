"""Tests for cadences module."""

import pytest

from tonnetz.core.pitch import PitchClass, Pitch, Chord, Voicing
from tonnetz.core.cadences import (
    CadenceType,
    detect,
    generate,
    cadential_64,
)


C = PitchClass(0)
D = PitchClass(2)
E = PitchClass(4)
F = PitchClass(5)
G = PitchClass(7)
A = PitchClass(9)
B = PitchClass(11)


class TestGenerate:
    def test_authentic(self):
        chords = generate(CadenceType.PERFECT_AUTHENTIC, C, "major")
        assert chords[0] == Chord.major(G)  # V
        assert chords[1] == Chord.major(C)  # I

    def test_half(self):
        chords = generate(CadenceType.HALF, C, "major")
        assert chords[0] == Chord.major(C)
        assert chords[1] == Chord.major(G)

    def test_plagal(self):
        chords = generate(CadenceType.PLAGAL, C, "major")
        assert chords[0] == Chord.major(F)  # IV
        assert chords[1] == Chord.major(C)

    def test_deceptive(self):
        chords = generate(CadenceType.DECEPTIVE, C, "major")
        assert chords[0] == Chord.major(G)  # V
        assert chords[1] == Chord.minor(A)  # vi

    def test_phrygian_minor(self):
        chords = generate(CadenceType.PHRYGIAN, A, "minor")
        # iv = D minor, V = E major
        assert chords[0] == Chord.minor(D)
        assert chords[1] == Chord.major(E)

    def test_phrygian_in_major_raises(self):
        with pytest.raises(ValueError):
            generate(CadenceType.PHRYGIAN, C, "major")

    def test_cadential_64(self):
        chords = cadential_64(C, "major")
        assert chords == [Chord.major(C), Chord.major(G), Chord.major(C)]


class TestDetect:
    def test_authentic_iac(self):
        prog = [Chord.major(G), Chord.major(C)]
        cads = detect(prog, C, "major")
        assert any(c.type == CadenceType.IMPERFECT_AUTHENTIC for c in cads)

    def test_authentic_pac_via_voicing(self):
        # V chord then I chord with soprano = C (tonic)
        v_voicing = Voicing((Pitch(G, 3), Pitch(B, 3), Pitch(D, 4), Pitch(G, 4)))
        i_voicing = Voicing((Pitch(C, 3), Pitch(E, 3), Pitch(G, 3), Pitch(C, 5)))
        cads = detect([v_voicing, i_voicing], C, "major")
        assert any(c.type == CadenceType.PERFECT_AUTHENTIC for c in cads)

    def test_authentic_iac_via_voicing(self):
        v_voicing = Voicing((Pitch(G, 3), Pitch(B, 3), Pitch(D, 4), Pitch(G, 4)))
        i_voicing = Voicing((Pitch(C, 3), Pitch(E, 3), Pitch(G, 3), Pitch(E, 5)))
        cads = detect([v_voicing, i_voicing], C, "major")
        assert any(c.type == CadenceType.IMPERFECT_AUTHENTIC for c in cads)

    def test_plagal_detected(self):
        prog = [Chord.major(F), Chord.major(C)]
        cads = detect(prog, C, "major")
        assert any(c.type == CadenceType.PLAGAL for c in cads)

    def test_deceptive_detected(self):
        prog = [Chord.major(G), Chord.minor(A)]
        cads = detect(prog, C, "major")
        assert any(c.type == CadenceType.DECEPTIVE for c in cads)

    def test_half_at_end(self):
        prog = [Chord.major(C), Chord.major(F), Chord.major(G)]
        cads = detect(prog, C, "major")
        assert any(c.type == CadenceType.HALF for c in cads)

    def test_phrygian_in_minor(self):
        # A minor: iv = D minor, V = E major
        prog = [Chord.minor(D), Chord.major(E)]
        cads = detect(prog, A, "minor")
        assert any(c.type == CadenceType.PHRYGIAN for c in cads)

    def test_full_progression_finds_multiple(self):
        # I -> IV -> V -> I  — has plagal-ish IV->I? No. Just authentic V->I at the end.
        prog = [Chord.major(C), Chord.major(F), Chord.major(G), Chord.major(C)]
        cads = detect(prog, C, "major")
        types = [c.type for c in cads]
        assert CadenceType.IMPERFECT_AUTHENTIC in types or CadenceType.PERFECT_AUTHENTIC in types
