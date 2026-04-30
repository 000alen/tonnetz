"""Tests for counterpoint module."""

import pytest

from tonnetz.core.pitch import Pitch, PitchClass, Voicing
from tonnetz.core.scales import Scale
from tonnetz.core.counterpoint import (
    Motion,
    classify_motion,
    check_voicing_pair,
    check_progression,
    resolve_leading_tone,
    resolve_chord_seventh,
    resolve_tritone,
    first_species,
    second_species,
    third_species,
    fourth_species,
    fifth_species,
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


class TestMotion:
    def test_parallel(self):
        # both up by 2
        m = classify_motion(p(C), p(D), p(E), p(F))  # E->F is +1, C->D is +2 -> SIMILAR
        assert m == Motion.SIMILAR
        # both up by 2
        m = classify_motion(p(C), p(D), p(E), Pitch(PitchClass(6), 4))
        assert m == Motion.PARALLEL

    def test_contrary(self):
        m = classify_motion(p(C), p(D), p(G), p(F))
        assert m == Motion.CONTRARY

    def test_oblique(self):
        m = classify_motion(p(C), p(C), p(E), p(F))
        assert m == Motion.OBLIQUE

    def test_none(self):
        m = classify_motion(p(C), p(C), p(E), p(E))
        assert m == Motion.NONE


class TestParallels:
    def test_parallel_fifths_detected(self):
        # C-G then D-A (both up a step, parallel 5ths)
        v1 = Voicing((p(C, 3), p(G, 3)))
        v2 = Voicing((p(D, 3), p(A, 3)))
        viols = check_voicing_pair(v1, v2)
        assert any(v.rule == "parallel_fifths" for v in viols)

    def test_parallel_octaves_detected(self):
        v1 = Voicing((p(C, 3), p(C, 4)))
        v2 = Voicing((p(D, 3), p(D, 4)))
        viols = check_voicing_pair(v1, v2)
        assert any(v.rule == "parallel_octaves" for v in viols)

    def test_no_false_positive_contrary(self):
        # C-G then D-F (G->F contrary to C->D) — should NOT flag parallels
        v1 = Voicing((p(C, 3), p(G, 3)))
        v2 = Voicing((p(D, 3), p(F, 3)))
        viols = check_voicing_pair(v1, v2)
        assert not any(v.rule.startswith("parallel") for v in viols)


class TestCrossings:
    def test_voice_crossing(self):
        v1 = Voicing((p(C, 4), p(E, 4)))
        v2 = Voicing((p(G, 4), p(C, 4)))  # lower voice (idx 0) ends at G4 above C4
        viols = check_voicing_pair(v1, v2)
        assert any(v.rule == "voice_crossing" for v in viols)


class TestResolutions:
    def test_leading_tone_up(self):
        # B is leading tone in C major; should resolve up to C
        scale = Scale.major(C)
        res = resolve_leading_tone(scale, p(B, 4))
        assert res is not None
        assert res.pitch_class.value == C.value

    def test_leading_tone_none_for_non_lt(self):
        scale = Scale.major(C)
        assert resolve_leading_tone(scale, p(D, 4)) is None

    def test_chord_seventh_resolves_down(self):
        # G7 -> 7th is F, resolves to E (down by step)
        res = resolve_chord_seventh(G, p(F, 4))
        assert res is not None
        assert res.pitch_class.value == E.value

    def test_tritone_resolves_outward(self):
        # B-F (a tritone, A4 since B->F is 6 ascending semitones)
        low = p(B, 3)
        high = p(F, 4)
        res = resolve_tritone(low, high)
        assert res is not None
        l2, h2 = res
        # outward: low down to A#/Bb, high up to F#/Gb -- our stub uses A4 -> outward
        # Our convention: diff == 6 -> outward. B3 (59) -> 58 (A#3); F4 (65) -> 66 (F#4)
        assert h2.midi_number() - l2.midi_number() == 8  # m6


class TestSpecies:
    def setup_method(self):
        self.scale = Scale.major(C)
        # Simple cantus firmus in C major
        self.cf = [p(C, 4), p(D, 4), p(E, 4), p(D, 4), p(C, 4)]

    def test_first_species_length(self):
        sp = first_species(self.cf, self.scale, above=True)
        assert len(sp.counterpoint) == len(self.cf)
        # all cp pitches should be above cf
        for cf_n, cp_n in zip(self.cf, sp.counterpoint):
            assert cp_n.midi_number() > cf_n.midi_number()

    def test_first_species_consonant(self):
        sp = first_species(self.cf, self.scale, above=True)
        consonances = {0, 3, 4, 7, 8, 9}
        for cf_n, cp_n in zip(self.cf, sp.counterpoint):
            iv = (cp_n.midi_number() - cf_n.midi_number()) % 12
            assert iv in consonances

    def test_second_species_density(self):
        sp = second_species(self.cf, self.scale, above=True)
        assert len(sp.counterpoint) == 2 * len(self.cf)
        assert sp.species == 2

    def test_third_species_density(self):
        sp = third_species(self.cf, self.scale, above=True)
        assert len(sp.counterpoint) == 4 * len(self.cf)
        assert sp.species == 3

    def test_fourth_species_density(self):
        sp = fourth_species(self.cf, self.scale, above=True)
        assert len(sp.counterpoint) == 2 * len(self.cf)
        assert sp.species == 4

    def test_fifth_species_density(self):
        sp = fifth_species(self.cf, self.scale, above=True)
        assert sp.species == 5
        assert len(sp.counterpoint) == 2 * len(self.cf)


class TestProgression:
    def test_progression_aggregates(self):
        # Build a 3-step progression with a parallel-5th violation in step 2
        v1 = Voicing((p(C, 3), p(G, 3)))
        v2 = Voicing((p(D, 3), p(A, 3)))   # parallel 5ths from v1
        v3 = Voicing((p(E, 3), p(G, 3)))   # contrary motion from v2
        viols = check_progression([v1, v2, v3])
        positions = {v.position for v in viols if v.rule == "parallel_fifths"}
        assert 1 in positions  # parallel 5th between voicings 0 and 1
