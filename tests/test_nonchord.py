"""Tests for nonchord module."""

import pytest

from tonnetz.core.pitch import PitchClass, Pitch, Chord, Voicing
from tonnetz.core.scales import Scale
from tonnetz.core.nonchord import (
    classify_nct,
    detect_pedal,
    add_passing_tones,
    add_neighbor_tones,
    add_suspensions,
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


class TestClassify:
    def test_chord_tone(self):
        chord = Chord.major(C)  # C E G
        assert classify_nct(p(E), chord) == "chord_tone"

    def test_passing_tone(self):
        chord = Chord.major(C)  # C E G
        # melody C-D-E ; D is passing
        assert classify_nct(
            note=p(D),
            chord=chord,
            prev_note=p(C),
            next_note=p(E),
        ) == "passing"

    def test_neighbor_tone(self):
        chord = Chord.major(C)
        # melody C-D-C ; D is upper neighbor
        assert classify_nct(
            note=p(D),
            chord=chord,
            prev_note=p(C),
            next_note=p(C),
        ) == "neighbor"

    def test_appoggiatura_leap_step(self):
        chord = Chord.major(C)
        # leap from G up to A, step down to G — A is appoggiatura
        result = classify_nct(
            note=p(A),
            chord=chord,
            prev_note=p(E),  # leap (E to A is 5 semitones)
            next_note=p(G),  # step (A to G is 2 semitones)
        )
        assert result == "appoggiatura"

    def test_escape_step_leap(self):
        chord = Chord.major(C)
        # step in (C->D), leap out (D up to A)
        result = classify_nct(
            note=p(D),
            chord=chord,
            prev_note=p(C),
            next_note=p(A),
        )
        assert result == "escape"

    def test_suspension(self):
        prev_chord = Chord.major(C)  # C E G
        chord = Chord.major(G)        # G B D
        # C is held over from prev chord (where it was the root) into G chord (where it is non-chord)
        # then resolves down to B
        result = classify_nct(
            note=p(C, 5),
            chord=chord,
            prev_note=p(C, 5),
            next_note=p(B, 4),
            prev_chord=prev_chord,
            next_chord=chord,
        )
        assert result == "suspension"

    def test_anticipation(self):
        chord = Chord.major(C)         # current
        next_chord = Chord.major(G)     # next
        # On the last beat of the C chord we play G — anticipating the next chord
        result = classify_nct(
            note=p(G),
            chord=chord,
            prev_note=p(E),
            next_note=p(G),
            next_chord=next_chord,
        )
        # G is in C major chord (it's the 5th!) so it's actually a chord tone
        # let's use a different anticipation test
        chord_d = Chord.minor(D)
        chord_g = Chord.major(G)
        result = classify_nct(
            note=p(G),
            chord=chord_d,
            prev_note=p(F, 4),
            next_note=p(G),
            next_chord=chord_g,
        )
        # G is non-chord in D minor; same as next note (G in G major) — anticipation
        assert result == "anticipation"


class TestPedal:
    def test_detects_simple_pedal(self):
        # Bass holds C while chords change C, F, G
        bass = [p(C, 2), p(C, 2), p(C, 2)]
        chords = [Chord.major(C), Chord.major(F), Chord.major(G)]
        spans = detect_pedal(bass, chords, min_length=3)
        # F and G chords don't contain C - well, F major contains C, G major contains G but not C
        assert any(s.pitch_class.value == C.value for s in spans)

    def test_no_pedal_when_all_match(self):
        bass = [p(C, 2), p(C, 2)]
        chords = [Chord.major(C), Chord.major(C)]
        # min_length=3 -> won't find anything
        spans = detect_pedal(bass, chords, min_length=3)
        assert spans == []


class TestAdd:
    def test_passing_tones_inserted(self):
        scale = Scale.major(C)
        # melody: C E G — third apart, gap will receive a D (between C and E) and an F (between E and G)
        melody = [p(C), p(E), p(G)]
        chords = [Chord.major(C)] * 3
        out = add_passing_tones(melody, chords, scale)
        assert len(out) == 5  # C D E F G
        assert out[0].pitch_class.value == C.value
        assert out[1].pitch_class.value == D.value
        assert out[2].pitch_class.value == E.value
        assert out[3].pitch_class.value == F.value
        assert out[4].pitch_class.value == G.value

    def test_neighbor_tones_inserted(self):
        scale = Scale.major(C)
        melody = [p(C), p(C), p(C), p(C)]
        out = add_neighbor_tones(melody, scale, density=1.0)
        # density=1 -> insert at every step
        assert len(out) > len(melody)
        # neighbor of C in C major is D
        assert any(n.pitch_class.value == D.value for n in out)

    def test_suspensions_holds_voice(self):
        v1 = Voicing((p(C, 3), p(E, 4), p(G, 4), p(C, 5)))   # C major
        v2 = Voicing((p(G, 2), p(B, 3), p(D, 4), p(G, 4)))   # G major
        out = add_suspensions([v1, v2], voice_index=-1)
        # soprano of v2 should now be C5 (held from v1)
        assert out[1].pitches[-1].pitch_class.value == C.value
        # other voices unchanged
        assert out[1].pitches[0].pitch_class.value == G.value
