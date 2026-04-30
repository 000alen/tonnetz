"""Tests for modulation module."""

import pytest

from tonnetz.core.pitch import PitchClass, Chord
from tonnetz.core.modulation import (
    Key,
    circle_of_fifths_distance,
    common_chords,
    shortest_path,
    chromatic_modulation,
    enharmonic_diminished_modulation,
    german_sixth_modulation,
    sonata_modulation_plan,
)


C = PitchClass(0)
D = PitchClass(2)
E = PitchClass(4)
F = PitchClass(5)
G = PitchClass(7)
A = PitchClass(9)
B = PitchClass(11)


class TestCircleDistance:
    def test_same_key(self):
        a = Key(C, "major")
        assert circle_of_fifths_distance(a, a) == 0

    def test_c_to_g(self):
        # adjacent on the circle
        a = Key(C, "major")
        b = Key(G, "major")
        assert circle_of_fifths_distance(a, b) == 1

    def test_c_to_fsharp(self):
        # opposite on the circle (6 fifths)
        a = Key(C, "major")
        b = Key(PitchClass(6), "major")
        assert circle_of_fifths_distance(a, b) == 6

    def test_relative_minor_same_distance(self):
        # C major and A minor share key signature
        a = Key(C, "major")
        b = Key(A, "natural_minor")
        assert circle_of_fifths_distance(a, b) == 0


class TestCommonChords:
    def test_c_to_g_common(self):
        # C major and G major share many chords (ii-vi area)
        a = Key(C, "major")
        b = Key(G, "major")
        commons = common_chords(a, b)
        # both contain C major (I in C, IV in G) and E minor (iii in C, vi in G), and G major (V in C, I in G), and A minor.
        assert len(commons) >= 3

    def test_c_to_fsharp_few_or_none(self):
        # distantly related, fewer common chords
        a = Key(C, "major")
        b = Key(PitchClass(6), "major")
        commons = common_chords(a, b)
        assert len(commons) <= 2

    def test_c_major_to_a_minor_lots(self):
        # relative keys -> all 7 triads shared
        a = Key(C, "major")
        b = Key(A, "natural_minor")
        commons = common_chords(a, b)
        assert len(commons) == 7


class TestShortestPath:
    def test_same_key_empty(self):
        a = Key(C, "major")
        assert shortest_path(a, a) == []

    def test_c_to_g_uses_pivot(self):
        a = Key(C, "major")
        b = Key(G, "major")
        path = shortest_path(a, b)
        assert path[0] == Chord.major(C)
        assert path[-1] == Chord.major(G)
        # second-to-last should be V of G (D major)
        assert Chord.major(D) in path

    def test_distant_uses_chromatic(self):
        a = Key(C, "major")
        b = Key(PitchClass(6), "major")
        path = shortest_path(a, b)
        # length is at least 3 (start, pivot, end)
        assert len(path) >= 3


class TestChromatic:
    def test_v7_of_target(self):
        a = Key(C, "major")
        b = Key(F, "major")
        path = chromatic_modulation(a, b)
        assert len(path) == 3
        # middle chord is V7 of F = C7 (C E G Bb)
        c7_pcs = {C.value, E.value, G.value, 10}
        assert {pc.value for pc in path[1].pitch_classes} == c7_pcs


class TestEnharmonic:
    def test_dim7_yields_four_majors(self):
        # Co7 -> targets at C#, E, G, Bb (each as major and minor)
        targets = enharmonic_diminished_modulation(C)
        majors = [t for t in targets if t.mode == "major"]
        tonics = {t.tonic.value for t in majors}
        # leading tone -> tonic mapping: chord pcs are C, Eb, Gb, A -> tonics: C#, E, G, Bb
        assert tonics == {1, 4, 7, 10}

    def test_german_sixth(self):
        # in C major, Ger+6 goes to bII = Db major
        target = german_sixth_modulation(Key(C, "major"))
        assert target.tonic.value == 1
        assert target.mode == "major"


class TestSonataPlan:
    def test_major_plan_segments(self):
        plan = sonata_modulation_plan(Key(C, "major"))
        names = [s[0] for s in plan.segments]
        assert names[0] == "exposition_P"
        assert names[-1] == "recapitulation"
        # exposition_S should be in V (G major)
        assert plan.segments[1][1].tonic.value == G.value

    def test_minor_plan_uses_iii(self):
        plan = sonata_modulation_plan(Key(A, "natural_minor"))
        # exposition_S in III = C major
        assert plan.segments[1][1].tonic.value == C.value
        assert plan.segments[1][1].mode == "major"

    def test_transitions_align(self):
        plan = sonata_modulation_plan(Key(C, "major"))
        assert len(plan.transitions) == len(plan.segments) - 1
        # last transition lands back on tonic
        last = plan.transitions[-1]
        assert last[-1] == Chord.major(C)
